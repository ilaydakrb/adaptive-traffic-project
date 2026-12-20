"""Collect lane-level measurements from fixed-time SUMO scenarios.

birlesik_3600 is the single dataset: normal, yogun and bozulma follow each other in one
3600 s run (see configs/sumo/birlesik_3600.json) and every record carries its scenario.
Record fields named in configs/clickhouse/init/001-schema.sql follow that table.
"""

import argparse
import gzip
import json
import os
import shutil
import sys
import tempfile
import uuid
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CONFIG_DIR = ROOT / "configs" / "sumo"
SCENARIOS = ("birlesik_3600", "normal_600", "yogun_1000", "bozulma_1000")
COMBINED_SPEC = CONFIG_DIR / "birlesik_3600.json"
# Measurement sections that differ by network; the first key present for a lane is used.
NETWORK_PATH_KEYS = {
    "bozulma_1000.net.xml.gz": ("disruption_upstream_paths",),
    "birlesik_3600.net.xml.gz": ("combined_upstream_paths", "disruption_upstream_paths"),
}
ROUTE_LOOKAHEAD_EDGES = 4  # Current edge plus the edges up to the approach edge.
MAPPING = Path(__file__).with_name("approaches.json")
WINDOW_S = 10
HALTING_SPEED_M_S = 0.1  # SUMO's halting-vehicle definition.


def load_traci():
    try:
        import traci
    except ModuleNotFoundError as exc:
        if exc.name != "traci":
            raise
        candidates = (
            os.environ.get("SUMO_HOME"),
            str(Path(os.environ.get("ProgramFiles(x86)", "C:/Program Files (x86)")) / "SUMO"),
        )
        for candidate in filter(None, candidates):
            tools = Path(candidate) / "tools"
            if (tools / "traci" / "__init__.py").is_file():
                sys.path.insert(0, str(tools))
                import traci
                return traci, Path(candidate) / "bin"
        raise SystemExit("TraCI bulunamadı. SUMO_HOME yolunu SUMO kurulum klasörüne ayarla.") from exc
    return traci, Path(traci.__file__).resolve().parents[2] / "bin"


def load_mapping(network_path):
    with gzip.open(network_path, "rb") as stream:
        network = ET.parse(stream)
    lanes = {
        (edge.get("id"), lane.get("index")): lane
        for edge in network.findall("edge")
        for lane in edge.findall("lane")
    }
    junctions = {node.get("id"): node for node in network.findall("junction")}
    controllers = {program.get("id") for program in network.findall("tlLogic")}
    controlled = defaultdict(list)
    successors = defaultdict(set)
    for link in network.findall("connection"):
        origin = lanes[link.get("from"), link.get("fromLane")].get("id")
        destination = lanes[link.get("to"), link.get("toLane")].get("id")
        successors[origin].add(link.get("via") or destination)

    for link in network.findall("connection"):
        if link.get("tl"):
            incoming = lanes[link.get("from"), link.get("fromLane")]
            controlled[link.get("tl"), incoming.get("id")].append(link)

    mapping = json.loads(MAPPING.read_text(encoding="utf-8"))
    lane_rows = {}
    internal_lengths = {lane.get("id"): float(lane.get("length")) for lane in lanes.values()}
    detector_lanes = {}
    sections = {}
    section_membership = defaultdict(list)
    approach_ids = set()
    for approach in mapping:
        tls = approach["tls_id"]
        junction = junctions.get(approach["junction_id"])
        if junction is None or tls not in controllers or junction.get("type") != "traffic_light":
            raise ValueError(f"Invalid junction/TLS: {approach}")
        if approach["approach_id"] in approach_ids:
            raise ValueError(f"Repeated approach: {approach['approach_id']}")
        approach_ids.add(approach["approach_id"])
        for lane_id in approach["lane_ids"]:
            links = controlled.get((tls, lane_id))
            if lane_id in lane_rows or not links or lane_id not in junction.get("incLanes").split():
                raise ValueError(f"Invalid incoming lane for {tls}: {lane_id}")
            if any(link.get("from") != approach["edge_id"] for link in links):
                raise ValueError(f"Incorrect edge mapping: {lane_id}")
            indices = sorted({int(link.get("linkIndex")) for link in links})
            lane_rows[lane_id] = (approach, indices)
            upstream_paths = [approach.get("upstream_lanes", {}).get(lane_id, [])]
            for key in NETWORK_PATH_KEYS.get(network_path.name, ()):
                if lane_id in approach.get(key, {}):
                    upstream_paths = approach[key][lane_id]
                    break
            paths = [[*upstream, lane_id] for upstream in upstream_paths]
            for path in paths:
                if any(next_lane not in successors[lane] for lane, next_lane in zip(path, path[1:])):
                    raise ValueError(f"Disconnected measurement section: {path}")
            section_lanes = list(dict.fromkeys(segment for path in paths for segment in path))
            path_lengths = [round(sum(internal_lengths[segment] for segment in path), 2) for path in paths]
            sections[lane_id] = (section_lanes, path_lengths)
            for segment in section_lanes:
                section_membership[segment].append(lane_id)
            for via in {link.get("via") for link in links}:
                if not via or not via.startswith(":") or internal_lengths.get(via, 0) <= 0:
                    raise ValueError(f"No usable internal lane for {lane_id}: {via}")
                if via in detector_lanes:
                    raise ValueError(f"Internal lane shared by incoming lanes: {via}")
                detector_lanes[via] = (lane_id, min(0.1, internal_lengths[via] / 2))
    if set(controlled) != {(a["tls_id"], lane_id) for lane_id, (a, _) in lane_rows.items()}:
        raise ValueError("The mapping does not cover the controlled lanes of the network.")
    for segment, members in section_membership.items():
        edges = [lane_rows[lane][0]["edge_id"] for lane in members]
        if len(edges) != len(set(edges)):
            raise ValueError(f"Segment {segment} feeds two lanes of the same approach edge")
    return lane_rows, detector_lanes, sections, section_membership


def measurement_lane(vehicle_domain, vehicle, segment, section_membership, lane_rows):
    candidates = section_membership.get(segment, ())
    if not candidates:
        return None
    route = vehicle_domain.getRoute(vehicle)
    index = vehicle_domain.getRouteIndex(vehicle)
    if index < 0:
        return None
    # Count a vehicle on a section only if its route takes it to that approach next; through
    # traffic sharing an upstream lane (or about to change lanes) is left out.
    destinations = {lane_rows[lane][0]["edge_id"]: lane for lane in candidates}
    for edge in route[index:index + ROUTE_LOOKAHEAD_EDGES]:
        if edge in destinations:
            return destinations[edge]
    return None


def make_probes(scratch, detector_lanes):
    additional = ET.Element("additional")
    detectors = {}
    for index, (via, (incoming_lane, position)) in enumerate(sorted(detector_lanes.items())):
        detector = f"measure_crossing_{index}"
        detectors[detector] = incoming_lane
        ET.SubElement(additional, "inductionLoop", id=detector, lane=via, pos=str(position),
                      period=str(WINDOW_S), file=os.devnull)
    path = scratch / "measurement.add.xml"
    ET.ElementTree(additional).write(path, encoding="utf-8", xml_declaration=True)
    return path, detectors


def scenario_labeller(dataset):
    """Return a function giving the scenario of a measurement window from its start time."""
    if dataset == "birlesik_3600":
        phases = json.loads(COMBINED_SPEC.read_text(encoding="utf-8"))["phases"]
        def label(window_start):
            for phase in phases:
                if phase["begin_s"] <= window_start < phase["end_s"]:
                    return phase["scenario"]
            raise ValueError(f"No scenario for window starting at {window_start}")
        return label
    name = dataset.split("_", 1)[0]
    return lambda window_start: name


def iter_windows(traci, lane_rows, detectors, sections, section_membership, duration, run_id, dataset,
                 strategy="fixed", controller=None):
    """Advance SUMO second by second and yield (simulation_second, records) for each window.

    controller (src/control/plan_controller.PlanController) is stepped after every simulation
    second and names the signal plan each light runs; without one every light runs "fixed".
    """
    scenario_of = scenario_labeller(dataset)
    previous_speeds = {}
    passages = Counter()
    stops = Counter()
    halted_seconds = Counter()
    observed_vehicles = defaultdict(set)
    last_entries = {}
    tls_ids = sorted({a["tls_id"] for a, _ in lane_rows.values()})
    if traci.simulation.getTime() != 0 or traci.simulation.getDeltaT() != 1:
        raise ValueError("This trial requires a start time of 0 and a one-second simulation step.")
    for second in range(1, duration + 1):
        traci.simulationStep()
        now = traci.simulation.getTime()
        if now != second:
            raise RuntimeError(f"Unexpected SUMO simulation time: {now}")
        if controller is not None:
            controller.step(second)

        for detector, lane_id in detectors.items():
            for vehicle_id, _, entry_time, _, _ in traci.inductionloop.getVehicleData(detector):
                key = (detector, vehicle_id)
                if entry_time > last_entries.get(key, -1):
                    if not (second - 1 <= entry_time <= second):
                        raise RuntimeError(f"Unexpected detector time {entry_time} at {second}")
                    passages[lane_id] += 1
                    last_entries[key] = entry_time

        speeds = {vehicle: traci.vehicle.getSpeed(vehicle) for vehicle in traci.vehicle.getIDList()}
        queue = Counter()
        for vehicle, speed in speeds.items():
            segment = traci.vehicle.getLaneID(vehicle)
            lane_id = measurement_lane(traci.vehicle, vehicle, segment, section_membership, lane_rows)
            if lane_id is None:
                continue
            observed_vehicles[lane_id].add(vehicle)
            if speed < HALTING_SPEED_M_S:
                queue[lane_id] += 1
                halted_seconds[lane_id] += traci.simulation.getDeltaT()
                if previous_speeds.get(vehicle, speed) >= HALTING_SPEED_M_S:
                    stops[lane_id] += 1
        previous_speeds = speeds

        if second % WINDOW_S:
            continue
        signal = {}
        for tls in tls_ids:
            # The adaptive controller keeps the fixed program's phases and changes only durations.
            if traci.trafficlight.getProgram(tls) != "fixed":
                raise RuntimeError(f"Expected fixed program on {tls}")
            plan = controller.plan_of(tls) if controller is not None else "fixed"
            signal[tls] = (traci.trafficlight.getPhase(tls), traci.trafficlight.getRedYellowGreenState(tls), plan)

        # ClickHouse DateTime64(3, 'UTC') reads this form with its default input format.
        timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]
        scenario = scenario_of(second - WINDOW_S)
        records = []
        for lane_id, (approach, indices) in lane_rows.items():
            count = traci.lane.getLastStepVehicleNumber(lane_id)
            vehicle_count = len(observed_vehicles[lane_id])
            section_lanes, path_lengths = sections[lane_id]
            phase, state, plan = signal[approach["tls_id"]]
            record = {
                # Fields of traffic.measurements (configs/clickhouse/init/001-schema.sql).
                "timestamp": timestamp,  # Wall-clock UTC when the window was written.
                "run_id": run_id,
                "dataset": dataset,
                "scenario": scenario,
                "strategy": strategy,
                "simulation_step": second,  # Simulation second at the end of the window.
                "intersection_id": approach["junction_id"],
                "phase_id": str(phase),
                "vehicle_count": vehicle_count,  # Distinct vehicles seen on the section in the window.
                "queue_length": queue[lane_id],  # Halted vehicles on the section at window end.
                # Mean halted seconds per observed vehicle in the window.
                "waiting_time": halted_seconds[lane_id] / vehicle_count if vehicle_count else None,
                "mean_speed": traci.lane.getLastStepMeanSpeed(lane_id) if count else None,  # m/s
                # Lane-level detail.
                "window_start_s": second - WINDOW_S,
                "window_end_s": second,
                "approach_id": approach["approach_id"],
                "edge_id": approach["edge_id"],
                "lane_id": lane_id,
                "passed_vehicle_count": passages[lane_id],
                "queue_section_lane_ids": section_lanes,
                "queue_section_length_m": path_lengths[0] if len(set(path_lengths)) == 1 else None,
                "queue_section_path_lengths_m": path_lengths,
                "window_halted_vehicle_seconds": halted_seconds[lane_id],
                # SUMO 1.28 returns a length ratio from the lane API.
                "occupancy_pct": 100 * traci.lane.getLastStepOccupancy(lane_id),
                "stop_count": stops[lane_id],
                "signal_state": "".join(state[index] for index in indices),
                "signal_plan": plan,  # Plan the light ran at window end: "fixed" or a decision plan_id.
            }
            records.append(record)
        passages.clear()
        stops.clear()
        halted_seconds.clear()
        observed_vehicles.clear()
        yield second, records


def measure(traci, stream, lane_rows, detectors, sections, section_membership, duration, run_id, dataset):
    for _, records in iter_windows(traci, lane_rows, detectors, sections, section_membership,
                                   duration, run_id, dataset):
        for record in records:
            stream.write(json.dumps(record, allow_nan=False) + "\n")
        stream.flush()


def make_run_id(scenario, strategy="fixed"):
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    return f"{scenario.split('_', 1)[0]}_{strategy}_{stamp}_{uuid.uuid4().hex[:8]}"


@contextmanager
def simulation(scenario, duration, gui, scratch, gui_delay_ms=100):
    """Start SUMO under TraCI for a fixed-time scenario and yield what iter_windows needs.

    Yields (traci, lane_rows, detectors, sections, section_membership); SUMO is closed on exit.
    Exports SUMO writes go to scratch, so pass a temporary directory.
    """
    traci, sumo_bin_dir = load_traci()
    executable = "sumo-gui" if gui else "sumo"
    binary = shutil.which(executable) or shutil.which(executable, path=str(sumo_bin_dir))
    if not binary:
        raise SystemExit(f"{executable} bulunamadı. SUMO bin klasörünü PATH'e ekle.")

    config = CONFIG_DIR / f"{scenario}_fixed.sumocfg"
    settings = ET.parse(config)
    input_options = settings.find("input")
    net_file = CONFIG_DIR / input_options.find("net-file").get("value")
    lane_rows, detector_lanes, sections, section_membership = load_mapping(net_file)
    input_additions = input_options.find("additional-files").get("value").split(",")
    # The wizard's output.add.xml is an edgeData export, unrelated to vehicle behavior.
    additions = [CONFIG_DIR / name for name in input_additions if name != "output.add.xml"]
    # Keep laneData exports of the scenario files out of the repository during measurement.
    for index, path in enumerate(additions):
        if path.suffix != ".xml":
            continue
        addition = ET.parse(path)
        exports = addition.findall("laneData")
        if not exports:
            continue
        for export in exports:
            export.set("file", str(scratch / Path(export.get("file")).name))
        additions[index] = scratch / path.name
        addition.write(additions[index], encoding="utf-8", xml_declaration=True)
    probe, detectors = make_probes(scratch, detector_lanes)
    command = [
        binary, "-c", str(config), "--end", str(duration), "--seed", "42",
        "--additional-files", ",".join(map(str, [*additions, probe])),
        "--tripinfo-output", str(scratch / "trips.xml"),
        "--statistic-output", str(scratch / "stats.xml"),
        # CO2 per trip in the tripinfo output (src/analytics/run_metrics.py); no effect on driving.
        "--device.emissions.probability", "1",
        "--verbose", "false",
    ]
    if gui:
        command.extend(["--start", "--delay", str(gui_delay_ms), "--quit-on-end"])
    traci.start(command)
    try:
        yield traci, lane_rows, detectors, sections, section_membership
    finally:
        traci.close()


def check_duration(parser, duration):
    if not 10 <= duration <= 3600 or duration % WINDOW_S:
        parser.error("--duration must be a multiple of 10 between 10 and 3600")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scenario", choices=SCENARIOS, default="birlesik_3600")
    parser.add_argument("--duration", type=int, default=3600, help="Simulation seconds (multiple of ten)")
    parser.add_argument("--gui", action="store_true", help="Open and start SUMO-GUI")
    args = parser.parse_args()
    check_duration(parser, args.duration)

    run_id = make_run_id(args.scenario)
    output = ROOT / "data" / "output" / f"{run_id}.jsonl"
    output.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory(prefix="sumo-measurement-", dir=output.parent) as tmp:
        scratch = Path(tmp)
        partial = scratch / "records.jsonl"
        with simulation(args.scenario, args.duration, args.gui, scratch) as (traci, *network):
            with partial.open("w", encoding="utf-8") as stream:
                measure(traci, stream, *network, args.duration, run_id, args.scenario)
        partial.rename(output)
    print(output)


if __name__ == "__main__":
    main()
