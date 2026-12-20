# Grafana panoları

`trafik-demo.json`: demoda gösterilen pano ("Adaptif trafik ışığı: demo"). Grafana açılırken bu klasördeki her JSON'u otomatik yükler (`configs/grafana/provisioning/dashboards/traffic.yaml`), veri kaynağı da `configs/grafana/provisioning/datasources/clickhouse.yaml` ile tanımlıdır. Elle içe aktarma gerekmez.

## Açmak

```powershell
docker compose up -d --wait
```

Tarayıcıda http://127.0.0.1:3000 adresi doğrudan panoyu açar. Giriş yapmadan salt okunur görüntülenir; düzenlemek için sağ üstten `.env` içindeki Grafana kullanıcısıyla giriş yap. Tam ekran için adresin sonuna `?kiosk` ekle.

Pano verisini ClickHouse'tan okur; veri, koşular sırasında Spark karar işi tarafından yazılır (`src/control/README.md`, "Çalıştırma"). Önce karar işini, sonra iki koşuyu başlat:

```powershell
python src/streaming/kafka_producer.py --strategy fixed    --duration 3600 --speed 5
python src/streaming/kafka_producer.py --strategy adaptive --duration 3600 --speed 5
```

İki koşu aynı anda da çalışabilir; her biri `--speed 5` ile yaklaşık 12 dakika sürer.

## Panoda ne var

Üstteki iki seçim kutusu karşılaştırılacak sabit ve adaptif koşuyu seçer (varsayılan: her birinin en yenisi). Yatay eksen simülasyon zamanıdır: 00:20, simülasyonun 20. dakikası demek (0-20 dk normal, 20-40 dk yoğun, 40-60 dk bozulma). Pano 5 saniyede bir yenilenir; adaptif koşu sürerken canlı dolar.

| Bölüm | İçerik |
|---|---|
| Üst satır | Aktif senaryo, simülasyon zamanı, her kavşağın şu an çalışan planı (`signal_plan`), kayıt/sn (son 10 s), uçtan uca gecikme ve karar gecikmesi (medyan, p95) |
| Senaryo ve seçili planlar | Adaptif koşuda senaryo bandı ve J1/J2/J3'ün zaman içindeki planları (yeşil düşük, sarı orta, kırmızı yüksek, gri sabit) |
| Kuyruk ve bekleme | Solda sabit program (90 s, eşit yeşil), sağda adaptif kontrol; kavşak başına kuyruk (duran araç) ve araç başına bekleme, 1 dakikalık ortalamalar |
| Karşılaştırma | İki koşunun toplam kuyruğu üst üste ve senaryo bazında ortalamalar tablosu (negatif değişim = adaptif daha iyi) |
| Yolculuk ölçüleri | Koşular bitince dolar: senaryo başına bekleme, kuyruk, seyahat süresi, zaman kaybı, throughput, hız, durma ve CO₂; sabit, adaptif, değişim % ve sonuç (yeşil: adaptif daha iyi). Kaynak `traffic.run_summary` (`src/analytics/run_metrics.py`) |
| Kararlar | Spark'ın karar göstergesi ve plan değişikliklerinin listesi (zaman, kavşak, eski → yeni seviye, yeşil süreler, gerekçe, gecikme) |
| Akış performansı | Uçtan uca gecikme ve kayıt/sn, simülasyon zamanına göre |

## Ölçüler

- **Kuyruk**: pencere sonunda kavşağın giriş şeritlerinde duran araç sayısı (`queue_length`).
- **Bekleme**: araç başına duran saniye, `Σ window_halted_vehicle_seconds / Σ vehicle_count`.
- **Duran araç**: 10 s boyunca ortalama duran araç, `Σ window_halted_vehicle_seconds / 10`; Spark'ın karar göstergesinin yumuşatılmamış hali.
- **Uçtan uca gecikme**: `ingested_at - produced_at`; kaydın SUMO tarafında Kafka'ya verildiği an ile ClickHouse'a yazıldığı an arası (Kafka → Spark → ClickHouse). `ingested_at` sütununu ClickHouse kendisi doldurur.
- **Karar gecikmesi**: `traffic.decisions.latency_ms`; son ölçümün üreticiden çıkışı ile kararın verilmesi arası.

Var olan bir ClickHouse biriminde `ingested_at` sütunu veya `traffic.run_summary` tablosu yoksa ana README'deki "Kurulum" bölümünün 4. adımındaki iki güncelleme komutunu çalıştır.

## Panoyu değiştirmek

Giriş yapıp Grafana'da düzenleyebilirsin, ama kalıcı olması için "Save dashboard" yerine "Export → Export as JSON" ile JSON'u alıp bu dosyanın üzerine yaz. Windows'ta Grafana dosya değişikliğini kendiliğinden görmüyor; dosyayı değiştirdikten sonra `docker compose restart grafana` çalıştır. Koşu sürerken Docker servislerini yeniden başlatma: Grafana açılırken eklenti kurduğu için sanal makine birkaç saniye yavaşlıyor ve Kafka bağlantıyı kesebiliyor.
