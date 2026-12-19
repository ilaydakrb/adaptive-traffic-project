# Sinyal kontrolü

Spark karar işinin (`src/decision`) seçtiği planları TraCI ile SUMO ışıklarına uygulayan kontrolcü: `plan_controller.py`. Kapalı döngü: SUMO → Kafka `traffic.measurements` → Spark → Kafka `traffic.decisions` → SUMO.

## Çalıştırma

```powershell
docker compose up -d --wait
python src/streaming/topics.py
docker compose exec spark spark-submit --master "local[2]" /opt/project/src/decision/threshold_decision_job.py --trigger-seconds 1
# ikinci terminalde:
python src/streaming/kafka_producer.py --strategy adaptive --duration 3600 --speed 5   # kapalı döngü
python src/streaming/kafka_producer.py --strategy fixed    --duration 3600 --speed 0   # karşılaştırma tabanı
```

Kontrolcü ayrı bir süreç değil; SUMO'yu süren üreticinin (`kafka_producer.py`) içinde çalışır, çünkü TraCI bağlantısı orada. Aynı ağ, talep ve tohum (42) iki stratejide de kullanılır; `--strategy fixed` kararları hiç okumaz.

## Plan nasıl uygulanır

- Üretici her 10 s'lik pencereyi gönderdikten sonra `traffic.decisions`'tan yalnızca kendi `run_id`'sinin kararlarını okur (koşu başlarken topic'in sonundan başlar).
- Gelen plan hemen uygulanmaz; ışık faz 0'a döndüğünde (döngü sınırı) devreye girer. Çalışan yeşil kesilmez, sarı faz atlanmaz. Bekleyen birden çok karar varsa en sonuncusu geçerlidir.
- SUMO'daki `fixed` programı ve faz durumları (`GGrr…`) aynen kalır; kontrolcü her fazın başında o fazın süresini aktif plandan ayarlar (`traci.trafficlight.setPhaseDuration`). Sarılar planlarda 6 s.
- Her ölçüm kaydının `signal_plan` alanı, pencere sonunda ışığın çalıştırdığı planı taşır (`fixed` veya `J1_yuksek` gibi bir `plan_id`); ClickHouse `traffic.measurements.signal_plan`.
- Koşu sonunda `data/output/<run_id>_summary.json`: uygulanan plan değişiklikleri, faz süresi denetimi (her fazın gerçekte çalıştığı süre ile planın verdiği süre) ve kalkış senaryosuna göre yolculuk ortalamaları (seyahat süresi, bekleme, zaman kaybı, durma, hız).

## Gecikme

Karar, ölçüm penceresinden sonra Spark mikro-yığınıyla (1 s tetik) gelir. `--speed 5` ile bu duvar saatinde 2–6 s, simülasyonda 10–30 s eder; buna döngü sınırını bekleme (en çok bir döngü) eklenir. Hız arttıkça simülasyon saniyesi cinsinden gecikme büyür; kapalı döngü koşularında hızı 5 veya altında tut.
