"""Run a SUMO scenario under TraCI and publish its 10 s lane measurements to Kafka.

The records are the ones src/traffic/collect_measurements.py writes to JSONL, with one extra
field, produced_at: wall-clock UTC when the record was handed to the Kafka producer, for
end-to-end latency. The Kafka message timestamp carries the same instant, the message key is
intersection_id.

    python src/streaming/kafka_producer.py --duration 600 --speed 20
    python src/streaming/kafka_producer.py --speed 0            # as fast as SUMO runs
    python src/streaming/kafka_producer.py --gui --speed 5      # demo with SUMO-GUI
    python src/streaming/kafka_producer.py --strategy adaptive --speed 5   # closed loop

With --strategy adaptive the run also reads its own plan decisions from traffic.decisions
(written by src/decision/threshold_decision_job.py, which must be running) and applies them
through src/control/plan_controller.py. --strategy fixed ignores decisions. Both write a trip
summary per scenario to data/output/<run_id>_summary.json for the fixed/adaptive comparison
(src/analytics/run_metrics.py) and load it into ClickHouse traffic.run_summary for Grafana
(skip with --no-clickhouse-summary; src/analytics/compare_runs.py can load it later).
"""

import argparse
import json
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from kafka import KafkaProducer

from topics import DECISIONS_TOPIC, DEFAULT_BOOTSTRAP, MEASUREMENTS_TOPIC, ensure_topics

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "traffic"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "control"))
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analytics"))
import collect_measurements as cm  # noqa: E402
import run_metrics  # noqa: E402
from plan_controller import DecisionListener, PlanController  # noqa: E402


def clickhouse_time(epoch_ms):
    # ClickHouse DateTime64(3, 'UTC') reads this form with its default input format.
    moment = datetime.fromtimestamp(epoch_ms / 1000, timezone.utc)
    return moment.strftime("%Y-%m-%d %H:%M:%S.%f")[:-3]


def make_producer(bootstrap):
    return KafkaProducer(
        bootstrap_servers=bootstrap,
        client_id="traffic-sumo-producer",
        acks="all",
        linger_ms=20,
        # A short broker stall (e.g. a busy Docker VM) briefly leaves partitions without a leader;
        # retry instead of ending the run. One request in flight keeps the records in order.
        retries=10,
        retry_backoff_ms=500,
        max_in_flight_requests_per_connection=1,
        key_serializer=lambda key: key.encode("utf-8"),
        value_serializer=lambda value: json.dumps(value, allow_nan=False).encode("utf-8"),
    )


def publish(producer, topic, windows, speed, log=print, after_window=None):
    """Send every window's records; with speed > 0, hold simulation time to speed x wall time.

    after_window(second) runs after each window is sent (the adaptive run reads decisions there).
    """
    started = time.monotonic()
    sent = 0
    failures = []
    for second, records in windows:
        if speed > 0:
            delay = started + second / speed - time.monotonic()
            if delay > 0:
                time.sleep(delay)
        for record in records:
            produced_ms = int(time.time() * 1000)
            record["produced_at"] = clickhouse_time(produced_ms)
            future = producer.send(topic, key=record["intersection_id"], value=record,
                                   timestamp_ms=produced_ms)
            future.add_errback(failures.append)
            sent += 1
        if failures:
            raise RuntimeError(f"Kafka gönderimi başarısız: {failures[0]!r}")
        if after_window is not None:
            producer.flush()
            after_window(second)
        if second % 60 == 0:
            scenario = records[0]["scenario"] if records else "-"
            log(f"t={second:>4}s  {scenario:<8} toplam {sent} mesaj, "
                f"{time.monotonic() - started:.1f} s geçti")
    producer.flush()
    if failures:
        raise RuntimeError(f"Kafka gönderimi başarısız: {failures[0]!r}")
    return sent, time.monotonic() - started


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--scenario", choices=cm.SCENARIOS, default="birlesik_3600")
    parser.add_argument("--duration", type=int, default=3600, help="Simulation seconds (multiple of ten)")
    parser.add_argument("--speed", type=float, default=10.0,
                        help="Simulation seconds per wall-clock second; 0 runs as fast as possible")
    parser.add_argument("--gui", action="store_true", help="Open and start SUMO-GUI")
    parser.add_argument("--bootstrap", default=DEFAULT_BOOTSTRAP)
    parser.add_argument("--topic", default=MEASUREMENTS_TOPIC)
    parser.add_argument("--strategy", choices=("fixed", "adaptive"), default="fixed",
                        help="adaptive applies plans from --decisions-topic; fixed ignores them")
    parser.add_argument("--decisions-topic", default=DECISIONS_TOPIC)
    parser.add_argument("--no-clickhouse-summary", action="store_true",
                        help="Do not load the run summary into ClickHouse traffic.run_summary")
    args = parser.parse_args()
    cm.check_duration(parser, args.duration)
    if args.speed < 0:
        parser.error("--speed must be 0 or positive")

    ensure_topics(args.bootstrap)
    producer = make_producer(args.bootstrap)
    run_id = cm.make_run_id(args.scenario, args.strategy)
    print(f"run_id={run_id}  strateji={args.strategy}  topic={args.topic}  "
          f"hız={args.speed or 'sınırsız'}x", flush=True)
    listener = DecisionListener(args.bootstrap, args.decisions_topic, run_id) \
        if args.strategy == "adaptive" else None
    summary_path = None
    output = cm.ROOT / "data" / "output"
    output.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix="sumo-kafka-", dir=output) as tmp:
            # SUMO-GUI's own delay would slow the run below --speed, so keep it at 0 there.
            log = lambda line: print(line, flush=True)  # noqa: E731
            with cm.simulation(args.scenario, args.duration, args.gui, Path(tmp), gui_delay_ms=0) as (traci, *network):
                tls_ids = sorted({a["tls_id"] for a, _ in network[0].values()})
                controller = PlanController(traci, tls_ids, adaptive=listener is not None, log=log)

                def read_decisions(second):
                    if listener is not None:
                        for decision in listener.poll():
                            controller.submit(decision, second)

                queues = run_metrics.QueueMeter()

                def metered(windows):
                    for second, records in windows:
                        queues.observe(records)
                        yield second, records

                windows = metered(cm.iter_windows(traci, *network, args.duration, run_id, args.scenario,
                                                  strategy=args.strategy, controller=controller))
                sent, elapsed = publish(producer, args.topic, windows, args.speed, log=log,
                                        after_window=read_decisions)
            # The scenario's output-prefix (e.g. "fixed_") is prepended to the tripinfo file name.
            summary = {
                "run_id": run_id, "strategy": args.strategy, "dataset": args.scenario,
                "duration_s": args.duration, "speed": args.speed,
                "plan_changes_applied": [
                    {"second": s, "tls_id": t, "plan_id": p, "decision_step": d}
                    for s, t, p, d in controller.applied],
                "phase_length_checks": controller.phase_checks,
                "trips_by_departure_scenario": run_metrics.trip_metrics(
                    next(Path(tmp).glob("*trips.xml")), args.scenario, args.duration,
                    cm.scenario_labeller(args.scenario), queues.means()),
                "unfinished_at_end": run_metrics.unfinished_vehicles(next(Path(tmp).glob("*stats.xml"), None)),
            }
            summary_path = output / f"{run_id}_summary.json"
            summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    except KeyboardInterrupt:
        print("Durduruldu; gönderilmiş mesajlar Kafka'ya yazılıyor.", flush=True)
        producer.flush()
        raise SystemExit(130)
    finally:
        producer.close()
        if listener is not None:
            listener.close()
    print(f"Bitti: {sent} mesaj {elapsed:.1f} s'de gönderildi (run_id={run_id}).")
    print(f"Özet: {summary_path}")
    if not args.no_clickhouse_summary:
        import compare_runs
        try:
            compare_runs.load_into_clickhouse([summary_path])
            print("Özet ClickHouse traffic.run_summary tablosuna yazıldı (Grafana karşılaştırma tablosu).")
        except Exception as error:  # the run itself succeeded; the summary can be loaded later
            print(f"Uyarı: özet ClickHouse'a yazılamadı ({error}). Sonra: "
                  f"python src/analytics/compare_runs.py --load {summary_path}")


if __name__ == "__main__":
    main()
