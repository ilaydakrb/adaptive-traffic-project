"""Apply threshold-decision plans to SUMO traffic lights through TraCI.

A decision (one JSON record of the Kafka topic traffic.decisions, see src/decision) carries
`phase_durations_s`: the full phase sequence of the signal program, green and yellow phases in
order. The controller keeps the program SUMO already runs (`fixed`, same phase states) and only
changes how long each phase lasts:

- a new plan waits until the light starts phase 0 again (cycle boundary), so a running green is
  never cut short and every yellow phase is kept;
- at the start of every phase the controller sets that phase's duration from the active plan
  (traci.trafficlight.setPhaseDuration), so the order green -> yellow -> next green is SUMO's own.

With strategy "fixed" the controller ignores decisions and the program runs unchanged; the
records then carry signal_plan "fixed", the same as before.
"""

import json

from kafka import KafkaConsumer, TopicPartition

FIXED_PLAN = "fixed"


class PlanController:
    def __init__(self, traci, tls_ids, adaptive, log=print):
        self.traci = traci
        self.adaptive = adaptive
        self.log = log
        self.active = {tls: FIXED_PLAN for tls in tls_ids}      # plan_id running now
        self.durations = {tls: None for tls in tls_ids}         # its phase durations
        self.pending = {}                                       # tls -> decision waiting for phase 0
        self.last_phase = {tls: traci.trafficlight.getPhase(tls) for tls in tls_ids}
        self.phase_counts = {tls: self._phase_count(tls) for tls in tls_ids}
        self.applied = []                                       # (second, tls, plan_id, decision step)
        self.phase_started = {tls: 0 for tls in tls_ids}
        self.phase_plan = {tls: (FIXED_PLAN, None) for tls in tls_ids}  # plan and length meant for the running phase
        self.phase_checks = {"checked": 0, "mismatches": []}    # ran phase length vs plan

    def _phase_count(self, tls):
        program = self.traci.trafficlight.getProgram(tls)
        for logic in self.traci.trafficlight.getAllProgramLogics(tls):
            if logic.programID == program:
                return len(logic.phases)
        raise RuntimeError(f"No program logic {program} for {tls}")

    def submit(self, decision, second):
        """Queue a decision; it takes effect at the light's next cycle start."""
        if not self.adaptive:
            return
        tls = decision["tls_id"]
        if tls not in self.active:
            return
        durations = decision["phase_durations_s"]
        if len(durations) != self.phase_counts[tls]:
            raise ValueError(f"{decision['plan_id']}: {len(durations)} durations for "
                             f"{self.phase_counts[tls]} phases of {tls}")
        if decision["plan_id"] == self.active[tls] and tls not in self.pending:
            return
        self.pending[tls] = {**decision, "received_s": second}

    def step(self, second):
        """Call once after every simulationStep."""
        if not self.adaptive:
            return
        for tls, previous in self.last_phase.items():
            phase = self.traci.trafficlight.getPhase(tls)
            if phase == previous:
                continue
            self.last_phase[tls] = phase
            self._check_finished_phase(tls, previous, second)
            if phase == 0 and tls in self.pending:
                decision = self.pending.pop(tls)
                self.active[tls] = decision["plan_id"]
                self.durations[tls] = decision["phase_durations_s"]
                self.applied.append((second, tls, decision["plan_id"], decision["simulation_step"]))
                self.log(f"t={second:>4}s  {decision['intersection_label']}: plan {decision['plan_id']} "
                         f"uygulandi (karar t={decision['simulation_step']}s, "
                         f"alindi t={decision['received_s']}s), fazlar {decision['phase_durations_s']}")
            if self.durations[tls] is not None:
                spent = self.traci.trafficlight.getSpentDuration(tls)
                self.traci.trafficlight.setPhaseDuration(tls, max(self.durations[tls][phase] - spent, 1))
                self.phase_plan[tls] = (self.active[tls], self.durations[tls][phase])
            else:
                self.phase_plan[tls] = (FIXED_PLAN, None)

    def _check_finished_phase(self, tls, phase, second):
        """Compare how long the phase that just ended ran with the length the plan set."""
        ran = second - self.phase_started[tls]
        self.phase_started[tls] = second
        plan, meant = self.phase_plan[tls]
        if meant is None:
            return
        self.phase_checks["checked"] += 1
        if ran != meant:
            self.phase_checks["mismatches"].append(
                {"second": second, "tls_id": tls, "plan_id": plan, "phase": phase, "ran_s": ran, "plan_s": meant})

    def plan_of(self, tls):
        return self.active[tls]


class DecisionListener:
    """Non-blocking reader of traffic.decisions for one run, starting from the current end."""

    def __init__(self, bootstrap, topic, run_id):
        self.run_id = run_id
        self.consumer = KafkaConsumer(
            bootstrap_servers=bootstrap, group_id=None, enable_auto_commit=False,
            client_id=f"traffic-plan-controller-{run_id}",
            value_deserializer=lambda raw: json.loads(raw),
        )
        partitions = [TopicPartition(topic, p) for p in (self.consumer.partitions_for_topic(topic) or [])]
        if not partitions:
            raise RuntimeError(f"Kafka topic {topic} yok; once src/streaming/topics.py calistir")
        self.consumer.assign(partitions)
        self.consumer.seek_to_end(*partitions)
        for partition in partitions:  # resolve the end offsets now, before the run produces
            self.consumer.position(partition)

    def poll(self):
        decisions = []
        for messages in self.consumer.poll(timeout_ms=0).values():
            decisions.extend(m.value for m in messages if m.value.get("run_id") == self.run_id)
        return sorted(decisions, key=lambda d: d["simulation_step"])

    def close(self):
        self.consumer.close()
