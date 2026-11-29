# Adaptif Trafik Sinyal Kontrol Sistemi

En az üç bağlantılı sinyalize kavşak içeren bir SUMO yol ağı üzerinde trafik ölçümlerini izleyen ve sinyal sürelerini trafik yoğunluğuna göre uyarlayan bir simülasyon projesi.

## Planlanan veri akışı

OpenStreetMap → SUMO → Python / TraCI → Kafka → Spark Structured Streaming → Karar Servisi → TraCI → SUMO

Trafik ve performans verileri ClickHouse'ta saklanacak, Grafana panolarında gösterilecektir. Servisler Docker Compose ile yönetilecektir.

## Kontrol yöntemleri

- Sabit zamanlı sinyal kontrolü
- Eşik tabanlı adaptif sinyal kontrolü

## Senaryolar

- Normal trafik
- Yüksek yoğunluk
- Trafik bozulması (ör. şerit kapanması)

## Geliştirme durumu

Docker/WSL, Kafka, Spark, ClickHouse, Grafana ve SUMO/Python/TraCI için temel uyumluluk denemeleri tamamlandı. Gerçek yol ağı ve proje uygulama dosyaları henüz oluşturulmadı.
