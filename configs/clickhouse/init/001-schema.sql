CREATE DATABASE IF NOT EXISTS traffic;

-- One row per measured incoming lane per 10 s window, as written by
-- src/traffic/collect_measurements.py (JSONEachRow). The first block is the agreed
-- measurement schema; the rest is lane-level detail from the same record.
CREATE TABLE IF NOT EXISTS traffic.measurements
(
    timestamp DateTime64(3, 'UTC'),
    run_id String,
    dataset LowCardinality(String),
    scenario LowCardinality(String),
    strategy LowCardinality(String),
    simulation_step UInt32,
    intersection_id String,
    phase_id String,
    vehicle_count UInt32,
    queue_length Float64,
    waiting_time Nullable(Float64),
    mean_speed Nullable(Float64),

    window_start_s UInt32,
    window_end_s UInt32,
    approach_id LowCardinality(String),
    edge_id String,
    lane_id String,
    passed_vehicle_count UInt32,
    queue_section_lane_ids Array(String),
    queue_section_length_m Nullable(Float64),
    queue_section_path_lengths_m Array(Float64),
    window_halted_vehicle_seconds Float64,
    occupancy_pct Float64,
    stop_count UInt32,
    signal_state String
)
ENGINE = MergeTree
ORDER BY (dataset, strategy, run_id, simulation_step, intersection_id, lane_id);
