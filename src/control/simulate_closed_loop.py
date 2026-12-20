"""Closed loop without Kafka and Spark, for tuning thresholds and plans quickly.

The same decision logic (src/decision/threshold_logic.py) and plan controller run in one
process; a decision reaches the controller --delay simulation seconds after its window, to mimic
the Kafka/Spark path (about 20 s at --speed 5). It runs as fast as SUMO (~1 min for 3600 s).

    python src/control/simulate_closed_loop.py                       # adaptive, default config
    python src/control/simulate_closed_loop.py --config my_plans.json
    python src/control/simulate_closed_loop.py --strategy fixed      # baseline

Prints the trip summary per scenario and the mean halted vehicles per intersection; the final
check of a setting is a real run through Kafka and Spark (src/control/README.md).
"""

import argparse
import json
import sys
import tempfile
from collections import Counter, defaultdict
from pathlib import Path

SRC = Path(__file__).resolve().parents[1]
for folder in ("traffic", "decision", "control", "analytics"):
    sys.path.insert(0, str(SRC / folder))
import collect_measurements as cm  # noqa: E402
import run_metrics  # noqa: E402
from plan_controller import PlanController  # noqa: E402
from threshold_logic import DEFAULT_CONFIG, DecisionEngine, load_config  # noqa: E402


def run(config, strategy, duration=3600, delay=20, scenario="birlesik_3600"):
    labels = {j["junction_id"]: j["label"] for j in config["intersections"]}
    engine = DecisionEngine(config)
    run_id = cm.make_run_id(scenario, strategy)
    halted = defaultdict(lambda: defaultdict(float))
    windows_per_scenario = defaultdict(int)
    queued = []
    queues = run_metrics.QueueMeter()
    level_windows = defaultdict(Counter)  # intersection -> windows spent on each plan
    output = cm.ROOT / "data" / "output"
    output.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix="sumo-loop-", dir=output) as tmp:
        with cm.simulation(scenario, duration, False, Path(tmp)) as (traci, *network):
            tls_ids = sorted({a["tls_id"] for a, _ in network[0].values()})
            controller = PlanController(traci, tls_ids, adaptive=strategy == "adaptive", log=lambda _: None)
            for second, records in cm.iter_windows(traci, *network, duration, run_id, scenario,
                                                   strategy=strategy, controller=controller):
                windows_per_scenario[records[0]["scenario"]] += 1
                queues.observe(records)
                for tls in tls_ids:
                    level_windows[labels[tls]][controller.plan_of(tls)] += 1
                for record in records:
                    label = labels[record["intersection_id"]]
                    halted[record["scenario"]][label] += record["window_halted_vehicle_seconds"] / cm.WINDOW_S
                _, decisions = engine.process(records)
                queued.extend((second + delay, d) for d in decisions)
                for due, decision in [item for item in queued if item[0] <= second]:
                    controller.submit(decision, second)
                queued = [item for item in queued if item[0] > second]
        trips = run_metrics.trip_metrics(next(Path(tmp).glob("*trips.xml")), scenario, duration,
                                         cm.scenario_labeller(scenario), queues.means())
    mean_halted = {s: {j: round(v / windows_per_scenario[s], 2) for j, v in sorted(by.items())}
                   for s, by in halted.items()}
    return {"strategy": strategy, "trips": trips, "mean_halted": mean_halted,
            "plan_changes": len(controller.applied),
            "plan_changes_by_tls": dict(Counter(labels[t] for _, t, _, _ in controller.applied)),
            "plan_windows": {j: dict(c) for j, c in sorted(level_windows.items())}, "phase_checks": controller.phase_checks["checked"],
            "phase_mismatches": len(controller.phase_checks["mismatches"])}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--strategy", choices=("fixed", "adaptive"), default="adaptive")
    parser.add_argument("--duration", type=int, default=3600)
    parser.add_argument("--delay", type=int, default=20, help="Simulation seconds from window to decision")
    args = parser.parse_args()
    result = run(load_config(args.config), args.strategy, args.duration, args.delay)
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
