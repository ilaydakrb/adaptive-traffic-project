# Deney Protokolü

| Kod | Senaryo | Tanım |
|---|---|---|
| normal | Normal trafik | Kavşak kapasitesinin altında, dengeli akış |
| high | Yüksek yoğunluk | Kapasiteye yaklaşan araç akışı |
| disruption | Trafik bozulması | Örneğin şerit kapanması veya akışın engellenmesi |

Araç sayıları ve giriş dağılımları SUMO yapılandırmalarında tutulur; stratejiler arasında değiştirilmez.

## Tek veri seti (birlesik_3600)
Üç senaryo tek bir 3600 saniyelik koşuda art arda uygulanır: 0–1200 s `normal`, 1200–2400 s `yogun`, 2400–3600 s `bozulma` (yoğun talep ve `1037344617#2` kenarında iki şerit kapalı). Ayrıntılar `configs/sumo/README.md` ve `configs/sumo/birlesik_3600.json` içindedir.

Her ölçüm kaydı `dataset = birlesik_3600` ve penceresinin başladığı zamana göre `scenario` etiketini taşır. Böylece bir koşu tek JSONL dosyası ve ClickHouse'ta tek `run_id` olur; senaryo geçişleri aynı zaman ekseninde görülür. Sabit ve adaptif stratejiler aynı birleşik ağ, talep ve tohumla ayrı ayrı koşulur.

Sabit koşu:

    python scripts/build_combined_scenario.py
    python src/traffic/collect_measurements.py --scenario birlesik_3600

Ayrı senaryo dosyaları (`normal_600`, `yogun_1000`, `bozulma_1000`) birleşik setin kaynak senaryoları ve doğrulama koşuları olarak korunur.

## Stratejiler
- fixed: SUMO'da tanımlı sabit faz süreleri.
- adaptive: TraCI ölçümlerine göre yeşil süreyi eşiklerle ayarlar; minimum/azami süreler ve sarı/all-red geçişleri korunur.

## Karşılaştırma
Her senaryo-strateji koşusunda aynı ağ, talep, simülasyon süresi ve rastgelelik tohumu kullanılır. Her koşu benzersiz run_id alır. Ortalama bekleme, kuyruk uzunluğu ve seyahat süresi raporlanır; tekrar sayısı ve süre belirtilir.

| Senaryo | Strateji | Tekrar | Ortalama bekleme (s) | Ortalama kuyruk | Ortalama seyahat (s) |
|---|---|---:|---:|---:|---:|
