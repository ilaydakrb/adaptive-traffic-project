# Adaptif Trafik Sinyal Kontrol Sistemi

İstanbul Ümraniye'de Baraj Yolu üzerindeki üç bağlı sinyalize kavşak, OpenStreetMap verisinden SUMO'ya aktarılmıştır. Ödevdeki sabit zamanlı program (90 s döngü, eşit yeşil, 6 s sarı) ile kavşaktaki duran araç sayısına göre düşük/orta/yüksek plan seçen eşik tabanlı adaptif kontrol, aynı ağ, talep ve tohumla karşılaştırılır. Sonuç şekilleri [`docs/results/sekiller/`](docs/results/sekiller/), şekillerin verisi [`docs/results/veri/`](docs/results/veri/) içindedir.

## İçindekiler

1. [Problem Tanımı](#1-problem-tanımı)
2. [Seçilen Gerçek Konum](#2-seçilen-gerçek-konum)
3. [Veri ve Senaryo Hazırlama](#3-veri-ve-senaryo-hazırlama)
4. [Yazılım Mimarisi ve Veri Akışı](#4-yazılım-mimarisi-ve-veri-akışı)
5. [Threshold (Eşik) Mantığı](#5-threshold-eşik-mantığı)
6. [Deneysel Tasarım](#6-deneysel-tasarım)
7. [Sonuçlar](#7-sonuçlar)
8. [Tartışma](#8-tartışma)
9. [Gereksinimler](#9-gereksinimler)
10. [Başka Bir Bilgisayarda Kurulum](#10-başka-bir-bilgisayarda-kurulum)
11. [Sistemi Başlatma (Tek Komut)](#11-sistemi-başlatma-tek-komut)
12. [Koşuları Çalıştırma](#12-koşuları-çalıştırma)
13. [Sonuçları ve Şekilleri Üretme](#13-sonuçları-ve-şekilleri-üretme)
14. [Kapatma](#14-kapatma)
15. [Sorun Giderme](#15-sorun-giderme)
16. [Klasörler](#16-klasörler)
17. [Harita, Veri ve Üçüncü Taraf Yazılımlar](#17-harita-veri-ve-üçüncü-taraf-yazılımlar)

## 1. Problem Tanımı

Sabit zamanlı sinyal programları her trafik durumunda aynı faz sürelerini uygular: trafik azken araçlar boş bir yön için kırmızıda bekler, trafik artınca ya da bir şerit kapanınca yoğun yöne yeterli yeşil verilmez ve kuyruk büyür. Projede şu soru incelenir: ölçülen trafiğe göre sinyal planını değiştiren basit ve açıklanabilir bir eşik kuralı, gerçek bir yol ağında sabit programa göre bekleme ve kuyruğu ne kadar azaltır ve bunun bedeli nedir? Karar, gerçek bir veri akışı üzerinden (Kafka → Spark → Kafka → TraCI) SUMO'ya geri uygulanır.

## 2. Seçilen Gerçek Konum

![Çalışma alanının SUMO ağı](docs/results/sekiller/sekil1_ag.png)

- **Konum:** Baraj Yolu çevresi, Esenşehir, Ümraniye, İstanbul. Aynı arter üzerinde birbirine 100–300 m mesafede üç sinyalize kavşak (J1, J2, J3); bir kavşağın kuyruğu komşusunu etkileyebilir.
- **Harita:** OpenStreetMap; SUMO OSM Web Wizard ve `netconvert` (SUMO 1.28.0) ile SUMO ağına dönüştürüldü. Seçilen alan: 29,17242–29,18017 D, 41,00647–41,00802 K.
- **Ölçüm:** üç kavşağın 17 giriş şeridi. J1'de 3, J2 ve J3'te 2 yeşil faz grubu vardır.

## 3. Veri ve Senaryo Hazırlama

- Gerçek trafik sayımı olmadığı için talep **sentetiktir**: normal (saatte 600 araç), yoğun (saatte 1000 araç) ve bozulma (yoğun talep + `1037344617#2` kenarında iki şerit kapalı).
- Üç senaryo tek bir 3600 s'lik veri setinde (`birlesik_3600`) art arda gelir: 0–20 dk normal, 20–40 dk yoğun, 40–60 dk bozulma; toplam 866 araç, tohum 42.
- Teleport kapalıdır; kilitlenmeye yol açan bir şerit bağlantısı düzeltildi. Ağ ve talep `scripts/build_combined_scenario.py` ile yeniden üretilir.
- TraCI her 10 s'lik pencerede şerit başına bir kayıt üretir: kuyruk, durma süresi, geçen araç, hız, doluluk, faz ve plan. Koşu sonunda SUMO çıktısından bekleme, seyahat süresi, durma ve CO₂ hesaplanır.

## 4. Yazılım Mimarisi ve Veri Akışı

![Sistem mimarisi ve veri akışı](docs/results/sekiller/sekil2_mimari.png)

OpenStreetMap → SUMO → Python / TraCI → Kafka `traffic.measurements` → Spark Structured Streaming (eşik kararı) → Kafka `traffic.decisions` → TraCI → SUMO. Ölçümler ve kararlar ClickHouse'ta saklanır, Grafana'da canlı gösterilir.

- **Docker Compose** (tek komut): Kafka, Kafka konularını kuran `topics` servisi, ClickHouse (şema kendiliğinden kurulur), Spark karar işi (kendiliğinden başlar) ve Grafana.
- **Ana makine:** SUMO ve onu süren Python üreticisi (`src/streaming/kafka_producer.py`). SUMO-GUI ve TraCI doğrudan Windows'ta kullanıldığı için bu kısım konteynerde değildir.

## 5. Threshold (Eşik) Mantığı

- **Gösterge:** kavşaktaki ortalama duran araç sayısı (`Σ window_halted_vehicle_seconds / 10`), bir döngü boyunca (9 pencere, 90 s) hareketli ortalama.
- **Seviyeler:** düşük / orta / yüksek. Her sınırda çıkış ve iniş için iki eşik (histerezis); eşikler kavşak başına ayrıdır.
- **Kararlılık:** değişim için 9 ardışık pencere (90 s) onayı, iki değişiklik arasında en az 120 s, her kararda en fazla bir seviye.
- **Planlar:** döngüler J1 54/66/80 s, J2 ve J3 44/54/66 s; yeşil, faz grupları arasında sabit koşudaki beklemeye göre dağıtılır. Yeni plan döngü başında, çalışan yeşil kesilmeden uygulanır.
- Eşikler ve planlar: `configs/decision/threshold_plans.json`.

## 6. Deneysel Tasarım

- Karşılaştırılan: sabit program ve adaptif kontrol. Aynı tutulan: ağ, talep, senaryo sırası, tohum (42), süre (3600 s), 10 s ölçüm penceresi.
- İki koşu da gerçek akışta (Kafka + Spark) ve aynı anda `--speed 5` ile yapıldı; her yöntem bir koşu.
- Ölçüler: bekleme ve kuyruk (birincil); seyahat süresi, zaman kaybı, throughput, ortalama hız, durma sayısı, CO₂ ve uçtan uca gecikme.

## 7. Sonuçlar

Aynı veri seti, ağ ve tohumla (42) gerçek akışta (Kafka + Spark) yapılan koşular. Değerler "sabit → adaptif (değişim)" biçimindedir; bekleme, kuyruk, süre, durma ve CO₂ için negatif değişim iyileşmedir.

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
- Throughput neredeyse aynı, geçen araç sayısını talep belirliyor.
- Durma sayısı arttı: adaptif planların döngüsü daha kısa (44–80 s, sabitte 90 s), araçlar daha sık ama daha kısa duruyor.
- Başlangıç planlarından sonra 7 plan değişikliği oldu (J1 3, J2 3, J3 1); 971 fazın hepsi planın verdiği sürede çalıştı.

## 8. Tartışma

- **Durma sayısı arttı**, en çok normal trafikte (%19,3); kısa döngünün bedeli budur.
- **Kazancın önemli bölümü kısa döngü ve talebe göre yeşil dağılımından geliyor:** seviye değiştirmeden hep "orta" planda kalmak da benzer bekleme veriyor; seviye değişikliği yoğun ve bozulma bölümlerine yaklaşık %7–9 ek kazanç katıyor.
- **Ağ doygun değil:** throughput iki yöntemde aynı; uzun döngü kuyruğu boşaltmıyor, bu yüzden yüksek plan yalnızca J1'de kısa süre seçildi.
- **Tek tohum ve sentetik talep:** bekleme farkı tohuma göre ±2–3 s oynuyor; yön değişmiyor ama %1–3'lük farklar anlamlı sayılmamalı. Eşikler aynı veri setinde ayarlandı.

## 9. Gereksinimler

| Yazılım | Sürüm | Not |
|---|---|---|
| Docker Desktop (Compose v2) | güncel | Windows'ta WSL 2 ile; en az 4 GB bellek ayrılmalı |
| Eclipse SUMO | 1.28.0 | `SUMO_HOME` ortam değişkeni kurulum klasörünü göstermeli (Windows kurulumu varsayılan `C:\Program Files (x86)\SUMO` ise gerekmez) |
| Python | 3.10 veya üstü | `pip install -r requirements.txt` (kafka-python-ng 2.2.3); TraCI SUMO ile gelir |
| Git | güncel | depoyu indirmek için |

Docker imajları sürümüyle sabitlenmiştir: `apache/kafka:4.4.0`, `apache/spark:4.3.0-python3` (+ Kafka bağlayıcısı, `docker/spark/Dockerfile`), `clickhouse:26.10.11.12-jammy`, `grafana/grafana:12.4.16` (+ `grafana-clickhouse-datasource` 4.26.0).

## 10. Başka Bir Bilgisayarda Kurulum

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

## 11. Sistemi Başlatma (Tek Komut)

```powershell
docker compose up -d --build --wait
```

Bu komut imajları indirir/derler, Kafka'yı başlatır, `traffic.measurements` ve `traffic.decisions` konularını kurar, ClickHouse tablolarını oluşturur, Spark eşik karar işini başlatır ve Grafana panosunu açar. İlk çalıştırma imaj indirme yüzünden birkaç dakika sürebilir; sonraki açılışlarda `docker compose up -d --wait` yeterlidir. Komut bittiğinde `docker compose ps` çıktısında `topics` servisi `Exited (0)`, diğerleri `healthy`/`running` görünür.

- Pano: http://127.0.0.1:3000 (giriş gerekmez; tam ekran için adrese `?kiosk` ekle).
- Karar işinin hazır olduğunu görmek için: `docker compose logs -f spark` içinde `Karar isi basladi ... N=9, K=9` satırı (yaklaşık 20 s).

## 12. Koşuları Çalıştırma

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

## 13. Sonuçları ve Şekilleri Üretme

```powershell
python src/analytics/compare_runs.py
```

Şekiller gerçek koşu verisinden çizilir. `--export` ClickHouse'tan CSV alır (servisler açık olmalı), argümansız çalıştırma depodaki CSV'lerden çizer; yani şekiller simülasyon yeniden çalıştırılmadan da üretilebilir:

```powershell
pip install -r requirements-report.txt
```

```powershell
python scripts/make_report_figures.py --export
```

Birim testleri: `python -m unittest discover -s tests/unit`. Kafka ve Spark olmadan karar mantığını hızlıca denemek için: `python src/control/simulate_closed_loop.py` (yaklaşık 1 dakika).

## 14. Kapatma

```powershell
docker compose down
```

Veriler Docker birimlerinde kalır. `docker compose down -v` ClickHouse ve Grafana verilerini de siler.

## 15. Sorun Giderme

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

## 16. Klasörler

- `configs/`: SUMO ağı ve senaryoları, karar eşikleri ve planları, ClickHouse ve Grafana yapılandırmaları
- `docs/results/`: sonuç şekilleri (`sekiller/`) ve şekillerin verisi (`veri/`)
- `scripts/`: birleşik veri setini (`build_combined_scenario.py`) ve rapor şekillerini (`make_report_figures.py`) üreten betikler
- `src/`: ölçüm (`traffic`), Kafka üreticisi (`streaming`), Spark karar işi (`decision`), TraCI plan kontrolcüsü (`control`), karşılaştırma (`analytics`)
- `tests/`: birim testleri
- `dashboards/`: Grafana panosu

## 17. Harita, Veri ve Üçüncü Taraf Yazılımlar

Harita verisi © OpenStreetMap katkıcıları, [ODbL](https://www.openstreetmap.org/copyright). Trafik talebi sentetiktir, gerçek sayım değildir.

| Yazılım | Sürüm | Görevi | Lisans |
|---|---|---|---|
| Eclipse SUMO (OSM Web Wizard, netconvert, TraCI) | 1.28.0 | Trafik simülasyonu ve ışık kontrolü | EPL-2.0 |
| Apache Kafka | 4.4.0 | Ölçüm ve karar mesajları | Apache-2.0 |
| Apache Spark (Structured Streaming) | 4.3.0 | Eşik karar işi | Apache-2.0 |
| ClickHouse | 26.10.11.12 | Ölçüm, karar ve özet veritabanı | Apache-2.0 |
| Grafana + grafana-clickhouse-datasource | 12.4.16 + 4.26.0 | Canlı pano | AGPL-3.0, Apache-2.0 |
| kafka-python-ng | 2.2.3 | Python Kafka istemcisi | Apache-2.0 |
| matplotlib | 3.11.2 | Sonuç şekilleri | Matplotlib (PSF tabanlı) |
