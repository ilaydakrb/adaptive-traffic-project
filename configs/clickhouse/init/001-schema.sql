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
    signal_state String,
    -- UTC wall clock when the Kafka producer sent the record (src/streaming/kafka_producer.py);
    -- empty for records loaded from JSONL. Used for end-to-end latency.
    produced_at Nullable(DateTime64(3, 'UTC')),
    -- Signal plan the light ran at window end: 'fixed' or a decision plan_id (src/control).
    signal_plan LowCardinality(String) DEFAULT 'fixed',
    -- UTC wall clock when the row reached ClickHouse (filled by the server). With produced_at it
    -- gives the end-to-end latency producer -> Kafka -> Spark -> ClickHouse (Grafana).
    ingested_at DateTime64(3, 'UTC') DEFAULT now64(3)
)
ENGINE = MergeTree
ORDER BY (dataset, strategy, run_id, simulation_step, intersection_id, lane_id);

-- Plan changes of the threshold decision job (src/decision/threshold_decision_job.py), the
-- same JSON it writes to the Kafka topic traffic.decisions. One row per change, plus the
-- initial plan of each intersection in each run (reason 'baslangic...', previous_level '').
CREATE TABLE IF NOT EXISTS traffic.decisions
(
    decided_at DateTime64(3, 'UTC'),
    controller LowCardinality(String),
    run_id String,
    dataset LowCardinality(String),
    scenario LowCardinality(String),
    source_strategy LowCardinality(String),
    simulation_step UInt32,
    window_start_s UInt32,
    window_end_s UInt32,
    intersection_id String,
    intersection_label LowCardinality(String),
    tls_id String,
    previous_level LowCardinality(String),
    level LowCardinality(String),
    plan_id LowCardinality(String),
    green_phase_indices Array(UInt8),
    green_s Array(UInt16),
    phase_durations_s Array(UInt16),
    cycle_s UInt16,
    reason String,
    indicator Float64,
    indicator_raw Float64,
    threshold Nullable(Float64),
    consecutive_windows UInt16,
    required_windows UInt16,
    smoothing_windows UInt16,
    phase_halted Map(String, Float64),
    queue_length_sum Float64,
    vehicle_count_sum UInt32,
    measurement_produced_at Nullable(DateTime64(3, 'UTC')),
    latency_ms Nullable(Float64)
)
ENGINE = MergeTree
ORDER BY (run_id, intersection_label, simulation_step);

-- One row per intersection and 10 s window: indicator, current level and pending change.
CREATE TABLE IF NOT EXISTS traffic.decision_state
(
    evaluated_at DateTime64(3, 'UTC'),
    run_id String,
    scenario LowCardinality(String),
    simulation_step UInt32,
    intersection_id String,
    intersection_label LowCardinality(String),
    indicator_raw Float64,
    indicator Float64,
    level LowCardinality(String),
    candidate_level LowCardinality(String),
    consecutive_windows UInt16,
    plan_id LowCardinality(String)
)
ENGINE = MergeTree
ORDER BY (run_id, intersection_label, simulation_step);

-- Comparison figures of one run per scenario (src/analytics/run_metrics.py), loaded when a
-- kafka_producer.py run ends or by src/analytics/compare_runs.py --load. Trip figures come from
-- SUMO's tripinfo output (vehicles grouped by departure scenario); throughput counts arrivals in
-- the scenario's time span; mean_queue_veh is the mean of Σ queue_length per 10 s window.
-- Loading a run again replaces its rows (ReplacingMergeTree; query with FINAL).
CREATE TABLE IF NOT EXISTS traffic.run_summary
(
    run_id String,
    strategy LowCardinality(String),
    dataset LowCardinality(String),
    scenario LowCardinality(String),
    begin_s UInt32,
    end_s UInt32,
    finished_trips UInt32,
    arrived_vehicles UInt32,
    throughput_veh_h Float64,
    mean_travel_time_s Float64,
    mean_waiting_time_s Float64,
    mean_time_loss_s Float64,
    mean_stops Float64,
    mean_speed_m_s Float64,
    mean_queue_veh Nullable(Float64),
    mean_co2_g Nullable(Float64),
    total_co2_kg Nullable(Float64),
    plan_changes UInt32,
    loaded_at DateTime64(3, 'UTC') DEFAULT now64(3)
)
ENGINE = ReplacingMergeTree(loaded_at)
ORDER BY (run_id, scenario);
