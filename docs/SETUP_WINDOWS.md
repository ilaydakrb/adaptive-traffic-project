# Windows Kurulum ve Çalıştırma

## Bilgisayara kurulanlar
1. Git/GitHub erişimi: depoyu ve değişiklikleri paylaşmak için.
2. Docker Desktop ve WSL 2: servis konteynerleri için.
3. SUMO: Windows üzerindeki trafik simülasyonu için.
4. Python ve SUMO tools içindeki TraCI: kontrolcü Windows'ta çalıştırılacaksa. Kontrolcü Docker'a taşınırsa ayrıca kurulum ihtiyacı yeniden değerlendirilir.
5. VS Code isteğe bağlı düzenleyicidir.

Kafka, Spark, ClickHouse ve Grafana Windows'a ayrı uygulamalar olarak kurulmaz. Compose içindeki imaj etiketleri Docker tarafından indirilir.

## Sabit servis etiketleri
| Servis | İmaj |
|---|---|
| Kafka | apache/kafka:4.4.0 |
| Spark | apache/spark:4.3.0-python3 (+ Kafka bağlayıcısı, `docker/spark/Dockerfile`; yerel etiket `adaptive-traffic/spark:4.3.0-kafka`) |
| ClickHouse | clickhouse:26.10.11.12-jammy |
| Grafana | grafana/grafana:12.4.16 |

Bunlar uyumluluk denemesinde birlikte kullanılan etiketlerdir. Teknik uyumsuzluk çıkmadıkça korunur. Değişiklik gerekirse neden ve yeniden doğrulama kaydedilir.

## İlk yerel ayar
1. .env.example dosyasını .env adıyla kopyala.
2. .env içindeki ClickHouse ve Grafana parolalarını değiştir.
3. .env dosyasını Git'e ekleme; .gitignore bunu dışarıda tutar.

## Çalıştırma
PowerShell'i depo kökünde aç:
    pip install -r requirements.txt
    docker compose up -d --build --wait
    docker compose ps

Bu tek komut Kafka'yı, konuları, ClickHouse'u, Spark karar işini ve Grafana'yı başlatır. Grafana: http://127.0.0.1:3000
SUMO koşuları ve sonuçların üretimi: depo kökündeki README.md ("Koşuları çalıştırma").
Kapatma: docker compose down
Bu komut verileri tutar. docker compose down -v kalıcı ClickHouse/Grafana verilerini siler.
