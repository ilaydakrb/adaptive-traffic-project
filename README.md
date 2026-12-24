# Adaptif Trafik Sinyal Kontrol Sistemi

## Final Raporu

📄 **[Final Raporu (PDF)](docs/Final_Raporu.pdf)**

Projenin problem tanımı, yöntemi, deneyleri, sonuçları ve tartışması bu raporda ayrıntılı olarak anlatılmıştır. Aşağıdaki bölümler raporun özetini ve sistemi çalıştırma adımlarını içerir.

## Özet

İstanbul Ümraniye'de Baraj Yolu üzerindeki üç bağlı sinyalize kavşak, OpenStreetMap verisinden SUMO'ya aktarılmıştır. Ödevdeki sabit zamanlı program (90 s döngü, eşit yeşil, 6 s sarı) ile kavşaktaki duran araç sayısına göre düşük/orta/yüksek plan seçen eşik tabanlı adaptif kontrol, aynı ağ, talep ve tohumla karşılaştırılır.

Ölçümler TraCI ile 10 saniyelik pencerelerde toplanıp Kafka'ya yazılır, Spark Structured Streaming ile eşik kararına dönüştürülür ve karar yeniden Kafka üzerinden SUMO'daki ışıklara uygulanır (kapalı döngü). Tüm ölçüm ve kararlar ClickHouse'ta saklanır, Grafana panosunda canlı izlenir.

Adaptif kontrol ortalama bekleme süresini normal trafikte %19,5, yoğun trafikte %33,8 ve bozulma senaryosunda %37,2 azaltmıştır. Kuyruk, seyahat süresi ve CO₂ salımı da üç senaryoda düşmüş, durma sayısı ise daha kısa döngüler nedeniyle artmıştır.

Sonuç şekilleri [`docs/results/sekiller/`](docs/results/sekiller/), şekillerin verisi [`docs/results/veri/`](docs/results/veri/) içindedir.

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

Sabit zamanlı sinyal programları her trafik durumunda aynı faz sürelerini uygular: trafik azken araçlar boş bir yön için kırmızıda bekler, trafik artınca ya da bir şerit kapanınca yoğun yöne yeterli yeşil verilmez ve kuyruk büyür. Projede şu soru incelenir: ölçülen trafiğe göre sinyal planını değiştiren basit ve açıklanabilir bir eşik kuralı, gerçek bir yol ağında sabit programa göre bekleme ve kuyruğu ne kadar azaltır ve bunun bedeli nedir?

Projenin kapsamı:

- **Kontrol edilen sistem:** gerçek bir konumdaki birbirine bağlı üç sinyalize kavşak.
- **Karşılaştırma tabanı:** ödevde tanımlanan sabit program (90 s döngü, faz grupları arasında eşit yeşil, 6 s sarı).
- **Adaptif yöntem:** eşik tabanlı plan seçimi. Karar, gerçek bir veri akışı üzerinden (Kafka → Spark → Kafka → TraCI) SUMO'ya geri uygulanır.
- **Trafik durumları:** normal trafik, yüksek yoğunluk ve trafik bozulması (şerit kapanması).
- **Başarı ölçütleri:** araç başına bekleme süresi ve kuyruk (birincil); seyahat süresi, zaman kaybı, throughput, ortalama hız, durma sayısı ve CO₂ salımı (ikincil). Uçtan uca veri gecikmesi ayrıca izlenir.

## 2. Seçilen Gerçek Konum

![Çalışma alanının SUMO ağı](docs/results/sekiller/sekil1_ag.png)

*J1–J3 sinyalize kavşaklar, mavi kenarlar ölçüm yapılan giriş kolları, kırmızı kenar bozulma senaryosunda iki şeridi kapanan kenardır.*

- **Konum:** Baraj Yolu çevresi, Esenşehir, Ümraniye, İstanbul. Baraj Yolu bu kesimde Kürkçüler Caddesi ve Kurtuluş Caddesi ile kesişen, iki yönlü ve çok şeritli bir ana arterdir.
- **Neden burası:** aynı arter üzerinde birbirine yaklaşık 100–300 m mesafede üç sinyalize kavşak (J1, J2, J3) vardır. Bir kavşağın kuyruğu komşusunu etkileyebildiği için tek kavşaklı bir örnekten daha gerçekçi bir test ortamıdır.
- **Harita:** OpenStreetMap; SUMO OSM Web Wizard ve `netconvert` (SUMO 1.28.0) ile SUMO ağına dönüştürüldü. Seçilen alan: 29,17242–29,18017 D, 41,00647–41,00802 K. Yollar bütün olarak alındığı için dönüştürülen ağ bu alandan daha geniştir.
- **Ağ dosyaları:** ana ağ `configs/sumo/osm.net.xml.gz`, deneyde kullanılan ağ `configs/sumo/birlesik_3600.net.xml.gz`, kaynak OSM çıktısı `configs/sumo/osm_bbox.osm.xml.gz`.

Üç kavşağın toplam 17 giriş şeridi ölçülür. Ödevdeki sabit program (`configs/sumo/fixed_tls.add.xml`) kavşaklara şöyle uygulanır:

| Kavşak | Giriş şeridi | Yeşil faz grupları (SUMO faz no → yaklaşım) | Sabit program (yeşil + sarı) |
|---|---:|---|---|
| J1 | 6 | 0 → doğu ana kol + batı; 2 → güneybatı; 4 → doğu bağlantı kolu | 24/24/24 s + 3×6 s = 90 s |
| J2 | 5 | 0 → doğu + batı; 2 → güney | 39/39 s + 2×6 s = 90 s |
| J3 | 6 | 0 → doğu ana kol + güneybatı; 2 → kuzeybatı + doğu bağlantı kolu | 39/39 s + 2×6 s = 90 s |

## 3. Veri ve Senaryo Hazırlama

### Yol Ağının Hazırlanması

- OSM Web Wizard çıktısı SUMO'da görsel olarak incelendi ve üç sinyal denetleyicisinin aynı bağlı yol sistemi üzerinde olduğu doğrulandı. OSM'den tahmin edilen sinyal programları ödevdeki sabit programla değiştirildi.
- Bozulma senaryosunda açık kalan tek şeritten düz akışın sürebilmesi için bağlantılar eklendi. Bu değişiklikler yalnızca deney ağındadır; üç kavşağın faz programları ve sinyal bağlantıları ana ağla aynıdır.
- Teleport kapalıdır (`time-to-teleport = -1`): kuyruktaki araçlar simülasyondan atılmaz, böylece sonuçlar yapay olarak iyileşmez.
- 15 m uzunluğundaki `230240803#1` kenarında zorunlu şerit değişimi bazı tohumlarda kilitlenmeye yol açıyordu. `birlesik_3600.con.xml` ile bu bağlantı düzeltildi; sonrasında sabit koşu 1–15 ve 42 tohumlarının hepsinde kilitlenmeden tamamlandı.
- Ağ ve talep `scripts/build_combined_scenario.py` ile yeniden üretilir.

### Trafik Talebi ve Senaryolar

Gerçek trafik sayımı olmadığı için talep **sentetiktir**; araç sayıları gerçek sayım olarak yorumlanmamalıdır. Üç senaryo tek bir 3600 s'lik veri setinde (`birlesik_3600`) art arda gelir; toplam 866 araç, tohum 42.

| Zaman aralığı | Senaryo | Talep | Kalkan araç | Koşul |
|---|---|---|---:|---|
| 0–20 dk | Normal | 600 araç/saat | 200 | Olağan trafik |
| 20–40 dk | Yoğun | 1000 araç/saat | 333 | Zamana dengeli dağıtılmış talep; aşırı yığılan alt koldaki rotalar ana kollara kaydırılmış |
| 40–60 dk | Bozulma | 1000 araç/saat | 333 | Yoğun talep + `1037344617#2` kenarında iki şerit kapalı, bir şerit açık |

### Ölçümlerin Toplanması

Python betiği SUMO'yu TraCI ile adım adım ilerletir. Her 10 s'lik pencerede 17 giriş şeridinin her biri için bir JSON kaydı üretilir (koşu başına 360 pencere × 17 şerit = 6120 kayıt). Şerit, yaklaşım ve kavşak eşlemesi `src/traffic/approaches.json` dosyasındadır. Başlıca alanlar:

| Alan | Anlamı |
|---|---|
| `run_id`, `dataset`, `scenario`, `strategy` | Koşu kimliği, veri seti, pencerenin senaryosu, kontrol yöntemi |
| `window_start_s`, `simulation_step` | Pencere başlangıcı ve simülasyon saniyesi |
| `intersection_id`, `approach_id`, `lane_id` | Kavşak, yaklaşım ve şerit kimlikleri |
| `queue_length` | Pencere sonunda duran (hız < 0,1 m/s) araç sayısı |
| `window_halted_vehicle_seconds` | Pencere boyunca duran araçların toplam durma süresi (araç·s) |
| `passed_vehicle_count` | Kavşak içi dedektörden geçen araç sayısı |
| `mean_speed`, `occupancy_pct`, `stop_count` | Ortalama hız, doluluk, durma olayı sayısı |
| `phase_id`, `signal_state`, `signal_plan` | Etkin faz, ışık durumu ve çalışan plan |
| `produced_at` | Kaydın Kafka'ya gönderildiği zaman (gecikme ölçümü için) |

Tam şema `configs/clickhouse/init/001-schema.sql` dosyasındadır. Koşu sonunda SUMO'nun yolculuk çıktısından senaryo başına bekleme, seyahat süresi, zaman kaybı, durma, hız ve CO₂ hesaplanır; araçlar kalkış zamanlarının senaryosuna göre gruplanır (`src/analytics/run_metrics.py`).

## 4. Yazılım Mimarisi ve Veri Akışı

![Sistem mimarisi ve veri akışı](docs/results/sekiller/sekil2_mimari.png)

OpenStreetMap → SUMO → Python / TraCI → Kafka `traffic.measurements` → Spark Structured Streaming (eşik kararı) → Kafka `traffic.decisions` → TraCI → SUMO. Sistem iki bölümden oluşur:

- **Docker Compose** (tek komut): Kafka, Kafka konularını kuran `topics` servisi, ClickHouse (şema kendiliğinden kurulur), Spark karar işi (kendiliğinden başlar) ve Grafana.
- **Ana makine:** SUMO ve onu süren Python üreticisi. SUMO-GUI ve TraCI doğrudan Windows'ta kullanıldığı için bu kısım konteynerde değildir.

Bir ölçümün yolculuğu adım adım şöyledir:

1. **SUMO → Python üretici:** `src/streaming/kafka_producer.py` simülasyonu `--speed` katsayısıyla ilerletir (5× hızda 10 simülasyon saniyesi 2 gerçek saniyedir) ve her pencerenin 17 şerit kaydını JSON olarak gönderir.
2. **Kafka:** kayıtlar `traffic.measurements` konusuna kavşak kimliği anahtarıyla yazılır (3 bölüm); böylece aynı kavşağın kayıtları sırasını korur. Kararlar `traffic.decisions` konusundadır.
3. **Spark Structured Streaming:** `src/decision/threshold_decision_job.py` saniyede bir yeni ölçümleri okur, ham kayıtları ClickHouse'a yazar, şerit kayıtlarını kavşak pencerelerine toplar ve eşik mantığını çalıştırır. Plan değişikliği varsa kararı hem Kafka'ya hem ClickHouse'a yazar.
4. **Kafka → Python üretici → SUMO:** adaptif koşuda üretici kendi koşusuna ait kararları dinler. `src/control/plan_controller.py` yeni planı çalışan yeşili kesmeden, döngü başında uygular; faz sırası ve 6 s sarılar korunur.
5. **ClickHouse:** `measurements` (ham ölçüm), `decisions` (plan değişiklikleri ve gerekçeleri), `decision_state` (her pencere için gösterge, seviye, sayaç) ve `run_summary` (koşu sonu özeti) tablolarını tutar.
6. **Grafana:** aktif senaryoyu, her kavşağın planını, sabit ve adaptif kuyruk/bekleme eğrilerini, Spark kararlarını, uçtan uca gecikmeyi ve karşılaştırma tablosunu canlı gösterir (`dashboards/trafik-demo.json`).

Karar mantığı Spark'tan bağımsız bir Python modülündedir (`src/decision/threshold_logic.py`); birim testleri ve çevrimdışı denemeler aynı kodu kullanır.

## 5. Threshold (Eşik) Mantığı

### Gösterge

Her kavşak için pencere başına ortalama duran araç sayısı kullanılır: `Σ window_halted_vehicle_seconds / 10`. Pencere sonundaki anlık kuyruk yerine bu değer seçilmiştir, çünkü 10 s boyunca biriken beklemeyi sayar ve ölçüm anındaki ışık rengine daha az bağlıdır. Gösterge, K = 9 pencerelik (90 s, bir sabit döngü) hareketli ortalama ile yumuşatılır.

### Seviyeler, Eşikler ve Histerezis

Üç seviye vardır: düşük, orta ve yüksek. Her sınırda üst seviyeye çıkmak için bir çıkış, geri inmek için daha düşük bir iniş eşiği bulunur. İki eşik arasındaki değerler seviyeyi değiştirmez; bu histerezis eşik çevresinde gidip gelmeyi önler. Kavşakların yükü farklı olduğu için eşikler kavşak başına ayrıdır (yumuşatılmış gösterge, duran araç):

| Kavşak | Orta: çıkış / iniş | Yüksek: çıkış / iniş |
|---|---:|---:|
| J1 | 3,0 / 2,2 | 5,0 / 4,0 |
| J2 | 1,4 / 0,8 | 2,0 / 1,5 |
| J3 | 1,3 / 0,9 | 2,0 / 1,4 |

### Karar Kuralı

- Seviye, gösterge N = 9 ardışık pencere (90 s) boyunca aynı yeni seviyeyi isterse değişir.
- Her karar en fazla bir seviye değiştirir (düşük ↔ orta ↔ yüksek).
- İki plan değişikliği arasında en az 120 s olmalıdır; böylece yeni plan en az bir tam döngü çalışır.
- Koşu orta seviyeden başlar. Yeni plan ışığa bir sonraki döngü başında uygulanır.

N ve K değerleri sabit koşunun ölçümleri üzerinde karşılaştırılarak seçilmiştir (`src/decision/evaluate_thresholds.py`). Yumuşatmasız ve kısa onay süresi (K = 1, N = 3) sık geçiş üretmiş, uzun onay süresi (K = 9, N = 20) ise yoğun bölümün yarısını kaçırmıştır. Seçilen değerler birlikte yaklaşık 3 dakikalık tepki süresi verir.

### Sinyal Planları

Yeşil süre, faz grupları arasında sabit koşuda o grupta biriken beklemenin oranına göre dağıtılır (J1 %50/%27/%23, J2 %64/%36, J3 %72/%28). Yeşil süreler 10–60 s arasındadır, sarılar 6 s'dir. Tabloda faz gruplarının yeşil süreleri (s) ve döngü uzunluğu verilmiştir:

| Kavşak | Sabit (ödev) | Düşük | Orta | Yüksek |
|---|---|---|---|---|
| J1 | 24/24/24 (90 s) | 16/10/10 (54 s) | 24/13/11 (66 s) | 31/17/14 (80 s) |
| J2 | 39/39 (90 s) | 20/12 (44 s) | 27/15 (54 s) | 35/19 (66 s) |
| J3 | 39/39 (90 s) | 22/10 (44 s) | 30/12 (54 s) | 39/15 (66 s) |

Eşikler ve planlar `configs/decision/threshold_plans.json` dosyasındadır.

### Kapalı Döngüde İnce Ayar

Döngü uzunlukları ve eşikler, aynı karar mantığını Kafka ve Spark olmadan çalıştıran hızlı simülasyonla (`src/control/simulate_closed_loop.py`) ayarlanmıştır. Denenen başlıca seçenekler (tohum 42):

| Seçenek | Bekleme, s/araç (normal / yoğun / bozulma) |
|---|---|
| Sabit program (90 s, eşit yeşil) | 20,2 / 32,2 / 33,1 |
| Adaptif, 60/90/120 s döngü (ilk sürüm) | 14,2 / 34,5 / 38,3 |
| Adaptif, eşit yeşil, 60/75/90 s | 15,7 / 37,4 / 43,8 |
| **Adaptif, seçilen döngüler ve son eşikler** | **16,2 / 21,3 / 20,8** |
| Hep "orta" plan, seviye değişmeden | 16,2 / 23,3 / 22,3 |

İlk sürümde yüksek planın 120 s'lik döngüsü kırmızıda bekleyen araç sayısını artırdığı için döngüler kısaltılmıştır. 30'dan fazla eşik ayarı denenmiş, toplam plan değişikliği 19'dan 10'a inerken bekleme aynı düzeyde kalmıştır.

## 6. Deneysel Tasarım

- **Karşılaştırılan:** sabit program ve adaptif kontrol.
- **Aynı tutulan:** ağ, talep (866 araç), senaryo sırası ve süreleri, şerit kapanması, tohum (42), simülasyon süresi (3600 s), 10 s ölçüm penceresi, teleport kapalı.
- **Çalıştırma:** iki koşu da gerçek akışta (Kafka + Spark) ve aynı anda `--speed 5` ile yapıldı. Sabit koşu da ölçümlerini aynı yoldan geçirir ama kararları uygulamaz; böylece iki yöntemin verisi aynı biçimde toplanır.
- **Tekrar:** her yöntem bir koşu. SUMO aynı tohumla aynı sonucu verir.

| Ölçü | Tanım | Daha iyi |
|---|---|---|
| Bekleme süresi | Aracın hızının 0,1 m/s altında geçirdiği süre, araç başına | düşük |
| Kuyruk | 10 s pencerelerde üç kavşaktaki duran araç toplamının ortalaması | düşük |
| Seyahat süresi | Kalkıştan varışa geçen süre, araç başına | düşük |
| Zaman kaybı | Serbest akış hızına göre kaybedilen süre | düşük |
| Throughput | Senaryo süresinde hedefine varan araç, araç/saat | yüksek |
| Ortalama hız | Rota uzunluğu / seyahat süresi | yüksek |
| Durma sayısı | Araç başına durma | düşük |
| CO₂ | SUMO emisyon modeli (HBEFA), araç başına ve toplam | düşük |
| Uçtan uca gecikme | Ölçümün üreticiden çıkışı ile ClickHouse'a yazılması arası | düşük |

## 7. Sonuçlar

### Sabit ve Adaptif Kontrolün Karşılaştırması

Değerler "sabit → adaptif (değişim)" biçimindedir; throughput ve ortalama hız dışındaki ölçülerde negatif değişim iyileşmedir.

| Ölçü | Normal | Yoğun | Bozulma |
|---|---:|---:|---:|
| Bekleme (s/araç) | 20,16 → 16,23 (**−19,5 %**) | 32,21 → 21,31 (**−33,8 %**) | 33,11 → 20,79 (**−37,2 %**) |
| Kuyruk (duran araç, 3 kavşak) | 3,44 → 2,56 (−25,6 %) | 8,84 → 5,46 (−38,2 %) | 10,29 → 5,59 (−45,7 %) |
| Seyahat süresi (s/araç) | 96,92 → 93,75 (−3,3 %) | 101,75 → 92,80 (−8,8 %) | 103,28 → 91,36 (−11,5 %) |
| Zaman kaybı (s/araç) | 38,08 → 34,97 (−8,2 %) | 51,74 → 42,82 (−17,2 %) | 52,75 → 41,08 (−22,1 %) |
| Throughput (araç/saat) | 552 → 555 (+0,5 %) | 969 → 963 (−0,6 %) | 981 → 1002 (+2,1 %) |
| Ortalama hız (m/s) | 12,24 → 12,29 (+0,4 %) | 12,30 → 12,63 (+2,7 %) | 12,22 → 13,08 (+7,0 %) |
| Durma (kez/araç) | 0,88 → 1,05 (+19,3 %) | 1,33 → 1,41 (+6,0 %) | 1,27 → 1,29 (+1,6 %) |
| CO₂ (g/araç) | 301,8 → 300,4 (−0,5 %) | 342,4 → 334,9 (−2,2 %) | 348,5 → 334,1 (−4,1 %) |
| Toplam CO₂ (kg) | 60,36 → 60,08 (−0,5 %) | 113,69 → 111,51 (−1,9 %) | 105,24 → 102,56 (−2,5 %) |

![Senaryo bazında sabit ve adaptif karşılaştırma](docs/results/sekiller/sekil3_olculer.png)

- Adaptif kontrol üç senaryoda da bekleme, kuyruk, seyahat süresi, zaman kaybı ve CO₂'yi azaltıyor; kazanç trafik arttıkça büyüyor.
- Throughput iki yöntemde neredeyse aynı. Koşu sonunda yolda kalan araç sabit koşuda 32, adaptifte 26.
- Durma sayısı arttı: adaptif planların döngüsü daha kısa (44–80 s, sabitte 90 s), araçlar daha sık ama daha kısa duruyor.

### Zaman İçindeki Kuyruk

![Üç kavşaktaki duran araç toplamının zaman içindeki seyri](docs/results/sekiller/sekil4_kuyruk_zaman.png)

Normal bölümde iki yöntem arasındaki fark küçüktür. 20. dakikadan sonra talep arttığında sabit programın kuyruğu 8–11 araca çıkarken adaptif kontrolün kuyruğu çoğunlukla 4–7 araç arasında kalır. Şerit kapandıktan sonra da (40. dakika) adaptif kontrolün kuyruğu sabit programın altındadır.

### Adaptif Kontrolün Kararları

![Kavşakların göstergesi, eşikleri ve seçilen plan seviyeleri](docs/results/sekiller/sekil5_plan_seviyeleri.png)

Üç kavşak da orta planla başlar. Sonrasında 7 plan değişikliği olmuştur (J1 3, J2 3, J3 1):

| Simülasyon zamanı | Kavşak | Seviye | Yeşil (döngü) | Gerekçe |
|---|---|---|---|---|
| 110 s (1,8 dk) | J1 | orta → düşük | 16/10/10 (54 s) | gösterge 1,57, eşik 2,2 |
| 110 s (1,8 dk) | J2 | orta → düşük | 20/12 (44 s) | gösterge 0,36, eşik 0,8 |
| 110 s (1,8 dk) | J3 | orta → düşük | 22/10 (44 s) | gösterge 0,24, eşik 0,9 |
| 1460 s (24,3 dk) | J1 | düşük → orta | 24/13/11 (66 s) | gösterge 4,06, eşik 3,0 |
| 2280 s (38,0 dk) | J2 | düşük → orta | 27/15 (54 s) | gösterge 1,50, eşik 1,4 |
| 2560 s (42,7 dk) | J2 | orta → düşük | 20/12 (44 s) | gösterge 0,38, eşik 0,8 |
| 3280 s (54,7 dk) | J1 | orta → yüksek | 31/17/14 (80 s) | gösterge 6,29, eşik 5,0 |

Yoğun bölüm başladıktan yaklaşık 4 dakika sonra J1 orta plana çıkar, bozulmanın son dakikalarında da yüksek plana geçer. Adaptif koşuda çalışan 971 fazın hepsi planın verdiği sürede çalışmıştır.

### Veri Hattının Gecikmesi

Ölçümün üreticiden çıkışı ile Spark tarafından ClickHouse'a yazılması arasındaki gerçek süre:

| Koşu | Kayıt | Ortalama | Medyan | %95 | En büyük |
|---|---:|---:|---:|---:|---:|
| Sabit | 6120 | 423 ms | 411 ms | 421 ms | 2505 ms |
| Adaptif | 6120 | 1627 ms | 1620 ms | 1629 ms | 3695 ms |

Ölçümden karara geçen süre medyan yaklaşık 1,6 s'dir; 5× hızda bu, simülasyonda yaklaşık 8 saniyeye, yani bir pencereden kısa bir süreye karşılık gelir. Karar penceresinin bitişinden planın ışığa uygulanmasına kadar 25–65 simülasyon saniyesi geçer, çünkü çalışan döngünün bitmesi beklenir.

## 8. Tartışma

- **Durma sayısı arttı.** Kısa döngüde araçlar daha sık kırmızıya denk gelir ama her seferinde daha kısa bekler. Artış en çok normal trafiktedir (%19,3); yoğun trafikte %6,0, bozulmada %1,6'dır. Durma sayısı önemliyse döngü alt sınırı yükseltilebilir veya kavşaklar arası koordinasyon (yeşil dalga) eklenebilir.
- **Kazancın çoğu kısa döngü ve talebe göre yeşil dağılımından geliyor.** Seviye değiştirmeden hep "orta" planda kalmak da benzer bekleme veriyor; seviye değişikliği yoğun ve bozulma bölümlerine yaklaşık %7–9 ek kazanç katıyor, normal trafikte fark yok.
- **Tek tohum ve sentetik talep.** Bekleme farkı ek denemelerde ±2–3 s oynuyor; yön değişmiyor ama %1–3'lük farklar anlamlı sayılmamalı. Eşikler aynı veri setinde ayarlandı. Kesin sonuç için birkaç tohumla tekrar ve gerçek sayım verisiyle kalibrasyon gerekir.
- **Ölçüm sınırları.** Kuyruk yalnızca tanımlı ölçüm bölümünü kapsar; bir saniyeden kısa duruşlar kaçırılabilir. Spark işi yeniden başlarsa yayındaki koşular başlangıç seviyesinden devam eder.

**Sonuç:** basit ve açıklanabilir bir eşik kuralı, ödevdeki sabit programa göre beklemeyi %19–37, kuyruğu %26–46 azaltmış; durma sayısını %2–19 artırmıştır. Sonraki adımlar birkaç tohumla tekrar, kavşaklar arası koordinasyon, durma sayısını da gözeten bir gösterge ve isteğe bağlı olarak pekiştirmeli öğrenme tabanlı bir denetleyiciyle karşılaştırmadır.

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
- `docs/Final_Raporu.pdf`: final raporu
- `docs/results/`: sonuç şekilleri (`sekiller/`) ve şekillerin verisi (`veri/`)
- `scripts/`: birleşik veri setini (`build_combined_scenario.py`) ve rapor şekillerini (`make_report_figures.py`) üreten betikler
- `src/`: ölçüm (`traffic`), Kafka üreticisi (`streaming`), Spark karar işi (`decision`), TraCI plan kontrolcüsü (`control`), karşılaştırma (`analytics`)
- `tests/`: birim testleri
- `dashboards/`: Grafana panosu

## 17. Harita, Veri ve Üçüncü Taraf Yazılımlar

Harita verisi © OpenStreetMap katkıcıları, [ODbL](https://www.openstreetmap.org/copyright). Trafik talebi sentetiktir, gerçek sayım değildir.

| Yazılım | Sürüm | Görevi | Lisans |
|---|---|---|---|
| OpenStreetMap verisi | – | Yol geometrisi, şerit ve kavşak yapısı | ODbL 1.0 |
| Eclipse SUMO (OSM Web Wizard, netconvert, TraCI) | 1.28.0 | Trafik simülasyonu ve ışık kontrolü | EPL-2.0 |
| Apache Kafka | 4.4.0 | Ölçüm ve karar mesajları | Apache-2.0 |
| Apache Spark (Structured Streaming) | 4.3.0 | Eşik karar işi | Apache-2.0 |
| spark-sql-kafka-0-10, kafka-clients, commons-pool2 | 4.3.0 / 3.9.2 / 2.13.1 | Spark'ın Kafka bağlayıcısı | Apache-2.0 |
| ClickHouse | 26.10.11.12 | Ölçüm, karar ve özet veritabanı | Apache-2.0 |
| Grafana + grafana-clickhouse-datasource | 12.4.16 + 4.26.0 | Canlı pano | AGPL-3.0, Apache-2.0 |
| kafka-python-ng | 2.2.3 | Python Kafka istemcisi | Apache-2.0 |
| matplotlib | 3.11.2 | Sonuç şekilleri | Matplotlib (PSF tabanlı) |
