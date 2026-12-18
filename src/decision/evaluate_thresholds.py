"""Replay a measurement JSONL file through the threshold logic, to choose N and the thresholds.

    python src/decision/evaluate_thresholds.py data/output/birlesik_fixed_<...>.jsonl
    python src/decision/evaluate_thresholds.py <file> --consecutive 3 6 9 20 --smoothing 1 9

For every (smoothing, N) pair it prints, per intersection, how many plan changes the run would
cause and how many windows each scenario spends on each level. The file must be in the
current record format (src/traffic/collect_measurements.py).
"""

import argparse
import copy
import json
from collections import Counter, defaultdict
from datetime import datetime, timezone

from threshold_logic import DecisionEngine, load_config


def replay(records, config):
    engine = DecisionEngine(config)
    states, decisions = engine.process(records, now=datetime.now(timezone.utc))
    return states, decisions


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("jsonl")
    parser.add_argument("--consecutive", type=int, nargs="+", default=[3, 6, 9, 20])
    parser.add_argument("--smoothing", type=int, nargs="+", default=[1, 9])
    parser.add_argument("--decisions", action="store_true", help="Print every plan change")
    args = parser.parse_args()

    with open(args.jsonl, encoding="utf-8") as stream:
        records = [json.loads(line) for line in stream]
    base = load_config()
    for smoothing in args.smoothing:
        for needed in args.consecutive:
            config = copy.deepcopy(base)
            config["smoothing_windows"], config["consecutive_windows"] = smoothing, needed
            states, decisions = replay(records, config)
            print(f"yumusatma K={smoothing}, ardisik N={needed}")
            for label in sorted({s["intersection_label"] for s in states}):
                time_on = defaultdict(Counter)
                for state in states:
                    if state["intersection_label"] == label:
                        time_on[state["scenario"]][state["level"]] += 1
                changes = [d for d in decisions if d["intersection_label"] == label and d["previous_level"]]
                spread = "  ".join(f"{scenario}: " + " ".join(f"{lvl}={n}" for lvl, n in sorted(c.items()))
                                   for scenario, c in time_on.items())
                print(f"  {label}: {len(changes):2} degisim | {spread}")
                if args.decisions:
                    for d in changes:
                        print(f"      t={d['simulation_step']:>4}s {d['scenario']:<8} "
                              f"{d['previous_level']}->{d['level']}  gosterge {d['indicator']}")


if __name__ == "__main__":
    main()
