# Gerçek Yol Ağında Trafik Simülasyonu — Tamamlanan Çalışmalar

> **Ara rapor:** Bu belge şimdiye kadar tamamlanmış ağ, senaryo, sabit sinyal yapılandırması ve kısa TraCI ölçüm pilotunu kaydeder. Karşılaştırmalı deney sonucu veya ölçülmemiş performans iddiası içermez.

## 1. Proje bağlamı

Çalışmada gerçek bir yol geometrisi SUMO’ya aktarılmış, bu ağ üzerinde sentetik trafik senaryoları ve sabit zamanlı sinyal yapılandırmaları hazırlanmıştır. Ayrıca normal sabit trafik üzerinde TraCI ile ölçüm toplayan kısa bir pilot çalıştırılmıştır.

## 2. Gerçek konum ve yol ağı

- **Konum:** Baraj Yolu çevresi, Esenşehir, Ümraniye, İstanbul.
- **Harita/veri kaynağı:** OpenStreetMap verisi, SUMO OSM Web Wizard ile SUMO ağına dönüştürülmüştür.
- **Kaynak alan sınırları (boylam/enlem):** 29.1724219, 41.0064668, 29.1801703, 41.0080165.
- **Ağ:** Aynı bağlı sistemde üç sinyalize kavşak ve üç sinyal denetleyicisi bulunur.
- **Ana ağ dosyası:** `configs/sumo/osm.net.xml.gz`.
- **Bozulma senaryosuna özel ağ:** `configs/sumo/bozulma_1000.net.xml.gz`.

Harita verisinin kaynağı OpenStreetMap’tir. OSM verisi ODbL kapsamında dağıtılır; kaynak ve lisans bağlantıları raporun kaynakça bölümünde verilmiştir.

## 3. Hazırlanan sentetik trafik senaryoları

Gerçek trafik sayımı kullanılmamış; SUMO araç talepleri sentetik olarak hazırlanmıştır. Bu talepler gerçek trafik sayımı gibi yorumlanmamalıdır.

| Senaryo | Araç talebi ve uygulanan koşul | SUMO dosyaları |
|---|---|---|
| Normal | 600 araç; talep 0–3600 saniyeye dengeli dağıtılmıştır. | `normal_600.trips.xml`, `normal_600.sumocfg` |
| Yoğun | 1000 araç; talep 0–3600 saniyeye dağıtılmıştır. | `yogun_1000.rou.xml`, `yogun_1000.sumocfg` |
| Bozulma | Yoğun senaryonun 1000 araçlık talebi kullanılır. 600–3600 saniye arasında `1037344617#2` kenarındaki `_1` ve `_2` şeritleri kapalı, `_0` şeridi açık kalır. | `bozulma_1000.net.xml.gz`, `bozulma_1000.add.xml`, `bozulma_1000.sumocfg` |

Üç senaryonun simülasyon bitiş sınırı 3600 saniyedir. `time-to-teleport = -1` ayarıyla teleport kapatılmıştır. Bu nedenle simülasyon sonunda hâlâ yolda bulunan araçlar teleport edilerek sonuçlardan çıkarılmaz.

## 4. Sabit zamanlı sinyal yapılandırması

Üç kavşağın statik faz programları `configs/sumo/fixed_tls.add.xml` dosyasında tanımlanmıştır. Senaryolar için şu sabit kontrol yapılandırmaları hazırlanmıştır:

- `configs/sumo/normal_600_fixed.sumocfg`
- `configs/sumo/yogun_1000_fixed.sumocfg`
- `configs/sumo/bozulma_1000_fixed.sumocfg`

Bu bölüm yapılandırmaların hazırlandığını kaydeder; tamamlanmış sabit/adaptif performans karşılaştırması sonucu içermez.

## 5. TraCI ölçüm pilotu

Normal sabit trafik için Python/TraCI tabanlı ölçüm betiği ve doğrulanmış yaklaşım eşlemesi oluşturulmuştur:

- `src/traffic/collect_measurements.py`
- `src/traffic/approaches.json`

Yerel pilot çalıştırma raporuna göre simülasyon 180 saniye sürmüş; üç kavşaktaki 17 giriş şeridinden 10 saniyelik aralıklarla 306 JSONL kaydı üretilmiştir. Bu, 18 ölçüm penceresine karşılık gelir. Pilot raporunda 27 kavşak bağlantısı geçişi ve 17 durma olayı kaydedilmiştir. Betik sabit ışık programını yalnızca okumuş, ışıkları değiştirmemiştir.

Kaydedilen alanlar arasında senaryo ve çalıştırma kimliği, simülasyon zamanı, kavşak/yaklaşım/şerit kimlikleri, geçen araç sayısı, kuyruk, hız, doluluk, durma sayısı ve etkin sinyal fazı bulunur. Ölçüm çıktısı `data/output/` altında JSONL olarak üretilir; bu tekrar üretilebilir çıktı Git’e eklenmez.

Ölçüm sınırları:

- Kuyruk ölçümü tanımlanan yaklaşım bölümünü kapsar; kuyruk bu bölümün dışına taşarsa dışarıdaki araçlar sayılmaz.
- Durma sayısı bir saniyelik hız örneklerinden çıkarılır; bir saniyeden kısa duruşlar kaçabilir.
- Geçiş sayısı kavşak/yaklaşım geçişlerini sayar. Aynı araç farklı kavşaklardan geçerken birden fazla kez sayılabilir; bu sayı benzersiz araç toplamı değildir.
- Pilot 180 simülasyon saniyesidir; 3600 saniyelik nihai deney sonucu olarak değerlendirilmez.

## 6. Yazılım ve çalışma ortamı

Depoda Docker Compose servis tanımları ve sabitlenmiş imaj etiketleri bulunmaktadır:

| Bileşen | Depodaki imaj etiketi |
|---|---|
| Apache Kafka | `apache/kafka:4.4.0` |
| Apache Spark | `apache/spark:4.3.0-python3` |
| ClickHouse | `clickhouse:26.10.11.12-jammy` |
| Grafana | `grafana/grafana:12.4.16` |

SUMO ağ ve yapılandırmaları SUMO 1.28.0 ile üretilmiştir. Ölçüm betiği Python standart kütüphanesini ve SUMO dağıtımından gelen TraCI modülünü kullanır.

## 7. Kaynaklar ve atıflar

- OpenStreetMap katkıcıları ve lisans bilgisi: <https://www.openstreetmap.org/copyright>
- Eclipse SUMO dokümantasyonu: <https://sumo.dlr.de/docs/>
- SUMO TraCI dokümantasyonu: <https://sumo.dlr.de/docs/TraCI/>
- Apache Kafka dokümantasyonu: <https://kafka.apache.org/documentation/>
- Apache Spark Structured Streaming: <https://spark.apache.org/docs/latest/streaming/index.html>
- ClickHouse dokümantasyonu: <https://clickhouse.com/docs/>
- Grafana dokümantasyonu: <https://grafana.com/docs/grafana/latest/>
