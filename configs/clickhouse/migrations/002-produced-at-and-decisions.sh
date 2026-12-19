#!/usr/bin/env sh
# For a ClickHouse volume created before 001-schema.sql had produced_at, signal_plan, ingested_at and the decision tables:
# init scripts run only on an empty volume, so apply the additions by hand.
#   docker compose exec -T clickhouse sh < configs/clickhouse/migrations/002-produced-at-and-decisions.sh
set -e
clickhouse-client --password "$CLICKHOUSE_PASSWORD" --query \
  "ALTER TABLE traffic.measurements ADD COLUMN IF NOT EXISTS produced_at Nullable(DateTime64(3, 'UTC'))"
clickhouse-client --password "$CLICKHOUSE_PASSWORD" --query \
  "ALTER TABLE traffic.measurements ADD COLUMN IF NOT EXISTS signal_plan LowCardinality(String) DEFAULT 'fixed'"
clickhouse-client --password "$CLICKHOUSE_PASSWORD" --query \
  "ALTER TABLE traffic.measurements ADD COLUMN IF NOT EXISTS ingested_at DateTime64(3, 'UTC') DEFAULT now64(3)"
# CREATE TABLE IF NOT EXISTS statements of 001 are safe to run again.
clickhouse-client --password "$CLICKHOUSE_PASSWORD" --multiquery < /docker-entrypoint-initdb.d/001-schema.sql
echo "ClickHouse şeması güncel."
