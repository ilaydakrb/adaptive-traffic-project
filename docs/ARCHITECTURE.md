# Sistem Mimarisi

    OpenStreetMap → SUMO
                       ↕ TraCI
                Python simülasyon sürücüsü
                       ↕
                 Adaptif karar servisi
                       ↕
    Kafka → Spark Structured Streaming → ClickHouse → Grafana

## Bileşenler
- SUMO yolları, araçları ve sinyalleri simüle eder.
- Python/TraCI simülasyonu adımlatır, ölçümleri okur ve fazları uygular.
- Kafka olayları servisler arasında taşır.
- Spark Structured Streaming olayları işler.
- ClickHouse zaman damgalı ölçümleri saklar.
- Grafana sorguları panolarda gösterir.
- Compose dört veri servisini aynı sürüm ve ayarlarla çalıştırır.

## Asgari ölçüm alanları
timestamp, run_id, scenario, strategy, simulation_step, intersection_id, phase_id, vehicle_count, queue_length, waiting_time ve mean_speed.

Her koşuya run_id, senaryo, strateji ve rastgelelik tohumu atanır. Sabit ve adaptif koşular aynı ağ ve araç talebiyle yürütülür.
