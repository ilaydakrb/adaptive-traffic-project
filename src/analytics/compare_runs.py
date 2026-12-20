"""Fixed vs adaptive comparison table per scenario, from two run summaries.

A summary is data/output/<run_id>_summary.json, written by src/streaming/kafka_producer.py at
the end of a run (figures: src/analytics/run_metrics.py). Change % = (adaptive - fixed) / fixed;
for waiting, queue, travel time, time loss, stops and CO2 a negative change is better, for
throughput and speed a positive one.

    python src/analytics/compare_runs.py                         # latest birlesik fixed and adaptive
    python src/analytics/compare_runs.py --fixed RUN_ID --adaptive RUN_ID
    python src/analytics/compare_runs.py --markdown sonuc.md                  # table also to a file
    python src/analytics/compare_runs.py --load data/output/X_summary.json   # into ClickHouse

The Grafana dashboard reads the same figures from ClickHouse traffic.run_summary.
"""

import argparse
import json
import os
import sys
import urllib.parse
import urllib.request
from base64 import b64encode
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from run_metrics import TRIP_METRICS  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "data" / "output"
SCENARIO_ORDER = ("normal", "yogun", "bozulma")
SCENARIO_NAMES = {"normal": "Normal", "yogun": "Yoğun", "bozulma": "Bozulma"}
COLUMNS = ("run_id", "strategy", "dataset", "scenario", "begin_s", "end_s", "finished_trips",
           "arrived_vehicles", "throughput_veh_h", "mean_travel_time_s", "mean_waiting_time_s",
           "mean_time_loss_s", "mean_stops", "mean_speed_m_s", "mean_queue_veh", "mean_co2_g",
           "total_co2_kg", "plan_changes")


def plan_changes(summary):
    """Plan changes after each light's first plan (the first one replaces the fixed program)."""
    lights = {change["tls_id"] for change in summary["plan_changes_applied"]}
    return len(summary["plan_changes_applied"]) - len(lights)


def summary_path(run_id_or_path):
    path = Path(run_id_or_path)
    return path if path.suffix == ".json" else OUTPUT / f"{run_id_or_path}_summary.json"


def latest(strategy, dataset="birlesik"):
    """Newest summary of a strategy that has the comparison figures (CO2 and queue)."""
    for path in sorted(OUTPUT.glob(f"{dataset}_{strategy}_*_summary.json"), reverse=True):
        trips = json.loads(path.read_text(encoding="utf-8"))["trips_by_departure_scenario"]
        if all("mean_co2_g" in t and "mean_queue_veh" in t for t in trips.values()):
            return path
    raise SystemExit(f"data/output içinde karşılaştırma ölçüleri olan {dataset} {strategy} koşusu yok; "
                     f"önce src/streaming/kafka_producer.py --strategy {strategy} çalıştır.")


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def change(fixed, adaptive):
    if fixed in (None, 0) or adaptive is None:
        return None
    return 100 * (adaptive - fixed) / fixed


def fmt(value, digits=2):
    return "-" if value is None else f"{value:.{digits}f}"


def comparison_rows(fixed, adaptive):
    rows = []
    for scenario in SCENARIO_ORDER:
        f = fixed["trips_by_departure_scenario"].get(scenario)
        a = adaptive["trips_by_departure_scenario"].get(scenario)
        if f is None or a is None:
            continue
        for key, label, unit, lower_better in TRIP_METRICS:
            rows.append((scenario, label, unit, f.get(key), a.get(key), change(f.get(key), a.get(key)),
                         lower_better))
    return rows


def markdown(fixed, adaptive):
    lines = [
        "# Sabit ve adaptif karşılaştırma (birleşik veri seti, senaryo bazında)",
        "",
        "Değişim % = (adaptif − sabit) / sabit. Üretim: `python src/analytics/compare_runs.py --markdown ...`.",
        "",
        f"Sabit koşu: `{fixed['run_id']}`  ",
        f"Adaptif koşu: `{adaptive['run_id']}` (başlangıç planlarından sonra {plan_changes(adaptive)} plan değişikliği)",
        "",
        "| Senaryo | Ölçü | Birim | Sabit | Adaptif | Değişim % |",
        "|---|---|---|---:|---:|---:|",
    ]
    for scenario, label, unit, f, a, pct, lower_better in comparison_rows(fixed, adaptive):
        better = "" if pct is None or abs(pct) < 1 else (" ✓" if (pct < 0) == lower_better else " ✗")
        lines.append(f"| {SCENARIO_NAMES[scenario]} | {label} | {unit} | {fmt(f)} | {fmt(a)} | "
                     f"{'-' if pct is None else f'{pct:+.1f}'}{better} |")
    unfinished = [(s["strategy"], s.get("unfinished_at_end")) for s in (fixed, adaptive)]
    if all(u for _, u in unfinished):
        lines += ["", "Koşu sonunda yolda kalan araç (tamamlanmamış yolculuk): " + ", ".join(
            f"{'sabit' if name == 'fixed' else 'adaptif'} {u['running']} (+{u['waiting_to_insert']} giriş bekliyor)"
            for name, u in unfinished)]
    lines += ["", "✓: adaptif daha iyi, ✗: adaptif daha kötü (|değişim| < %1 işaretsiz)."]
    return "\n".join(lines) + "\n"


def env_password():
    if os.environ.get("CLICKHOUSE_PASSWORD"):
        return os.environ["CLICKHOUSE_PASSWORD"]
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8").splitlines():
            if line.startswith("CLICKHOUSE_PASSWORD="):
                return line.split("=", 1)[1].strip()
    return ""


def load_into_clickhouse(paths, url=None, user="default"):
    """Insert the per-scenario figures of each summary into traffic.run_summary."""
    url = url or os.environ.get("CLICKHOUSE_HTTP", "http://127.0.0.1:8123")
    rows = []
    for path in paths:
        summary = load(path)
        for scenario, figures in summary["trips_by_departure_scenario"].items():
            row = {"run_id": summary["run_id"], "strategy": summary["strategy"],
                   "dataset": summary["dataset"], "scenario": scenario,
                   "plan_changes": plan_changes(summary), **figures}
            rows.append(json.dumps({k: row.get(k) for k in COLUMNS}, ensure_ascii=False))
    query = "INSERT INTO traffic.run_summary (" + ", ".join(COLUMNS) + ") FORMAT JSONEachRow"
    request = urllib.request.Request(
        f"{url}/?query={urllib.parse.quote(query)}", data="\n".join(rows).encode("utf-8"), method="POST",
        headers={"Authorization": "Basic " + b64encode(f"{user}:{env_password()}".encode()).decode()})
    with urllib.request.urlopen(request, timeout=10) as response:
        response.read()
    return len(rows)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fixed", help="run_id or summary path (default: latest birlesik fixed)")
    parser.add_argument("--adaptive", help="run_id or summary path (default: latest birlesik adaptive)")
    parser.add_argument("--markdown", help="Also write the table to this Markdown file")
    parser.add_argument("--load", nargs="+", metavar="SUMMARY", help="Only load these summaries into ClickHouse")
    args = parser.parse_args()
    if args.load:
        count = load_into_clickhouse([summary_path(p) for p in args.load])
        print(f"{count} satır traffic.run_summary tablosuna yazıldı.")
        return
    fixed = load(summary_path(args.fixed) if args.fixed else latest("fixed"))
    adaptive = load(summary_path(args.adaptive) if args.adaptive else latest("adaptive"))
    text = markdown(fixed, adaptive)
    print(text)
    if args.markdown:
        Path(args.markdown).parent.mkdir(parents=True, exist_ok=True)
        Path(args.markdown).write_text(text, encoding="utf-8")


if __name__ == "__main__":
    main()
