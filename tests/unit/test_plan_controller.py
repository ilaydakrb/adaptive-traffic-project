"""Unit tests for src/control/plan_controller.py with a minimal fake of traci.trafficlight.

    python -m unittest discover -s tests/unit -v
"""

import sys
import types
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "control"))
from plan_controller import FIXED_PLAN, PlanController  # noqa: E402


class FakeTrafficLight:
    """A static program that advances phases by its durations; setPhaseDuration sets the remainder."""

    def __init__(self, durations):
        self.durations = list(durations)
        self.phase = 0
        self.spent = 0
        self.remaining = self.durations[0]
        self.phase_log = []  # (phase, length it actually ran)

    def advance(self):
        self.spent += 1
        self.remaining -= 1
        if self.remaining <= 0:
            self.phase_log.append((self.phase, self.spent))
            self.phase = (self.phase + 1) % len(self.durations)
            self.spent = 0
            self.remaining = self.durations[self.phase]

    # traci.trafficlight API used by the controller
    def getPhase(self, tls):
        return self.phase

    def getProgram(self, tls):
        return "fixed"

    def getAllProgramLogics(self, tls):
        phases = [object()] * len(self.durations)
        return [types.SimpleNamespace(programID="fixed", phases=phases)]

    def getSpentDuration(self, tls):
        return self.spent

    def setPhaseDuration(self, tls, seconds):
        self.remaining = seconds


def decision(durations, plan_id="J2_yuksek", step=100):
    return {"tls_id": "tls", "plan_id": plan_id, "intersection_label": "J2",
            "phase_durations_s": durations, "simulation_step": step}


def run(controller, light, seconds, start=1):
    for second in range(start, start + seconds):
        light.advance()
        controller.step(second)


class PlanControllerTest(unittest.TestCase):
    def setUp(self):
        self.light = FakeTrafficLight([39, 6, 39, 6])
        self.traci = types.SimpleNamespace(trafficlight=self.light)

    def test_plan_waits_for_cycle_start_and_keeps_yellow(self):
        controller = PlanController(self.traci, ["tls"], adaptive=True, log=lambda _: None)
        run(controller, self.light, 20)                      # in the middle of phase 0
        controller.submit(decision([70, 6, 38, 6]), second=20)
        run(controller, self.light, 69, start=21)            # phase 0 ends at 39, cycle at 90
        self.assertEqual(controller.plan_of("tls"), FIXED_PLAN)
        self.assertEqual(self.light.phase_log[:3], [(0, 39), (1, 6), (2, 39)])
        run(controller, self.light, 200, start=90)
        self.assertEqual(controller.plan_of("tls"), "J2_yuksek")
        self.assertEqual(controller.applied[0][0], 90)
        # From the first new cycle on: 70 s green, 6 s yellow, 38 s green, 6 s yellow.
        self.assertEqual(self.light.phase_log[4:8], [(0, 70), (1, 6), (2, 38), (3, 6)])
        self.assertGreater(controller.phase_checks["checked"], 4)
        self.assertEqual(controller.phase_checks["mismatches"], [])

    def test_fixed_strategy_ignores_decisions(self):
        controller = PlanController(self.traci, ["tls"], adaptive=False, log=lambda _: None)
        controller.submit(decision([70, 6, 38, 6]), second=1)
        run(controller, self.light, 200)
        self.assertEqual(controller.plan_of("tls"), FIXED_PLAN)
        self.assertTrue(all(length in (39, 6) for _, length in self.light.phase_log))

    def test_rejects_plan_with_wrong_phase_count(self):
        controller = PlanController(self.traci, ["tls"], adaptive=True, log=lambda _: None)
        with self.assertRaises(ValueError):
            controller.submit(decision([20, 6, 12, 6, 10, 6]), second=1)

    def test_latest_pending_decision_wins(self):
        controller = PlanController(self.traci, ["tls"], adaptive=True, log=lambda _: None)
        controller.submit(decision([70, 6, 38, 6], "J2_yuksek"), second=1)
        controller.submit(decision([30, 6, 18, 6], "J2_dusuk"), second=2)
        run(controller, self.light, 100)
        self.assertEqual(controller.plan_of("tls"), "J2_dusuk")


if __name__ == "__main__":
    unittest.main()
