"""Read measurement messages from Kafka and summarize them, to check the producer.

    python src/streaming/check_consumer.py                      # whole topic
    python src/streaming/check_consumer.py --run-id <run_id>    # one producer run

It stops after --idle seconds without a new message. Latency is the time between a record's
produced_at and its arrival here, so it covers Kafka plus this consumer.
"""

import argparse
import json
import statistics
import time
from collections import Counter
from datetime import datetime, timezone

from kafka import KafkaConsumer

from topics import DEFAULT_BOOTSTRAP, MEASUREMENTS_TOPIC

REQUIRED = ("timestamp", "run_id", "dataset", "scenario", "strategy", "simulation_step",
            "intersection_id", "phase_id", "vehicle_count", "queue_length", "waiting_time",
            "mean_speed", "lane_id", "produced_at", "signal_plan")


def epoch_ms(clickhouse_time):
    moment = datetime.strptime(clickhouse_time, "%Y-%m-%d %H:%M:%S.%f").replace(tzinfo=timezone.utc)
    return moment.timestamp() * 1000


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--bootstrap", default=DEFAULT_BOOTSTRAP)
    parser.add_argument("--topic", default=MEASUREMENTS_TOPIC)
    parser.add_argument("--run-id", help="Count only this run's messages")
    parser.add_argument("--idle", type=float, default=10, help="Stop after this many quiet seconds")
    args = parser.parse_args()

    consumer = KafkaConsumer(
        args.topic, bootstrap_servers=args.bootstrap, auto_offset_reset="earliest",
        enable_auto_commit=False, group_id=None, consumer_timeout_ms=int(args.idle * 1000),
        value_deserializer=lambda raw: json.loads(raw),
    )
    total = 0
    scenarios = Counter()
    partitions = Counter()
    steps = []
    latencies = []
    missing = Counter()
    try:
        for message in consumer:
            arrived = time.time() * 1000
            record = message.value
            if args.run_id and record.get("run_id") != args.run_id:
                continue
            total += 1
            scenarios[record.get("scenario")] += 1
            partitions[message.partition] += 1
            steps.append(record.get("simulation_step"))
            missing.update(field for field in REQUIRED if field not in record)
            if message.key.decode() != record.get("intersection_id"):
                missing["key=intersection_id"] += 1
            if "produced_at" in record:
                latencies.append(arrived - epoch_ms(record["produced_at"]))
    finally:
        consumer.close()

    print(f"{total} mesaj okundu ({args.topic}{', run_id=' + args.run_id if args.run_id else ''})")
    if not total:
        return
    print("Senaryolar:", dict(scenarios))
    print("Bölümler:", dict(sorted(partitions.items())))
    print(f"simulation_step: {min(steps)}–{max(steps)}")
    print("Eksik alanlar:", dict(missing) or "yok")
    if latencies:
        ordered = sorted(latencies)
        p95 = ordered[min(len(ordered) - 1, int(0.95 * len(ordered)))]
        print(f"Gecikme (produced_at → consumer, ms): medyan {statistics.median(ordered):.0f}, "
              f"p95 {p95:.0f}, en çok {ordered[-1]:.0f}")


if __name__ == "__main__":
    main()
