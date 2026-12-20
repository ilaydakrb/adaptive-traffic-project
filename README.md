# Adaptif Trafik Sinyal Kontrol Sistemi

İstanbul Ümraniye'de Baraj Yolu üzerindeki üç bağlı sinyalize kavşak, OpenStreetMap verisinden SUMO'ya aktarılmıştır. Ödevdeki sabit zamanlı program (90 s döngü, eşit yeşil, 6 s sarı) ile kavşaktaki duran araç sayısına göre düşük/orta/yüksek plan seçen eşik tabanlı adaptif kontrol, aynı ağ, talep ve tohumla karşılaştırılır.

- **Final raporu:** [`docs/Final_Proje_Raporu.docx`](docs/Final_Proje_Raporu.docx)
- **Sonuç tablosu:** [`docs/results/karsilastirma.md`](docs/results/karsilastirma.md), şekiller [`docs/results/sekiller/`](docs/results/sekiller/), şekillerin verisi [`docs/results/veri/`](docs/results/veri/)

## Mimari ve veri akışı

![Sistem mimarisi ve veri akışı](docs/results/sekiller/sekil2_mimari.png)

OpenStreetMap → SUMO → Python / TraCI → Kafka `traffic.measurements` → Spark Structured Streaming (eşik kararı) → Kafka `traffic.decisions` → TraCI → SUMO. Ölçümler ve kararlar ClickHouse'ta saklanır, Grafana'da canlı gösterilir.

- **Docker Compose** (tek komut): Kafka, Kafka konularını kuran `topics` servisi, ClickHouse (şema kendiliğinden kurulur), Spark karar işi (kendiliğinden başlar) ve Grafana.
- **Ana makine:** SUMO ve onu süren Python üreticisi (`src/streaming/kafka_producer.py`). SUMO-GUI ve TraCI doğrudan Windows'ta kullanıldığı için bu kısım konteynerde değildir.

## Gereksinimler

| Yazılım | Sürüm | Not |
|---|---|---|
| Docker Desktop (Compose v2) | güncel | Windows'ta WSL 2 ile; en az 4 GB bellek ayrılmalı |
| Eclipse SUMO | 1.28.0 | `SUMO_HOME` ortam değişkeni kurulum klasörünü göstermeli (Windows kurulumu varsayılan `C:\Program Files (x86)\SUMO` ise gerekmez) |
| Python | 3.10 veya üstü | `pip install -r requirements.txt` (kafka-python-ng 2.2.3); TraCI SUMO ile gelir |
| Git | güncel | depoyu indirmek için |

Docker imajları sürümüyle sabitlenmiştir: `apache/kafka:4.4.0`, `apache/spark:4.3.0-python3` (+ Kafka bağlayıcısı, `docker/spark/Dockerfile`), `clickhouse:26.10.11.12-jammy`, `grafana/grafana:12.4.16` (+ `grafana-clickhouse-datasource` 4.26.0). Ayrıntılı Windows kurulumu: [`docs/SETUP_WINDOWS.md`](docs/SETUP_WINDOWS.md).

## Başka bir bilgisayarda ilk kurulum

PowerShell'i açıp şu adımları sırayla çalıştır:

```powershell
git clone https://github.com/ilaydakrb/adaptive-traffic-project.git
```

```powershell
cd adaptive-traffic-project
```

```powershell
pip install -r requirements.txt
```

```powershell
Copy-Item .env.example .env
```

`.env` içindeki iki parolayı değiştir (dosya Git'e girmez). SUMO'nun kurulu olduğunu `sumo --version` ile kontrol et; komut bulunamazsa SUMO'nun `bin` klasörünü PATH'e, kurulum klasörünü `SUMO_HOME` değişkenine ekle.

## Sistemi başlatma (tek komut)

```powershell
docker compose up -d --build --wait
```

Bu komut imajları indirir/derler, Kafka'yı başlatır, `traffic.measurements` ve `traffic.decisions` konularını kurar, ClickHouse tablolarını oluşturur, Spark eşik karar işini başlatır ve Grafana panosunu açar. İlk çalıştırma imaj indirme yüzünden birkaç dakika sürebilir; sonraki açılışlarda `docker compose up -d --wait` yeterlidir. Komut bittiğinde `docker compose ps` çıktısında `topics` servisi `Exited (0)`, diğerleri `healthy`/`running` görünür.

- Pano: http://127.0.0.1:3000 (giriş gerekmez; tam ekran için adrese `?kiosk` ekle).
- Karar işinin hazır olduğunu görmek için: `docker compose logs -f spark` içinde `Karar isi basladi ... N=9, K=9` satırı (yaklaşık 20 s).

## Koşuları çalıştırma

Birleşik veri seti (`birlesik_3600`: 0–20 dk normal, 20–40 dk yoğun, 40–60 dk bozulma) SUMO'da yüklenir, ölçümler Kafka'ya akar. Sabit ve adaptif koşu iki ayrı PowerShell penceresinde aynı anda çalışabilir:

```powershell
python src/streaming/kafka_producer.py --strategy fixed --duration 3600 --speed 5
```

```powershell
python src/streaming/kafka_producer.py --strategy adaptive --duration 3600 --speed 5
```

- `--speed 5` ile bir saatlik simülasyon yaklaşık 12 dakika sürer. Kısa bir prova için `--duration 300 --speed 20`; aracı izlemek için adaptif komuta `--gui` eklenir.
- Adaptif pencerede `plan J2_orta uygulandi` gibi satırlar Spark kararlarının ışığa ulaştığını gösterir.
- Koşu bitince özet `data/output/<run_id>_summary.json` dosyasına ve ClickHouse `traffic.run_summary` tablosuna yazılır; panodaki "Yolculuk ölçüleri" tablosu dolar.

## Sonuçları ve rapor şekillerini üretme

```powershell
python src/analytics/compare_runs.py --markdown docs/results/karsilastirma.md
```

Rapor şekilleri gerçek koşu verisinden çizilir. `--export` ClickHouse'tan CSV alır (servisler açık olmalı), argümansız çalıştırma depodaki CSV'lerden çizer; yani şekiller simülasyon yeniden çalıştırılmadan da üretilebilir:

```powershell
pip install -r requirements-report.txt
```

```powershell
python scripts/make_report_figures.py --export
```

Birim testleri: `python -m unittest discover -s tests/unit`. Kafka ve Spark olmadan karar mantığını hızlıca denemek için: `python src/control/simulate_closed_loop.py` (yaklaşık 1 dakika).

## Sonuçlar

Aynı veri seti, ağ ve tohumla (42) gerçek akışta (Kafka + Spark) yapılan koşular, 19 Aralık 2026. Değerler "sabit → adaptif (değişim)" biçimindedir; bekleme, kuyruk, süre, durma ve CO₂ için negatif değişim iyileşmedir.

| Ölçü | Normal | Yoğun | Bozulma |
|---|---:|---:|---:|
| Bekleme (s/araç) | 20,2 → 16,2 (**−19,5 %**) | 32,2 → 21,3 (**−33,8 %**) | 33,1 → 20,8 (**−37,2 %**) |
| Kuyruk (duran araç, 3 kavşak) | 3,44 → 2,56 (−25,6 %) | 8,84 → 5,46 (−38,2 %) | 10,29 → 5,59 (−45,7 %) |
| Seyahat süresi (s/araç) | 96,9 → 93,8 (−3,3 %) | 101,8 → 92,8 (−8,8 %) | 103,3 → 91,4 (−11,5 %) |
| Throughput (araç/saat) | 552 → 555 (+0,5 %) | 969 → 963 (−0,6 %) | 981 → 1002 (+2,1 %) |
| Ortalama hız (m/s) | 12,24 → 12,29 (+0,4 %) | 12,30 → 12,63 (+2,7 %) | 12,22 → 13,08 (+7,0 %) |
| Durma (kez/araç) | 0,88 → 1,05 (+19,3 %) | 1,33 → 1,41 (+6,0 %) | 1,27 → 1,29 (+1,6 %) |
| CO₂ (g/araç) | 301,8 → 300,4 (−0,5 %) | 342,4 → 334,9 (−2,2 %) | 348,5 → 334,1 (−4,1 %) |

Koşular: sabit `birlesik_fixed_20261219T102014Z_54b21172`, adaptif `birlesik_adaptive_20261219T102014Z_7b4fe66f`.

![Senaryo bazında sabit ve adaptif karşılaştırma](docs/results/sekiller/sekil3_olculer.png)

- Adaptif kontrol üç senaryoda da bekleme, kuyruk, seyahat süresi ve CO₂'yi azaltıyor; kazanç trafik arttıkça büyüyor.
- Throughput neredeyse aynı: ağ doygun değil, geçen araç sayısını talep belirliyor.
- Durma sayısı arttı: adaptif planların döngüsü daha kısa (44–80 s, sabitte 90 s), araçlar daha sık ama daha kısa duruyor.
- Başlangıç planlarından sonra 7 plan değişikliği oldu (J1 3, J2 3, J3 1); 971 fazın hepsi planın verdiği sürede çalıştı.
- Sınırlar: tek tohum (42) ve sentetik talep; kazancın önemli bölümü kısa döngü ve talebe göre yeşil dağılımından geliyor (rapor bölüm 8, `src/decision/README.md`).

## Kapatma

```powershell
docker compose down
```

Veriler Docker birimlerinde kalır. `docker compose down -v` ClickHouse ve Grafana verilerini de siler.

## Sorun giderme

- **Pano boş:** Spark karar işi çalışıyor mu? `docker compose logs spark`. Ölçümleri ClickHouse'a Spark yazar.
- **Tarayıcı giriş sayfasına gidiyor veya pano yok:** `compose.yaml` değiştiyse servisleri `docker compose restart` ile değil `docker compose up -d --wait` ile yeniden oluştur. Pano JSON'u değişince `docker compose restart grafana` yeterli.
- **Daha önce oluşturulmuş ClickHouse verisi:** şema yeni bir birimde kendiliğinden kurulur. Eski bir birim kullanılıyorsa şemayı bir kez güncelle (tekrar çalıştırılabilir; "ClickHouse şeması güncel" yazar). `cmd /c` gerekir, çünkü PowerShell'in `|` aktarımı satır sonlarını bozar:

```powershell
cmd /c "docker compose exec -T clickhouse sh < configs\clickhouse\migrations\002-produced-at-and-decisions.sh"
```

```powershell
cmd /c "docker compose exec -T clickhouse sh < configs\clickhouse\migrations\003-run-summary.sh"
```

- **"Yolculuk ölçüleri" tablosu boş:** tablo koşu bitince dolar. Üretici ClickHouse'a yazamadıysa uyarıda verilen `compare_runs.py --load ...` komutunu çalıştır.
- **Kafka bağlantı hatası:** `docker compose ps` ile servislerin `healthy` olduğunu kontrol et; koşu sırasında servisleri yeniden başlatma. Bağlantı adresi `127.0.0.1:9092`'dir (`localhost` Windows'ta `::1`'e çözülebilir).
- **`TraCI bulunamadı`:** `SUMO_HOME` değişkenini SUMO kurulum klasörüne ayarla ve yeni bir PowerShell penceresi aç.

## Klasörler

- `configs/`: SUMO ağı ve senaryoları, karar eşikleri ve planları, ClickHouse ve Grafana yapılandırmaları
- `docs/`: final raporu, mimari, deney protokolü, kurulum ve sonuçlar (`results/`)
- `scripts/`: birleşik veri setini (`build_combined_scenario.py`) ve rapor şekillerini (`make_report_figures.py`) üreten betikler
- `src/`: ölçüm (`traffic`), Kafka üreticisi (`streaming`), Spark karar işi (`decision`), TraCI plan kontrolcüsü (`control`), karşılaştırma (`analytics`)
- `tests/`: birim testleri
- `dashboards/`: Grafana panosu

## Harita, veri ve üçüncü taraf yazılımlar

- Harita verisi © OpenStreetMap katkıcıları, [ODbL](https://www.openstreetmap.org/copyright). SUMO ağı OSM Web Wizard ve `netconvert` (SUMO 1.28.0) ile üretildi. Trafik talebi sentetiktir, gerçek sayım değildir.
- Eclipse SUMO (EPL-2.0), Apache Kafka, Apache Spark, ClickHouse ve grafana-clickhouse-datasource (Apache-2.0), Grafana (AGPL-3.0), kafka-python-ng (Apache-2.0), matplotlib (yalnız rapor şekilleri). Sürümler ve görevleri: raporun "Kaynaklar" bölümü.
