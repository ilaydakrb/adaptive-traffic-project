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
- fixed: SUMO'daki sabit program (`fixed_tls.add.xml`): 90 s döngü, eşit yeşil, 6 s sarı. Karşılaştırmanın tabanı budur.
- adaptive: Spark eşik kararıyla kavşak başına düşük/orta/yüksek planı seçer, TraCI planı döngü başında uygular; faz sırası ve sarılar korunur, yeşil 10–60 s (`src/decision`, `src/control`).

## Karşılaştırma
Sabit ve adaptif koşu aynı birleşik veri seti, ağ, talep, süre (3600 s) ve tohumla (42), gerçek akışta (Kafka + Spark, `--speed 5`) çalıştırılır; her koşu benzersiz `run_id` alır. Koşu sonunda üretici senaryo başına özetini `data/output/<run_id>_summary.json` dosyasına ve ClickHouse `traffic.run_summary` tablosuna yazar (`src/analytics/run_metrics.py`):

| Ölçü | Tanım |
|---|---|
| Bekleme, seyahat süresi, zaman kaybı, durma, hız | SUMO tripinfo; araçlar kalkış zamanının senaryosuna göre gruplanır |
| CO₂ | SUMO emisyon cihazı (her araçta, varsayılan HBEFA binek sınıfı), araç başına g ve senaryo toplamı kg |
| Throughput | Senaryo süresinde hedefine varan araç, araç/saat |
| Kuyruk | 10 s pencerelerde üç kavşağın ölçülen şeritlerinde duran araç toplamının ortalaması |

Tablo: `python src/analytics/compare_runs.py --markdown docs/results/karsilastirma.md`. Tekrar sayısı: her strateji 1 koşu (tohum 42); SUMO aynı tohumla aynı sonucu verir, bu yüzden tekrar değil farklı tohum gerekir (sınır olarak raporlandı).

Sonuç (19 Aralık 2026):

| Ölçü | Normal | Yoğun | Bozulma |
|---|---:|---:|---:|
| Bekleme (s/araç) | 20,2 → 16,2 (**−19,5 %**) | 32,2 → 21,3 (**−33,8 %**) | 33,1 → 20,8 (**−37,2 %**) |
| Kuyruk (duran araç, 3 kavşak) | 3,44 → 2,56 (−25,6 %) | 8,84 → 5,46 (−38,2 %) | 10,29 → 5,59 (−45,7 %) |
| Seyahat süresi (s/araç) | 96,9 → 93,8 (−3,3 %) | 101,8 → 92,8 (−8,8 %) | 103,3 → 91,4 (−11,5 %) |
| Throughput (araç/saat) | 552 → 555 (+0,5 %) | 969 → 963 (−0,6 %) | 981 → 1002 (+2,1 %) |
| Ortalama hız (m/s) | 12,24 → 12,29 (+0,4 %) | 12,30 → 12,63 (+2,7 %) | 12,22 → 13,08 (+7,0 %) |
| Durma (kez/araç) | 0,88 → 1,05 (+19,3 %) | 1,33 → 1,41 (+6,0 %) | 1,27 → 1,29 (+1,6 %) |
| CO₂ (g/araç) | 301,8 → 300,4 (−0,5 %) | 342,4 → 334,9 (−2,2 %) | 348,5 → 334,1 (−4,1 %) |

Yorum ve sınırlar: `docs/REPORT_OUTLINE.md` bölüm 9.
