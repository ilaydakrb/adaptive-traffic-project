# Karar servisi

Trafik ölçümlerinden kavşak başına sinyal planı seçen eşik tabanlı karar işi. Planların TraCI ile SUMO'ya uygulanması sonraki adım (`src/control`).

| Dosya | Görev |
|---|---|
| `threshold_logic.py` | Karar mantığı (Spark'tan bağımsız; test ve tekrar oynatma bunu kullanır) |
| `threshold_decision_job.py` | Spark Structured Streaming işi: `traffic.measurements` → karar → Kafka + ClickHouse |
| `evaluate_thresholds.py` | JSONL ölçüm dosyasını mantıktan geçirip N, K ve eşikleri karşılaştırır |
| `configs/decision/threshold_plans.json` | Eşikler, N, K, min. kontrol aralığı ve kavşak başına yeşil süre planları |

## Çalıştırma

```powershell
docker compose up -d --build --wait                 # spark imajı Kafka bağlayıcısıyla derlenir
python src/streaming/topics.py
docker compose exec spark spark-submit --master "local[2]" /opt/project/src/decision/threshold_decision_job.py
# ikinci terminalde:
python src/streaming/kafka_producer.py --duration 3600 --speed 20
```

Git Bash'ten çalıştırırken `/opt/...` yolunun Windows yoluna çevrilmemesi için komutun önüne `MSYS_NO_PATHCONV=1` ekle. İş varsayılan olarak `--starting-offsets latest` ile başlar (yalnızca yeni mesajlar); eski mesajları da işlemek için `--starting-offsets earliest`. Kafka konumları `spark_work` biriminde checkpoint'lenir; checkpoint'i sıfırlamak için `--checkpoint` ile yeni bir yol ver.

Eşik/N denemesi (Docker gerekmez):

```powershell
python src/decision/evaluate_thresholds.py data/output/<birlesik_...>.jsonl --smoothing 1 9 --consecutive 3 6 9 20
python -m unittest discover -s tests/unit -v
```

## Karar mantığı ve gerekçeler

**Gösterge.** Pencere başına kavşaktaki ortalama duran araç sayısı: kavşağın tüm giriş şeritlerinde `Σ window_halted_vehicle_seconds / 10`. Pencere sonundaki anlık `queue_length` yerine bunu seçtik, çünkü 10 s boyunca biriken bekleme süresini sayıyor ve ışığın o anki rengine daha az bağlı. Aynı değer hem kuyruğu (kaç araç duruyor) hem beklemeyi (ne kadar süre) taşır. Faz grubu başına dağılımı (`phase_halted`) karar kaydına yazılır.

**Yumuşatma (K = 9).** Ham gösterge sinyal döngüsüyle salınıyor (sabit koşuda standart sapma ortalamaya yakın). 9 pencere = 90 s, yani bir sabit döngü üzerinden hareketli ortalama alınıyor; böylece kırmızı/yeşil salınımı ortalanıyor.

**Seviyeler ve histerezis.** Üç seviye (düşük/orta/yüksek), kavşak başına iki sınır ve her sınırda iki eşik: çıkmak için `up`, inmek için daha düşük `down`. Bant içindeki değerler seviyeyi değiştirmez; bu, eşik çevresinde gidip gelmeyi önler. Eşikler sabit süreli birleşik koşunun senaryo dağılımlarından seçildi (normal ortalama < orta `up` < yoğun ortalama civarı < yüksek `up`). Kavşaklar çok farklı yüklü olduğu için (J1 normalde 1,7, J2 0,5 araç) eşikler kavşak başına ayrı.

**Ardışık pencere (N = 6).** Seviye değişimi için yumuşatılmış göstergenin 6 ardışık pencere (60 s) boyunca aynı yeni seviyeyi istemesi gerekir. `evaluate_thresholds.py` ile birleşik sabit koşuda (3600 s) karşılaştırma:

| K | N | J1 / J2 / J3 değişim sayısı | Not |
|---|---|---|---|
| 1 | 3 | 15 / 18 / 18 | Ham göstergede raporun N=3'ü sık geçiş üretiyor |
| 1 | 20 | 0 / 0 / 0 | Ham gösterge 20 pencere boyunca eşiğin üstünde kalmıyor; hiç karar yok |
| 9 | 3 | 9 / 15 / 20 | Tepki hızlı ama J3'te dakikalarca gidip geliyor |
| **9** | **6** | **9 / 9 / 14** | Seçilen: senaryolar ayrışıyor, geçişler en az 2 dk arayla |
| 9 | 20 | 3 / 2 / 4 | 200 s gecikme; yoğun bölümün yarısı kaçıyor |

Hocanın ~20 örneği 10 s pencerede 200 s eder; bu, 1200 s'lik bir senaryo bölümünün altıda biri kadar gecikme demek. Raporun 3 penceresi (30 s) bir döngüden (90 s) kısa olduğu için döngü salınımına tepki veriyor. Yumuşatmayla birlikte N = 6 (60 s), bir döngülük ortalamanın üstüne 2/3 döngü onay ister; toplam tepki süresi yaklaşık 1,5–2 döngü.

**Minimum kontrol aralığı (120 s).** İki plan değişikliği arasında en az 120 simülasyon saniyesi (en kısa plan döngüsünün iki katı, en uzun döngünün bir katı) olmalı; yeni plan en az bir tam döngü çalışmadan tekrar değişmez. Bekleme süresi dolarken sayaç saymaya devam eder, süre dolduğunda değişim hemen yapılır. Her karar en fazla bir seviye değiştirir.

**Planlar.** Her kavşak için yeşil süreler `configs/decision/threshold_plans.json` içinde; sarılar 6 s sabit. Döngüler düşük/orta/yüksek: J1 54/66/80 s, J2 ve J3 44/54/66 s. Yeşil süre faz grupları arasında sabit koşudaki faz başına bekleme oranına göre dağıtılır (J1 %50/%27/%23, J2 %64/%36, J3 %72/%28). Yeşil süre 10–60 s arasında tutulur (config doğrulaması bunu denetler). Başlangıç seviyesi orta.

İlk sürümde döngüler 60/90/120 s idi. Kapalı döngüde (src/control) yüksek planın 120 s döngüsü kırmızıda bekleyen araç sayısını artırdı, gösterge yüksek kaldı ve kavşak yüksek planda kilitlendi (bozulmada bekleme sabite göre %18 arttı). Ağ doygun olmadığı için kısa döngüler daha az gecikme veriyor (Webster'in en iyi döngüsü kayıp süre 12–18 s ile bu yüklerde 45–65 s civarı). `src/control/simulate_closed_loop.py` ile denenen seçenekler (ortalama bekleme, s; normal / yoğun / bozulma):

| Seçenek | Bekleme |
|---|---|
| Sabit program (90 s, eşit yeşil) | 20,2 / 32,2 / 33,1 |
| Adaptif, 60/90/120 s döngü | 14,2 / 34,5 / 38,3 |
| Adaptif, 60/75/90 s (J2/J3 50/60/75) | 17,3 / 25,9 / 25,5 |
| Adaptif, eşit yeşil, 60/75/90 s | 15,7 / 37,4 / 43,8 |
| **Adaptif, 54/66/80 s (J2/J3 44/54/66), seçilen** | **16,1 / 20,8 / 23,9** |
| Adaptif, 48/60/72 s (J2/J3 40/48/60) | 14,4 / 22,2 / 23,2 |
| Hep "orta" plan (66/54 s), seviye değişmeden | 16,2 / 23,3 / 22,3 |

Son satır önemli: kazancın çoğu kısa döngü ve talebe göre yeşil dağılımından geliyor; seviye değişikliği yoğun bölümde ek %11 kazandırıyor, bozulmada sabit orta plandan %7 geride. Seçilen seçenek, en düşük yeşil süreleri koruyarak (10 s altına inmeden) en düşük toplam beklemeyi verenlerden.

## Çıktılar

Kafka `traffic.decisions` (anahtar `intersection_id`) ve ClickHouse `traffic.decisions` aynı JSON'u taşır: `decided_at`, `simulation_step`, `previous_level` → `level`, `plan_id`, `green_s`, `phase_durations_s` (TraCI için tam faz sırası), `cycle_s`, `reason`, tetikleyen `indicator`/`indicator_raw`/`threshold`/`consecutive_windows`, `phase_halted`, `measurement_produced_at` ve `latency_ms` (son ölçümün üreticiden çıkışından karara kadar geçen süre). Her koşunun ilk penceresinde her kavşak için başlangıç planı da yazılır (`previous_level` boş).

ClickHouse `traffic.decision_state`: her kavşak ve pencere için gösterge, seviye, bekleyen seviye ve ardışık sayaç (Grafana için). `traffic.measurements` ham kayıtları `produced_at` ile birlikte alır.

## Sınırlar

- Karar durumu (hareketli ortalama, seviye, sayaç) Spark sürücüsünde tutulur; iş yeniden başlarsa yayında olan koşular başlangıç seviyesinden devam eder. Kafka konumları checkpoint'lidir; yeniden başlatmada son mikro-yığın ClickHouse'a ikinci kez yazılabilir (en az bir kez teslim).
- Eşikler sabit süreli kontrol altındaki ölçümlere göre ayarlandı. Kısa döngülü planlarda kuyruklar azaldığı için kavşaklar daha çok düşük/orta seviyede kalıyor; eşikleri adaptif koşunun ölçümleriyle yeniden ayarlamak bir sonraki ince ayar adımı.
- Tablodaki karşılaştırmalar tek tohumla (42) yapıldı; nihai deneyde birkaç tohumla tekrar gerekir.
