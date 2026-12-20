"""Report figures (PNG) from the fixed and adaptive runs of the combined data set.

Two steps:

    python scripts/make_report_figures.py --export      # ClickHouse -> docs/results/veri/*.csv
    python scripts/make_report_figures.py               # CSV -> docs/results/sekiller/*.png

--export needs the Compose services (ClickHouse) and the two runs in ClickHouse; by default it
takes the newest birlesik fixed and adaptive runs of traffic.run_summary (or --fixed/--adaptive
RUN_ID). The CSV files are kept in Git, so the figures can be redrawn on another computer
without running the simulation again. Plotting needs matplotlib (requirements-report.txt).
"""

import argparse
import csv
import gzip
import json
import sys
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from base64 import b64encode
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src" / "analytics"))
from compare_runs import env_password  # noqa: E402

DATA = ROOT / "docs" / "results" / "veri"
FIGURES = ROOT / "docs" / "results" / "sekiller"
SCENARIOS = (("normal", "Normal", 0, 1200), ("yogun", "Yoğun", 1200, 2400), ("bozulma", "Bozulma", 2400, 3600))
LABELS = ("J1", "J2", "J3")
LEVEL_NAMES = {"dusuk": "düşük", "orta": "orta", "yuksek": "yüksek"}

# Categorical slots 1 and 2 of the reference palette: fixed = blue, adaptive = orange.
FIXED_COLOR, ADAPTIVE_COLOR = "#257de0", "#f47230"
TEXT, TEXT2, GRID = "#191919", "#666666", "#e4e4e4"
LEVEL_FILL = {"dusuk": "#ffffff", "orta": "#fde3d4", "yuksek": "#f9b48f"}  # one hue, light -> dark


# ---------------------------------------------------------------- export (ClickHouse -> CSV)

def clickhouse(query, url="http://127.0.0.1:8123"):
    request = urllib.request.Request(
        f"{url}/?query={urllib.parse.quote(query + ' FORMAT CSVWithNames')}",
        headers={"Authorization": "Basic " + b64encode(f"default:{env_password()}".encode()).decode()})
    with urllib.request.urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8")


def latest_run(strategy):
    rows = list(csv.DictReader(clickhouse(
        f"SELECT run_id FROM traffic.run_summary FINAL WHERE strategy = '{strategy}' "
        f"AND dataset = 'birlesik_3600' ORDER BY run_id DESC LIMIT 1").splitlines()))
    if not rows:
        raise SystemExit(f"traffic.run_summary içinde {strategy} koşusu yok.")
    return rows[0]["run_id"]


def export(fixed, adaptive):
    DATA.mkdir(parents=True, exist_ok=True)
    runs = f"('{fixed}', '{adaptive}')"
    queries = {
        # One row per run, 10 s window and intersection: mean halted vehicles (the decision indicator).
        "pencereler.csv": f"""
            SELECT run_id, strategy, window_start_s, scenario,
                   splitByChar('_', approach_id)[1] AS intersection,
                   round(sum(window_halted_vehicle_seconds) / 10, 4) AS halted_vehicles,
                   sum(queue_length) AS queue_end_of_window,
                   sum(passed_vehicle_count) AS passed_vehicles,
                   any(signal_plan) AS signal_plan
            FROM traffic.measurements WHERE run_id IN {runs}
            GROUP BY run_id, strategy, window_start_s, scenario, intersection
            ORDER BY strategy, intersection, window_start_s""",
        "kararlar.csv": f"""
            SELECT window_start_s, intersection_label AS intersection, previous_level, level, plan_id,
                   cycle_s, arrayStringConcat(arrayMap(x -> toString(x), green_s), '/') AS green_s,
                   indicator, threshold, consecutive_windows, latency_ms, reason
            FROM traffic.decisions WHERE run_id = '{adaptive}' ORDER BY window_start_s, intersection""",
        "ozet.csv": f"""
            SELECT run_id, strategy, scenario, begin_s, end_s, finished_trips, arrived_vehicles,
                   throughput_veh_h, mean_travel_time_s, mean_waiting_time_s, mean_time_loss_s,
                   mean_stops, mean_speed_m_s, mean_queue_veh, mean_co2_g, total_co2_kg, plan_changes
            FROM traffic.run_summary FINAL WHERE run_id IN {runs} ORDER BY strategy DESC, begin_s""",
        "gecikme.csv": f"""
            SELECT strategy, count() AS records,
                   round(avg(dateDiff('millisecond', produced_at, ingested_at))) AS mean_ms,
                   round(quantile(0.5)(dateDiff('millisecond', produced_at, ingested_at))) AS p50_ms,
                   round(quantile(0.95)(dateDiff('millisecond', produced_at, ingested_at))) AS p95_ms,
                   max(dateDiff('millisecond', produced_at, ingested_at)) AS max_ms
            FROM traffic.measurements WHERE run_id IN {runs} GROUP BY strategy ORDER BY strategy DESC""",
    }
    for name, query in queries.items():
        (DATA / name).write_text(clickhouse(" ".join(query.split())), encoding="utf-8", newline="")
        print(f"{DATA / name} yazıldı")


# ---------------------------------------------------------------- figures (CSV -> PNG)

def read_csv(name):
    with open(DATA / name, encoding="utf-8") as handle:
        return list(csv.DictReader(handle))


def moving_average(values, k=9):
    out = []
    for i in range(len(values)):
        window = values[max(0, i - k + 1): i + 1]
        out.append(sum(window) / len(window))
    return out


def style(plt):
    plt.rcParams.update({
        "font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": TEXT2,
        "xtick.color": TEXT2, "ytick.color": TEXT2, "axes.titlesize": 11, "axes.titlecolor": TEXT,
        "axes.titleweight": "bold", "axes.spines.top": False, "axes.spines.right": False,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8, "axes.axisbelow": True,
        "legend.frameon": False, "savefig.dpi": 200, "savefig.bbox": "tight"})


def scenario_bands(ax, top_label=True):
    for i, (_, name, begin, end) in enumerate(SCENARIOS):
        if i % 2:
            ax.axvspan(begin / 60, end / 60, color="#f4f4f4", zorder=0, lw=0)
        if top_label:
            ax.text((begin + end) / 120, 1.01, name, transform=ax.get_xaxis_transform(),
                    ha="center", va="bottom", color=TEXT2, fontsize=9)
    ax.set_xlim(0, 60)
    ax.set_xticks(range(0, 61, 10))


def figure_metrics(plt):
    rows = read_csv("ozet.csv")
    by = {(r["strategy"], r["scenario"]): r for r in rows}
    metrics = (("mean_waiting_time_s", "Bekleme süresi", "s/araç", True),
               ("mean_queue_veh", "Kuyruk (3 kavşak)", "duran araç", True),
               ("mean_travel_time_s", "Seyahat süresi", "s/araç", True),
               ("mean_stops", "Durma sayısı", "kez/araç", True),
               ("throughput_veh_h", "Throughput", "araç/saat", False),
               ("mean_co2_g", "CO₂ salımı", "g/araç", True))
    fig, axes = plt.subplots(2, 3, figsize=(11, 6.2))
    x = range(len(SCENARIOS))
    for ax, (key, title, unit, lower_better) in zip(axes.flat, metrics):
        fixed = [float(by[("fixed", s)][key]) for s, *_ in SCENARIOS]
        adaptive = [float(by[("adaptive", s)][key]) for s, *_ in SCENARIOS]
        ax.bar([i - 0.19 for i in x], fixed, 0.36, color=FIXED_COLOR, label="Sabit (90 s)")
        ax.bar([i + 0.19 for i in x], adaptive, 0.36, color=ADAPTIVE_COLOR, label="Adaptif")
        top = max(fixed + adaptive)
        for i, (f, a) in enumerate(zip(fixed, adaptive)):
            change = (a - f) / f * 100
            better = (change < 0) == lower_better
            mark = "" if abs(change) < 1 else (" ✓" if better else " ✗")
            text = f"{change:+.1f}".replace("-", "−").replace(".", ",") + f" %{mark}"
            ax.text(i, max(f, a) + top * 0.03, text, ha="center", va="bottom", fontsize=8.5, color=TEXT)
        ax.set_title(title, loc="left")
        ax.set_ylabel(unit)
        ax.set_xticks(list(x), [name for _, name, *_ in SCENARIOS])
        ax.set_ylim(0, top * 1.2)
        ax.grid(axis="x", visible=False)
    handles, labels = axes.flat[0].get_legend_handles_labels()
    fig.legend(handles, labels, loc="upper center", ncol=2, bbox_to_anchor=(0.5, 1.02))
    fig.text(0.5, -0.01, "Etiket: adaptifin sabite göre değişimi. ✓ adaptif daha iyi, ✗ daha kötü "
             "(|değişim| < %1 işaretsiz). Throughput'ta yüksek değer iyidir, diğerlerinde düşük.",
             ha="center", color=TEXT2, fontsize=8.5)
    fig.tight_layout(rect=(0, 0.01, 1, 0.96))
    return fig


def window_series(rows, strategy, intersection=None):
    sums = defaultdict(float)
    for r in rows:
        if r["strategy"] == strategy and (intersection is None or r["intersection"] == intersection):
            sums[int(r["window_start_s"])] += float(r["halted_vehicles"])
    times = sorted(sums)
    return times, [sums[t] for t in times]


def figure_queue_time(plt):
    rows = read_csv("pencereler.csv")
    fig, ax = plt.subplots(figsize=(11, 4.2))
    scenario_bands(ax)
    for strategy, color, label in (("fixed", FIXED_COLOR, "Sabit (90 s)"), ("adaptive", ADAPTIVE_COLOR, "Adaptif")):
        times, values = window_series(rows, strategy)
        minutes = [(t + 10) / 60 for t in times]
        ax.plot(minutes, moving_average(values), color=color, lw=2, label=label)
    ax.set_xlabel("Simülasyon zamanı (dakika); 10 s pencereler, 90 s (bir sabit döngü) hareketli ortalama")
    ax.set_ylabel("Duran araç (3 kavşak toplamı)")
    ax.set_ylim(bottom=0)
    ax.legend(loc="upper left")
    fig.tight_layout()
    return fig


def figure_levels(plt):
    rows = read_csv("pencereler.csv")
    decisions = read_csv("kararlar.csv")
    config = json.loads((ROOT / "configs" / "decision" / "threshold_plans.json").read_text(encoding="utf-8"))
    thresholds = {i["label"]: i["thresholds"] for i in config["intersections"]}
    k = config["smoothing_windows"]
    fig, axes = plt.subplots(3, 1, figsize=(11, 7.4), sharex=True)
    for n, (ax, label) in enumerate(zip(axes, LABELS)):
        scenario_bands(ax, top_label=(n == 0))
        # Level spans from the decisions: a decision on window [t, t+10) takes effect from t+10 s.
        changes = [(int(d["window_start_s"]) + 10, d["level"]) for d in decisions if d["intersection"] == label]
        for i, (start, level) in enumerate(changes):
            end = changes[i + 1][0] if i + 1 < len(changes) else 3600
            ax.axvspan(start / 60, end / 60, color=LEVEL_FILL[level], zorder=0.5, lw=0)
        times, values = window_series(rows, "adaptive", label)
        ax.plot([(t + 10) / 60 for t in times], moving_average(values, k), color=ADAPTIVE_COLOR, lw=1.8,
                label="Gösterge (adaptif koşu, 90 s ort.)")
        for level, ls in (("orta", "--"), ("yuksek", ":")):
            for edge in ("up", "down"):
                value = thresholds[label][level][edge]
                ax.axhline(value, color=TEXT2, lw=0.9, ls=ls, alpha=0.9 if edge == "up" else 0.5)
            ax.text(60.3, thresholds[label][level]["up"], f"{LEVEL_NAMES[level]} ↑ {thresholds[label][level]['up']:g}",
                    va="center", fontsize=8, color=TEXT2, clip_on=False)
        ax.set_ylabel(f"{label}\nduran araç")
        ax.set_ylim(0, max(max(moving_average(values, k)), thresholds[label]["yuksek"]["up"]) * 1.12)
    axes[-1].set_xlabel("Simülasyon zamanı (dakika)")
    from matplotlib.patches import Patch
    from matplotlib.lines import Line2D
    handles = [Line2D([], [], color=ADAPTIVE_COLOR, lw=1.8, label="Gösterge (90 s ort.)"),
               Line2D([], [], color=TEXT2, lw=0.9, ls="--", label="orta eşikleri (çıkış / iniş)"),
               Line2D([], [], color=TEXT2, lw=0.9, ls=":", label="yüksek eşikleri (çıkış / iniş)")]
    handles += [Patch(facecolor=LEVEL_FILL[lv], edgecolor=GRID, label=f"Plan: {LEVEL_NAMES[lv]}")
                for lv in ("dusuk", "orta", "yuksek")]
    fig.legend(handles=handles, loc="upper center", ncol=6, fontsize=8.5, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout(rect=(0, 0, 0.97, 0.955))
    return fig


def lane_shapes(net_path):
    with gzip.open(net_path) as handle:
        root = ET.parse(handle).getroot()
    edges, junctions = {}, {}
    for edge in root.iter("edge"):
        if edge.get("function") == "internal":
            continue
        lanes = edge.findall("lane")
        if lanes:
            shape = lanes[len(lanes) // 2].get("shape")
            edges[edge.get("id")] = ([tuple(map(float, p.split(","))) for p in shape.split()], len(lanes))
    for junction in root.iter("junction"):
        junctions[junction.get("id")] = (float(junction.get("x")), float(junction.get("y")))
    return edges, junctions


def figure_network(plt):
    edges, junctions = lane_shapes(ROOT / "configs" / "sumo" / "birlesik_3600.net.xml.gz")
    config = json.loads((ROOT / "configs" / "decision" / "threshold_plans.json").read_text(encoding="utf-8"))
    approaches = json.loads((ROOT / "src" / "traffic" / "approaches.json").read_text(encoding="utf-8"))
    measured = {a["edge_id"] for a in approaches}
    centers = {i["label"]: junctions[i["junction_id"]] for i in config["intersections"]}
    xs = [c[0] for c in centers.values()]
    ys = [c[1] for c in centers.values()]
    pad = 260
    box = (min(xs) - pad, max(xs) + pad, min(ys) - pad * 0.7, max(ys) + pad * 0.7)
    fig, ax = plt.subplots(figsize=(11, 5.2))
    for edge_id, (points, lanes) in edges.items():
        px, py = zip(*points)
        color, width, z = "#b9b9b9", 0.8 + 0.9 * lanes, 1
        if edge_id in measured:
            color, width, z = FIXED_COLOR, 1.2 + 1.1 * lanes, 3
        if edge_id == "1037344617#2":
            color, width, z = "#ec4647", 1.2 + 1.1 * lanes, 4
        ax.plot(px, py, color=color, lw=width, solid_capstyle="round", zorder=z)
    for label, (x, y) in centers.items():
        ax.scatter([x], [y], s=260, color="white", edgecolor=TEXT, lw=1.5, zorder=5)
        ax.text(x, y, label, ha="center", va="center", fontsize=9, fontweight="bold", color=TEXT, zorder=6)
    ax.set_xlim(box[0], box[1])
    ax.set_ylim(box[2], box[3])
    ax.set_aspect("equal")
    ax.grid(False)
    ax.set_xticks([])
    ax.set_yticks([])
    for spine in ax.spines.values():
        spine.set_visible(False)
    from matplotlib.lines import Line2D
    ax.legend(handles=[Line2D([], [], color="#b9b9b9", lw=2.5, label="Yol ağı (SUMO, OSM'den)"),
                       Line2D([], [], color=FIXED_COLOR, lw=3.5, label="Ölçülen giriş kolları (17 şerit)"),
                       Line2D([], [], color="#ec4647", lw=3.5, label="Bozulmada 2 şeridi kapanan kenar")],
              loc="lower left", fontsize=8.5, frameon=True, facecolor="white", edgecolor=GRID, framealpha=0.95)
    (x1, y1), (x2, y2) = centers["J1"], centers["J2"]
    import math
    ax.text((x1 + x2) / 2, (y1 + y2) / 2 + 32, "Baraj Yolu", ha="center", va="bottom", fontsize=9,
            color=TEXT, style="italic", rotation=math.degrees(math.atan2(y2 - y1, x2 - x1)),
            rotation_mode="anchor", bbox=dict(fc="white", ec="none", pad=0.5, alpha=0.8))
    ax.plot([box[1] - 140, box[1] - 40], [box[2] + 30] * 2, color=TEXT, lw=2)
    ax.text(box[1] - 90, box[2] + 42, "100 m", ha="center", fontsize=8, color=TEXT)
    ax.text(1, -0.03, "Harita verisi © OpenStreetMap katkıcıları (ODbL)", transform=ax.transAxes,
            ha="right", va="top", fontsize=8, color=TEXT2)
    fig.tight_layout()
    return fig


def figure_architecture(plt):
    from matplotlib.patches import FancyArrowPatch, FancyBboxPatch
    fig, ax = plt.subplots(figsize=(12, 6.6))
    ax.set_xlim(0, 12)
    ax.set_ylim(-0.1, 7)
    ax.axis("off")

    def group(x, y, w, h, title, bottom=False):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.15",
                                    fc="#f7f7f7", ec="#c8c8c8", lw=1, ls="--"))
        ax.text(x + 0.15, y + 0.07 if bottom else y + h - 0.12, title, ha="left",
                va="bottom" if bottom else "top", fontsize=9.5, color=TEXT2, fontweight="bold")

    def box(x, y, w, h, title, body, color):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.1",
                                    fc="white", ec=color, lw=1.6))
        ax.add_patch(FancyBboxPatch((x, y + h - 0.08), w, 0.08, boxstyle="square,pad=0", fc=color, ec=color))
        ax.text(x + w / 2, y + h - 0.22, title, ha="center", va="top", fontsize=10, fontweight="bold", color=TEXT)
        ax.text(x + w / 2, y + h - 0.58, body, ha="center", va="top", fontsize=8.3, color=TEXT2, linespacing=1.35)

    def arrow(start, end, label="", offset=(0, 0.12), rad=0.0, color=TEXT, both=False):
        ax.add_patch(FancyArrowPatch(start, end, arrowstyle="<|-|>" if both else "-|>", mutation_scale=13,
                                     lw=1.3, color=color, connectionstyle=f"arc3,rad={rad}", shrinkA=2, shrinkB=2))
        if label:
            mx, my = (start[0] + end[0]) / 2 + offset[0], (start[1] + end[1]) / 2 + offset[1]
            ax.text(mx, my, label, ha="center", va="bottom", fontsize=8, color=TEXT,
                    bbox=dict(fc="white", ec="none", pad=1))

    group(0.15, 0.0, 4.4, 5.15, "Ana makine (Windows): SUMO + Python", bottom=True)
    group(5.0, 0.0, 6.85, 6.85, "Docker Compose (compose.yaml)")
    box(0.5, 5.75, 3.7, 1.05, "OpenStreetMap", "Baraj Yolu, Ümraniye (İstanbul)", "#8a8a8a")
    box(0.5, 3.35, 3.7, 1.35, "SUMO 1.28", "birlesik_3600 ağı ve sentetik talep\n0–20 dk normal, 20–40 dk yoğun,\n40–60 dk bozulma · tohum 42", "#008a17")
    box(0.5, 0.45, 3.7, 2.45, "Python üretici (kafka_producer.py)",
        "TraCI ile 10 s'de bir 17 şerit ölçümü\n--strategy fixed | adaptive\nplan_controller: kararı döngü\nbaşında (faz 0) ışığa uygular\nkoşu sonu özet: tripinfo, CO₂", ADAPTIVE_COLOR)
    box(5.4, 3.5, 2.7, 1.9, "Apache Kafka 4.4", "konu: traffic.measurements\n(anahtar: kavşak, 3 bölüm)\n\nkonu: traffic.decisions", "#6a4ce2")
    box(8.85, 4.0, 2.75, 2.1, "Spark 4.3 Structured\nStreaming", "\nthreshold_decision_job.py\ngösterge: duran araç (K=9 ort.)\nN=9 ardışık pencere\nhisterezis, en az 120 s", FIXED_COLOR)
    box(8.85, 0.45, 2.75, 2.2, "ClickHouse 26.10", "measurements · decisions\ndecision_state · run_summary", "#f2a600")
    box(5.4, 1.0, 2.7, 1.45, "Grafana 12.4", "canlı pano: senaryo, plan,\nkuyruk, kararlar, gecikme", "#ee7fac")

    arrow((2.35, 5.75), (2.35, 4.7))
    ax.text(2.5, 5.32, "OSM Web Wizard / netconvert", ha="left", va="center", fontsize=8, color=TEXT,
            bbox=dict(fc="#f7f7f7", ec="none", pad=1))
    arrow((2.35, 3.35), (2.35, 2.9), "TraCI", offset=(0.35, -0.12), both=True)
    arrow((4.2, 2.45), (5.4, 4.55), "ölçüm (JSON)", offset=(-0.15, 0.0))
    arrow((5.4, 3.85), (4.2, 1.95), "karar (plan)", offset=(0.25, -0.3))
    arrow((8.1, 5.0), (8.85, 5.35), "ölçümler", offset=(0, 0.04))
    arrow((8.85, 4.35), (8.1, 4.0), "kararlar", offset=(0.0, -0.28))
    arrow((10.22, 4.0), (10.22, 2.65), "ölçüm + karar", offset=(0.62, -0.1))
    arrow((4.2, 0.7), (8.85, 0.7), "koşu özeti (HTTP)", offset=(0.4, 0.0))
    arrow((8.85, 1.95), (8.1, 1.7), "SQL", offset=(0.05, 0.06))
    fig.tight_layout()
    return fig


def figures():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    style(plt)
    FIGURES.mkdir(parents=True, exist_ok=True)
    for name, make in (("sekil1_ag.png", figure_network), ("sekil2_mimari.png", figure_architecture),
                       ("sekil3_olculer.png", figure_metrics), ("sekil4_kuyruk_zaman.png", figure_queue_time),
                       ("sekil5_plan_seviyeleri.png", figure_levels)):
        fig = make(plt)
        fig.savefig(FIGURES / name, facecolor="white")
        plt.close(fig)
        print(f"{FIGURES / name} yazıldı")


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--export", action="store_true", help="Write the CSV files from ClickHouse first")
    parser.add_argument("--fixed", help="Fixed run_id (default: newest in traffic.run_summary)")
    parser.add_argument("--adaptive", help="Adaptive run_id (default: newest in traffic.run_summary)")
    args = parser.parse_args()
    if args.export:
        export(args.fixed or latest_run("fixed"), args.adaptive or latest_run("adaptive"))
    figures()


if __name__ == "__main__":
    main()
