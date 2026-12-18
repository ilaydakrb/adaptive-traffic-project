"""Threshold decision logic, free of Spark so it can be tested and replayed on JSONL files.

Flow for each intersection:
  lane records of one 10 s window  -> WindowAssembler -> one window summary
  window summary                   -> IntersectionController.observe -> state row (+ decision)

Indicator: average number of halted vehicles at the intersection during the window,
sum over its lanes of window_halted_vehicle_seconds / window_s. It is smoothed with a moving
average over `smoothing_windows` windows (one signal cycle), because the raw value swings
with the red/green cycle.

Level changes use two thresholds per boundary (hysteresis): to move up the smoothed indicator
must be above `up`, to move down below `down`. A change needs `consecutive_windows` windows in
a row asking for the same new level, and at least `min_control_interval_s` simulation seconds
since the last change. One decision moves one level.
"""

import json
from collections import defaultdict, deque
from datetime import datetime, timezone
from pathlib import Path

DEFAULT_CONFIG = Path(__file__).resolve().parents[2] / "configs" / "decision" / "threshold_plans.json"


def utc_text(moment=None):
    # ClickHouse DateTime64(3, 'UTC') reads this form with its default input format.
    moment = moment or datetime.now(timezone.utc)
    return moment.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]


def parse_utc(text):
    return datetime.strptime(text, "%Y-%m-%d %H:%M:%S.%f").replace(tzinfo=timezone.utc)


def load_config(path=DEFAULT_CONFIG):
    config = json.loads(Path(path).read_text(encoding="utf-8"))
    validate_config(config)
    return config


def validate_config(config):
    levels = config["levels"]
    if config["initial_level"] not in levels:
        raise ValueError("initial_level must be one of levels")
    for key in ("smoothing_windows", "consecutive_windows"):
        if config[key] < 1:
            raise ValueError(f"{key} must be at least 1")
    for junction in config["intersections"]:
        name = junction["label"]
        bounds = [junction["thresholds"][level] for level in levels[1:]]
        for bound in bounds:
            if not bound["down"] < bound["up"]:
                raise ValueError(f"{name}: down must be below up (hysteresis)")
        if any(low["up"] >= high["up"] for low, high in zip(bounds, bounds[1:])):
            raise ValueError(f"{name}: thresholds must grow with the level")
        phases = set(junction["green_phases"])
        for level in levels:
            plan = junction["plans"][level]
            if set(plan) != phases:
                raise ValueError(f"{name}/{level}: plan must give every green phase a duration")
            for green in plan.values():
                if not config["min_green_s"] <= green <= config["max_green_s"]:
                    raise ValueError(f"{name}/{level}: green {green}s outside min/max green")


class WindowAssembler:
    """Collect lane records until every lane of an intersection's window has arrived."""

    def __init__(self, config):
        self.lane_counts = {j["junction_id"]: j["lane_count"] for j in config["intersections"]}
        self.pending = defaultdict(list)  # (run_id, junction_id, simulation_step) -> records

    def add(self, record):
        """Add one lane record; return the windows it completes, oldest first."""
        junction = record["intersection_id"]
        if junction not in self.lane_counts:
            return []
        key = (record["run_id"], junction, record["simulation_step"])
        self.pending[key].append(record)
        if len({r["lane_id"] for r in self.pending[key]}) < self.lane_counts[junction]:
            return []
        # A complete window also releases older windows of the same run and junction that
        # will not be completed any more (a lost record must not stall the controller).
        ready = sorted(k for k in self.pending
                       if k[0] == key[0] and k[1] == junction and k[2] <= key[2])
        return [self.pending.pop(k) for k in ready]


class IntersectionController:
    def __init__(self, config, junction, run_id):
        self.config = config
        self.junction = junction
        self.run_id = run_id
        self.levels = config["levels"]
        self.window_s = config["window_s"]
        self.history = deque(maxlen=config["smoothing_windows"])
        self.level = config["initial_level"]
        self.last_change_s = 0
        self.candidate = None
        self.streak = 0
        self.started = False
        self.phase_of_approach = {approach: phase
                                  for phase, approaches in junction["green_phases"].items()
                                  for approach in approaches}

    def plan(self, level):
        greens = self.junction["plans"][level]
        yellow = self.junction["yellow_s"]
        indices = sorted(int(phase) for phase in greens)
        durations = []
        for index in indices:
            durations.extend([greens[str(index)], yellow])  # green, then its yellow phase
        return {
            "plan_id": f"{self.junction['label']}_{level}",
            "green_phase_indices": indices,
            "green_s": [greens[str(index)] for index in indices],
            "phase_durations_s": durations,
            "cycle_s": sum(durations),
        }

    def target(self, value):
        """Level the smoothed value asks for, one step from the current level at most."""
        index = self.levels.index(self.level)
        thresholds = self.junction["thresholds"]
        if index + 1 < len(self.levels) and value > thresholds[self.levels[index + 1]]["up"]:
            return self.levels[index + 1], thresholds[self.levels[index + 1]]["up"]
        if index > 0 and value < thresholds[self.level]["down"]:
            return self.levels[index - 1], thresholds[self.level]["down"]
        return self.level, None

    def summarize(self, records):
        phase_halted = defaultdict(float)
        for record in records:
            phase = self.phase_of_approach.get(record.get("approach_id"), "?")
            phase_halted[phase] += record["window_halted_vehicle_seconds"] / self.window_s
        first = records[0]
        produced = [r["produced_at"] for r in records if r.get("produced_at")]
        return {
            "run_id": first["run_id"],
            "dataset": first.get("dataset", ""),
            "scenario": first.get("scenario", ""),
            "source_strategy": first.get("strategy", ""),
            "simulation_step": first["simulation_step"],
            "window_start_s": first.get("window_start_s", first["simulation_step"] - self.window_s),
            "window_end_s": first.get("window_end_s", first["simulation_step"]),
            "lanes": len(records),
            "indicator_raw": round(sum(phase_halted.values()), 4),
            "phase_halted": {k: round(v, 4) for k, v in sorted(phase_halted.items())},
            "queue_length_sum": float(sum(r["queue_length"] for r in records)),
            "vehicle_count_sum": int(sum(r["vehicle_count"] for r in records)),
            "measurement_produced_at": max(produced) if produced else None,
        }

    def observe(self, records, now=None):
        """Process one complete window; return (state_row, decision or None)."""
        window = self.summarize(records)
        self.history.append(window["indicator_raw"])
        smoothed = round(sum(self.history) / len(self.history), 4)
        step = window["simulation_step"]
        previous = self.level
        reason = None
        threshold = None

        wanted, threshold_hit = self.target(smoothed)
        if wanted == self.level:
            self.candidate, self.streak = None, 0
        elif wanted == self.candidate:
            self.streak += 1
        else:
            self.candidate, self.streak = wanted, 1
        needed = self.config["consecutive_windows"]
        waited = step - self.last_change_s
        if self.candidate and self.streak >= needed:
            if waited >= self.config["min_control_interval_s"]:
                direction = "artis" if self.levels.index(wanted) > self.levels.index(previous) else "azalis"
                reason = (f"{direction}: yumusatilmis gosterge {smoothed} esik {threshold_hit} "
                          f"{self.streak} ardisik pencere")
                threshold = threshold_hit
                self.level, self.last_change_s = wanted, step
                streak = self.streak
                self.candidate, self.streak = None, 0
            # else: keep counting; the change happens once the interval has passed.
        if not self.started and reason is None:
            reason, streak = "baslangic: ilk pencere, baslangic plani", 0
        self.started = True

        decided_at = now or datetime.now(timezone.utc)
        state = {
            "evaluated_at": utc_text(decided_at),
            "run_id": window["run_id"],
            "scenario": window["scenario"],
            "simulation_step": step,
            "intersection_id": self.junction["junction_id"],
            "intersection_label": self.junction["label"],
            "indicator_raw": window["indicator_raw"],
            "indicator": smoothed,
            "level": self.level,
            "candidate_level": self.candidate or "",
            "consecutive_windows": self.streak,
            "plan_id": self.plan(self.level)["plan_id"],
        }
        if reason is None:
            return state, None

        latency_ms = None
        if window["measurement_produced_at"]:
            produced = parse_utc(window["measurement_produced_at"])
            latency_ms = round((decided_at - produced).total_seconds() * 1000, 1)
        decision = {
            "decided_at": utc_text(decided_at),
            "controller": self.config["controller"],
            "run_id": window["run_id"],
            "dataset": window["dataset"],
            "scenario": window["scenario"],
            "source_strategy": window["source_strategy"],
            "simulation_step": step,
            "window_start_s": window["window_start_s"],
            "window_end_s": window["window_end_s"],
            "intersection_id": self.junction["junction_id"],
            "intersection_label": self.junction["label"],
            "tls_id": self.junction["tls_id"],
            "previous_level": "" if reason.startswith("baslangic") else previous,
            "level": self.level,
            **self.plan(self.level),
            "reason": reason,
            "indicator": smoothed,
            "indicator_raw": window["indicator_raw"],
            "threshold": threshold,
            "consecutive_windows": streak,
            "required_windows": needed,
            "smoothing_windows": self.config["smoothing_windows"],
            "phase_halted": window["phase_halted"],
            "queue_length_sum": window["queue_length_sum"],
            "vehicle_count_sum": window["vehicle_count_sum"],
            "measurement_produced_at": window["measurement_produced_at"],
            "latency_ms": latency_ms,
        }
        return state, decision


class DecisionEngine:
    """Lane records in, (state rows, decisions) out, for any number of runs and intersections."""

    def __init__(self, config):
        self.config = config
        self.assembler = WindowAssembler(config)
        self.junctions = {j["junction_id"]: j for j in config["intersections"]}
        self.controllers = {}

    def process(self, records, now=None):
        states, decisions = [], []
        for record in sorted(records, key=lambda r: (r["simulation_step"], r["intersection_id"])):
            for window in self.assembler.add(record):
                key = (record["run_id"], record["intersection_id"])
                if key not in self.controllers:
                    self.controllers[key] = IntersectionController(
                        self.config, self.junctions[record["intersection_id"]], record["run_id"])
                state, decision = self.controllers[key].observe(window, now=now)
                states.append(state)
                if decision:
                    decisions.append(decision)
        return states, decisions
