"""Run a SUMO scenario under TraCI and publish its 10 s lane measurements to Kafka.

The records are the ones src/traffic/collect_measurements.py writes to JSONL, with one extra
field, produced_at: wall-clock UTC when the record was handed to the Kafka producer, for
end-to-end latency. The Kafka message timestamp carries the same instant, the message key is
intersection_id.

    python src/streaming/kafka_producer.py --duration 600 --speed 20
    python src/streaming/kafka_producer.py --speed 0            # as fast as SUMO runs
    python src/streaming/kafka_producer.py --gui --speed 5      # demo with SUMO-GUI
"""

import argparse
import json
import sys
import tempfile
import time
from datetime import datetime, timezone
from pathlib import Path

from kafka import KafkaProducer

from topics import DEFAULT_BOOTSTRAP, MEASUREMENTS_TOPIC, ensure_topics

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "traffic"))
import collect_measurements as cm  # noqa: E402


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
        key_serializer=lambda key: key.encode("utf-8"),
        value_serializer=lambda value: json.dumps(value, allow_nan=False).encode("utf-8"),
    )


def publish(producer, topic, windows, speed, log=print):
    """Send every window's records; with speed > 0, hold simulation time to speed x wall time."""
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
    args = parser.parse_args()
    cm.check_duration(parser, args.duration)
    if args.speed < 0:
        parser.error("--speed must be 0 or positive")

    ensure_topics(args.bootstrap)
    producer = make_producer(args.bootstrap)
    run_id = cm.make_run_id(args.scenario)
    print(f"run_id={run_id}  topic={args.topic}  hız={args.speed or 'sınırsız'}x", flush=True)
    output = cm.ROOT / "data" / "output"
    output.mkdir(parents=True, exist_ok=True)
    try:
        with tempfile.TemporaryDirectory(prefix="sumo-kafka-", dir=output) as tmp:
            # SUMO-GUI's own delay would slow the run below --speed, so keep it at 0 there.
            with cm.simulation(args.scenario, args.duration, args.gui, Path(tmp), gui_delay_ms=0) as (traci, *network):
                windows = cm.iter_windows(traci, *network, args.duration, run_id, args.scenario)
                sent, elapsed = publish(producer, args.topic, windows, args.speed,
                                        log=lambda line: print(line, flush=True))
    except KeyboardInterrupt:
        print("Durduruldu; gönderilmiş mesajlar Kafka'ya yazılıyor.", flush=True)
        producer.flush()
        raise SystemExit(130)
    finally:
        producer.close()
    print(f"Bitti: {sent} mesaj {elapsed:.1f} s'de gönderildi (run_id={run_id}).")


if __name__ == "__main__":
    main()
