# Adaptif Trafik Sinyal Kontrol Sistemi

SUMO üzerinde en az üç bağlantılı sinyalize kavşakla simülasyon yapılır. Sabit zamanlı kontrol ile trafik yoğunluğuna göre çalışan adaptif kontrol aynı trafik senaryolarında karşılaştırılır.

## Veri akışı
OpenStreetMap → SUMO → Python / TraCI → Kafka → Spark Structured Streaming → karar servisi → TraCI → SUMO

Ölçümler ClickHouse'ta saklanır ve Grafana'da gösterilir. Kafka, Spark, ClickHouse ve Grafana Docker Compose ile çalışır.

## Senaryolar
- Normal trafik
- Yüksek yoğunluk
- Trafik bozulması (ör. şerit kapanması)

## Kontrol yöntemleri
- Sabit zamanlı sinyal kontrolü
- Eşik tabanlı adaptif sinyal kontrolü

## Başlangıç
1. İlk kurulumda .env.example dosyasını .env adıyla kopyala ve yerel parolaları değiştir.
2. Proje kökünde PowerShell aç.
3. docker compose config ile ayarları kontrol et.
4. docker compose up -d ile servisleri başlat; docker compose ps ile durumlarına bak.
5. Grafana: http://localhost:3000

Servisleri kapatmak için docker compose down kullan. Bu komut verileri tutar; docker compose down -v kalıcı servis verilerini de siler.

## Klasörler
- configs/: SUMO, ClickHouse ve Grafana yapılandırmaları
- docs/: plan, mimari, deney, kurulum ve teslim belgeleri
- scripts/: yardımcı betikler
- src/: simülasyon, kontrol, akış, karar ve analiz kodu
- tests/: birim, entegrasyon ve uçtan uca kontroller
- dashboards/: Grafana pano dışa aktarımları

Uyumluluk denemeleri tamamlandı; gerçek ağ, kontrol algoritmaları ve proje uygulaması geliştirme aşamasındadır.
