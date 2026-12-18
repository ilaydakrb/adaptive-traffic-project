"""Unit tests for src/decision/threshold_logic.py.

    python -m unittest discover -s tests/unit -v
"""

import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "decision"))
from threshold_logic import DecisionEngine, WindowAssembler, load_config, validate_config  # noqa: E402

CONFIG = load_config()
J2 = next(j for j in CONFIG["intersections"] if j["label"] == "J2")
J2_LANES = [("J2_E", "e0"), ("J2_E", "e1"), ("J2_S", "s0"), ("J2_W", "w0"), ("J2_W", "w1")]


def window(step, halted_vehicles, run_id="run"):
    """Five J2 lane records whose halted vehicle-seconds add up to halted_vehicles * 10."""
    share = halted_vehicles * 10 / len(J2_LANES)
    return [{
        "run_id": run_id, "dataset": "birlesik_3600", "scenario": "test", "strategy": "fixed",
        "simulation_step": step, "window_start_s": step - 10, "window_end_s": step,
        "intersection_id": J2["junction_id"], "approach_id": approach, "lane_id": lane,
        "window_halted_vehicle_seconds": share, "queue_length": 0, "vehicle_count": 1,
        "produced_at": "2026-12-18 12:00:00.000",
    } for approach, lane in J2_LANES]


def run(levels, **overrides):
    config = copy.deepcopy(CONFIG)
    config.update(overrides)
    engine = DecisionEngine(config)
    records = [r for i, value in enumerate(levels, start=1) for r in window(10 * i, value)]
    return engine.process(records)


class ThresholdLogicTest(unittest.TestCase):
    def test_config_is_valid(self):
        validate_config(CONFIG)

    def test_first_window_publishes_initial_plan(self):
        _, decisions = run([1.5])
        self.assertEqual(len(decisions), 1)
        self.assertEqual(decisions[0]["level"], CONFIG["initial_level"])
        self.assertEqual(decisions[0]["previous_level"], "")
        plan = decisions[0]
        self.assertEqual(plan["cycle_s"], sum(plan["phase_durations_s"]))

    def test_change_needs_n_consecutive_windows(self):
        # Smoothing off; J2 'yuksek' up threshold is 2.0. Five high windows are not enough.
        _, decisions = run([1.5] * 12 + [5.0] * 5 + [1.5], smoothing_windows=1, consecutive_windows=6)
        self.assertEqual([d["level"] for d in decisions], ["orta"])
        _, decisions = run([1.5] * 12 + [5.0] * 6, smoothing_windows=1, consecutive_windows=6)
        self.assertEqual([d["level"] for d in decisions], ["orta", "yuksek"])
        self.assertEqual(decisions[-1]["consecutive_windows"], 6)
        self.assertEqual(decisions[-1]["threshold"], J2["thresholds"]["yuksek"]["up"])

    def test_hysteresis_band_keeps_level(self):
        # After going up, values between down (1.5) and up (2.0) keep 'yuksek'.
        _, decisions = run([1.5] * 12 + [5.0] * 6 + [1.7] * 30, smoothing_windows=1, consecutive_windows=6)
        self.assertEqual(decisions[-1]["level"], "yuksek")
        _, decisions = run([1.5] * 12 + [5.0] * 6 + [1.0] * 30, smoothing_windows=1, consecutive_windows=6)
        self.assertEqual(decisions[-1]["level"], "orta")

    def test_minimum_control_interval_delays_change(self):
        # Six high windows end at t=60 s, but the interval since the start (t=0) is 120 s.
        _, decisions = run([5.0] * 20, smoothing_windows=1, consecutive_windows=6, min_control_interval_s=120)
        change = decisions[1]
        self.assertEqual(change["level"], "yuksek")
        self.assertEqual(change["simulation_step"], 120)

    def test_moves_one_level_per_decision(self):
        _, decisions = run([0.0] * 40, smoothing_windows=1, consecutive_windows=3, min_control_interval_s=0)
        self.assertEqual([d["level"] for d in decisions], ["orta", "dusuk"])

    def test_assembler_waits_for_all_lanes(self):
        assembler = WindowAssembler(CONFIG)
        records = window(10, 1.0)
        for record in records[:-1]:
            self.assertEqual(assembler.add(record), [])
        self.assertEqual(len(assembler.add(records[-1])), 1)

    def test_runs_are_independent(self):
        config = copy.deepcopy(CONFIG)
        engine = DecisionEngine(config)
        _, decisions = engine.process(window(10, 1.0, "a") + window(10, 1.0, "b"))
        self.assertEqual(sorted(d["run_id"] for d in decisions), ["a", "b"])


if __name__ == "__main__":
    unittest.main()
