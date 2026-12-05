CREATE DATABASE IF NOT EXISTS traffic;

CREATE TABLE IF NOT EXISTS traffic.measurements
(
    timestamp DateTime64(3, 'UTC'),
    run_id String,
    scenario LowCardinality(String),
    strategy LowCardinality(String),
    simulation_step UInt32,
    intersection_id String,
    phase_id String,
    vehicle_count UInt32,
    queue_length Float64,
    waiting_time Float64,
    mean_speed Float64
)
ENGINE = MergeTree
ORDER BY (scenario, strategy, run_id, timestamp, intersection_id);
