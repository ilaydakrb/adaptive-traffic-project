#!/usr/bin/env sh
# Adds traffic.run_summary (fixed/adaptive comparison per scenario) to a ClickHouse volume
# created before it was in 001-schema.sql. CREATE TABLE IF NOT EXISTS is safe to run again.
#   docker compose exec -T clickhouse sh < configs/clickhouse/migrations/003-run-summary.sh
set -e
clickhouse-client --password "$CLICKHOUSE_PASSWORD" --multiquery < /docker-entrypoint-initdb.d/001-schema.sql
echo "ClickHouse şeması güncel (traffic.run_summary dahil)."
