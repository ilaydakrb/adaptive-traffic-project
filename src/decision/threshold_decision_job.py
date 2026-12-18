"""Spark Structured Streaming job: traffic.measurements -> threshold decisions.

Runs inside the compose `spark` service (image docker/spark/Dockerfile, which adds the Kafka
connector):

    docker compose exec spark spark-submit /opt/project/src/decision/threshold_decision_job.py

Every micro-batch (foreachBatch):
  1. writes the raw measurement records to ClickHouse traffic.measurements (with produced_at),
  2. groups lane records into complete intersection windows and runs threshold_logic,
  3. writes one state row per intersection window to traffic.decision_state,
  4. writes plan changes to ClickHouse traffic.decisions and to the Kafka topic traffic.decisions.

The per-intersection decision state (moving average, level, streak) lives in the driver. A
batch is at most a few hundred small records, so collecting it to the driver is cheap and keeps
the logic in one plain Python module that the tests and the offline replay share. Kafka offsets
are checkpointed; the decision state is not, so a restarted job starts every run that is still
streaming again from the initial level.
"""

import argparse
import base64
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path

from pyspark.sql import SparkSession

sys.path.insert(0, str(Path(__file__).resolve().parent))
from threshold_logic import DEFAULT_CONFIG, DecisionEngine, load_config  # noqa: E402


class ClickHouse:
    def __init__(self, url, user, password):
        self.url = url.rstrip("/")
        token = base64.b64encode(f"{user}:{password}".encode()).decode()
        self.headers = {"Authorization": f"Basic {token}"}

    def insert(self, table, rows):
        if not rows:
            return
        body = "\n".join(row if isinstance(row, str) else json.dumps(row) for row in rows)
        query = urllib.parse.urlencode({
            "query": f"INSERT INTO {table} FORMAT JSONEachRow",
            "date_time_input_format": "best_effort",
        })
        request = urllib.request.Request(f"{self.url}/?{query}", data=body.encode("utf-8"),
                                         headers=self.headers, method="POST")
        with urllib.request.urlopen(request, timeout=30) as response:
            response.read()


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--bootstrap", default=os.environ.get("KAFKA_BOOTSTRAP", "broker:19092"))
    parser.add_argument("--input-topic", default="traffic.measurements")
    parser.add_argument("--output-topic", default="traffic.decisions")
    parser.add_argument("--config", default=str(DEFAULT_CONFIG))
    parser.add_argument("--clickhouse-url", default=os.environ.get("CLICKHOUSE_URL", "http://clickhouse:8123"))
    parser.add_argument("--clickhouse-user", default=os.environ.get("CLICKHOUSE_USER", "default"))
    parser.add_argument("--checkpoint", default="/opt/spark-work/checkpoints/threshold_decision")
    parser.add_argument("--starting-offsets", default="latest", choices=("latest", "earliest"),
                        help="Where to start when the checkpoint is empty")
    parser.add_argument("--trigger-seconds", type=float, default=2.0)
    parser.add_argument("--no-clickhouse", action="store_true", help="Only write decisions to Kafka")
    args = parser.parse_args()

    config = load_config(args.config)
    engine = DecisionEngine(config)
    clickhouse = None if args.no_clickhouse else ClickHouse(
        args.clickhouse_url, args.clickhouse_user, os.environ.get("CLICKHOUSE_PASSWORD", ""))

    spark = SparkSession.builder.appName("traffic-threshold-decisions").getOrCreate()
    spark.sparkContext.setLogLevel("WARN")

    measurements = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", args.bootstrap)
        .option("subscribe", args.input_topic)
        .option("startingOffsets", args.starting_offsets)
        .option("failOnDataLoss", "false")
        .load()
        .selectExpr("CAST(value AS STRING) AS value")
    )

    def handle_batch(batch, batch_id):
        raw = [row.value for row in batch.collect()]
        if not raw:
            return
        records = [json.loads(value) for value in raw]
        states, decisions = engine.process(records)
        if clickhouse:
            clickhouse.insert("traffic.measurements", raw)
            clickhouse.insert("traffic.decision_state", states)
            clickhouse.insert("traffic.decisions", decisions)
        if decisions:
            rows = [(d["intersection_id"], json.dumps(d)) for d in decisions]
            (spark.createDataFrame(rows, "key STRING, value STRING")
             .write.format("kafka")
             .option("kafka.bootstrap.servers", args.bootstrap)
             .option("topic", args.output_topic)
             .save())
        for d in decisions:
            change = f"{d['previous_level'] or '-'} -> {d['level']}"
            print(f"[batch {batch_id}] {d['run_id']} t={d['simulation_step']}s {d['scenario']:<8} "
                  f"{d['intersection_label']}: {change:<16} plan {d['plan_id']} "
                  f"yesil {d['green_s']} gosterge {d['indicator']} gecikme {d['latency_ms']} ms",
                  flush=True)

    query = (
        measurements.writeStream
        .foreachBatch(handle_batch)
        .option("checkpointLocation", args.checkpoint)
        .trigger(processingTime=f"{args.trigger_seconds} seconds")
        .start()
    )
    print(f"Karar isi basladi: {args.input_topic} -> {args.output_topic}, "
          f"N={config['consecutive_windows']}, K={config['smoothing_windows']}", flush=True)
    query.awaitTermination()


if __name__ == "__main__":
    main()
