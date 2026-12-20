"""Comparison figures of one run, per scenario: SUMO trip output plus the 10 s measurements.

Used by src/streaming/kafka_producer.py (written to data/output/<run_id>_summary.json) and by
src/control/simulate_closed_loop.py. src/analytics/compare_runs.py puts two runs side by side.

Trip figures (tripinfo, vehicles grouped by the scenario of their departure time):
  travel time, waiting time, time loss, stops (SUMO waitingCount), mean speed
  (route length / travel time), CO2 per vehicle (emissions device, SUMO default HBEFA class).
Throughput: vehicles that reached their destination inside the scenario's time span, per hour.
Queue: mean over the scenario's 10 s windows of halted vehicles on all measured lanes
  (Σ queue_length per window), the same figure as the Grafana comparison table.
"""

import statistics
import xml.etree.ElementTree as ET
from collections import defaultdict

TRIP_METRICS = (
    # key, label (Turkish, for tables), unit, lower is better
    ("mean_waiting_time_s", "Bekleme", "s/araç", True),
    ("mean_queue_veh", "Kuyruk", "araç", True),
    ("mean_travel_time_s", "Seyahat süresi", "s/araç", True),
    ("mean_time_loss_s", "Zaman kaybı", "s/araç", True),
    ("throughput_veh_h", "Throughput", "araç/saat", False),
    ("mean_speed_m_s", "Ortalama hız", "m/s", False),
    ("mean_stops", "Durma", "kez/araç", True),
    ("mean_co2_g", "CO₂", "g/araç", True),
    ("total_co2_kg", "Toplam CO₂", "kg", True),
)


class QueueMeter:
    """Mean total queue per scenario over the 10 s measurement windows."""

    def __init__(self):
        self.queue = defaultdict(float)
        self.windows = defaultdict(set)

    def observe(self, records):
        for record in records:
            self.queue[record["scenario"]] += record["queue_length"]
            self.windows[record["scenario"]].add(record["simulation_step"])

    def means(self):
        return {s: self.queue[s] / len(self.windows[s]) for s in self.queue}


def scenario_spans(dataset, duration, labeller):
    """(begin, end) seconds of each scenario label within the run."""
    spans = {}
    for start in range(0, duration, 10):
        label = labeller(start)
        begin, _ = spans.get(label, (start, start))
        spans[label] = (begin, start + 10)
    return spans


def trip_metrics(tripinfo_path, dataset, duration, labeller, queue_means=None):
    groups = defaultdict(list)
    arrivals = defaultdict(int)
    spans = scenario_spans(dataset, duration, labeller)
    for trip in ET.parse(tripinfo_path).getroot().iter("tripinfo"):
        depart = float(trip.get("depart"))
        arrival = float(trip.get("arrival"))
        if depart < duration:
            groups[labeller(int(depart) // 10 * 10)].append(trip)
        if 0 <= arrival < duration:
            arrivals[labeller(int(arrival) // 10 * 10)] += 1
    summary = {}
    for scenario, (begin, end) in spans.items():
        trips = groups.get(scenario, [])
        if not trips:
            continue

        def mean(values):
            return round(statistics.mean(values), 2)

        co2_g = [float(t.find("emissions").get("CO2_abs")) / 1000 for t in trips
                 if t.find("emissions") is not None]
        summary[scenario] = {
            "finished_trips": len(trips),
            "mean_travel_time_s": mean(float(t.get("duration")) for t in trips),
            "mean_waiting_time_s": mean(float(t.get("waitingTime")) for t in trips),
            "mean_time_loss_s": mean(float(t.get("timeLoss")) for t in trips),
            "mean_stops": mean(float(t.get("waitingCount")) for t in trips),
            "mean_speed_m_s": mean(float(t.get("routeLength")) / max(float(t.get("duration")), 1)
                                   for t in trips),
            "arrived_vehicles": arrivals[scenario],
            "throughput_veh_h": round(arrivals[scenario] * 3600 / (end - begin), 1),
            "mean_co2_g": mean(co2_g) if co2_g else None,
            "total_co2_kg": round(sum(co2_g) / 1000, 2) if co2_g else None,
            "begin_s": begin,
            "end_s": end,
        }
        if queue_means and scenario in queue_means:
            summary[scenario]["mean_queue_veh"] = round(queue_means[scenario], 2)
    return summary


def unfinished_vehicles(stats_path):
    """Vehicles still on the road or waiting to enter when the run ended (SUMO statistics)."""
    if stats_path is None:
        return None
    try:
        vehicles = ET.parse(stats_path).getroot().find("vehicles")
    except (ET.ParseError, FileNotFoundError):
        return None
    return {"running": int(vehicles.get("running")), "waiting_to_insert": int(vehicles.get("waiting"))}
