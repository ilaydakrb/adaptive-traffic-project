# Akış işleme
Kafka üreticisi ve Spark Structured Streaming tüketicisi burada geliştirilecek. Olay alanları mimari belgesindeki şemayla eşleşmeli.

## Kafka üreticisi

Önce servisleri başlat (`docker compose up -d --wait`). Kafka'ya ana makineden `127.0.0.1:9092` ile bağlan; Windows'ta `localhost` önce `::1` adresine çözülebiliyor ve compose bu adresi açmıyor.

```powershell
python src/streaming/topics.py                                  # isteğe bağlı: konular compose'taki topics servisiyle ve üreticiyle de kurulur
python src/streaming/kafka_producer.py --duration 600 --speed 20
python src/streaming/check_consumer.py --run-id <run_id>        # mesaj sayısı, senaryolar, eksik alanlar
```

- Üretici `src/traffic/collect_measurements.py` içindeki ölçüm mantığını kullanır; her 10 s penceresinde şerit başına bir kayıt gönderir (birleşik senaryoda pencere başına 17 mesaj).
- Mesaj değeri JSONL çıktısındaki kaydın aynısıdır, ek olarak `produced_at` alanı taşır: kaydın Kafka üreticisine verildiği UTC duvar saati (`YYYY-MM-DD HH:MM:SS.mmm`). Kafka mesaj zaman damgası da aynı andır. Uçtan uca gecikme bundan hesaplanır.
- Mesaj anahtarı `intersection_id`; aynı kavşağın kayıtları aynı bölümde sırayla kalır.
- `--speed`: duvar saatinin her saniyesine düşen simülasyon saniyesi. `0` SUMO'nun izin verdiği en yüksek hızdır (bu makinede yaklaşık 45x). `--gui` ile SUMO-GUI açılır.
- `check_consumer.py`, gecikmeyi `produced_at` ile mesajın okunduğu an arasındaki fark olarak verir; anlamlı olması için üreticiyle aynı anda çalıştır.
- `traffic.measurements` tablosunda `produced_at` sütunu var (`Nullable`, JSONL'den yüklenen kayıtlarda boş). Daha önce oluşturulmuş bir ClickHouse biriminde `configs/clickhouse/migrations/002-produced-at-and-decisions.sh` çalıştır.
- Spark karar işi: `src/decision/README.md`.
