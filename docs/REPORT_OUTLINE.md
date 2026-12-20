# Gerçek Yol Ağında Trafik Simülasyonu — Tamamlanan Çalışmalar

> **Final raporu (Word):** `docs/Final_Proje_Raporu.docx`. Bu dosya raporun Markdown özetidir; şekiller `docs/results/sekiller/`, verileri `docs/results/veri/`.

> **Proje raporu (güncel, 19 Aralık 2026):** Ağ, senaryolar, sabit sinyal yapılandırması ve ölçüm (bölüm 1–5), birleşik veri seti ve veri hattı (bölüm 6–7), adaptif kontrol (bölüm 8) ve sabit/adaptif karşılaştırma sonuçları (bölüm 9). Bölüm 5'teki pilot ilk ölçüm denemesidir; nihai sonuçlar bölüm 9'dadır.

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

## 6. Birleşik veri seti

Karşılaştırma tek bir 3600 s'lik veri setiyle (`birlesik_3600`) yapılır: 0–1200 s normal, 1200–2400 s yoğun, 2400–3600 s bozulma (yoğun talep, `1037344617#2` kenarında iki şerit kapalı). Böylece senaryo geçişleri aynı zaman ekseninde görülür, sabit ve adaptif koşu aynı ağ, talep ve tohumla (42) çalışır. Ayrıntılar: `docs/EXPERIMENTS.md`, `configs/sumo/birlesik_3600.json`.

## 7. Veri hattı

SUMO'yu süren Python üreticisi (`src/streaming/kafka_producer.py`) her 10 s'lik pencerede 17 giriş şeridinin ölçümünü Kafka `traffic.measurements` konusuna yazar. Spark Structured Streaming işi (`src/decision/threshold_decision_job.py`) ölçümleri okur, ClickHouse'a yazar, eşik kararını verir ve plan değişikliklerini Kafka `traffic.decisions` konusuna ve ClickHouse'a yazar. Üretici aynı koşunun kararlarını okuyup TraCI ile ışıklara uygular (kapalı döngü). Grafana panosu (`dashboards/trafik-demo.json`) ClickHouse'tan canlı okur. Gerçek akışta ölçümün üreticiden çıkıp ClickHouse'a yazılması arasındaki uçtan uca gecikme panoda izlenir.

## 8. Adaptif kontrol yöntemi

- **Gösterge:** kavşaktaki ortalama duran araç sayısı, `Σ window_halted_vehicle_seconds / 10`; bir döngü (9 pencere, 90 s) üzerinden hareketli ortalama.
- **Seviyeler ve planlar:** düşük / orta / yüksek. Döngüler J1 için 54/66/80 s, J2 ve J3 için 44/54/66 s; yeşil süre faz grupları arasında sabit koşudaki bekleme oranına göre dağıtılır, sarılar 6 s, yeşil 10–60 s arasında (`configs/decision/threshold_plans.json`).
- **Kararlılık:** her seviye sınırında iki eşik (histerezis), değişim için 9 ardışık pencere (90 s) onayı, iki değişiklik arasında en az 120 s; her karar bir seviye değiştirir.
- **Uygulama:** yeni plan çalışan yeşili kesmeden, ışık faz 0'a döndüğünde (döngü başı) uygulanır; SUMO'daki faz sırası ve sarılar korunur (`src/control/plan_controller.py`). Fazların gerçekte çalıştığı süreler planla karşılaştırılarak denetlenir.
- **İnce ayar:** eşikler önce sabit programın ölçümleriyle seçildi, sonra kapalı döngüde hızlı simülasyonla (`src/control/simulate_closed_loop.py`) ayarlandı. Ayarla plan değişiklikleri yaklaşık yarıya indi ve J2'deki düşük/orta salınımı giderildi. Yüksek plan yalnızca J1'de en yoğun anda kullanılıyor; daha sık kullanılmasını sağlayan ayarlar beklemeyi artırdı, çünkü ağ doygun değil ve uzun döngü kırmızıda bekleyen araçları çoğaltıyor. Gerekçeler ve denenen ayarlar: `src/decision/README.md`.

## 9. Sabit ve adaptif karşılaştırma

| Ölçü | Normal | Yoğun | Bozulma |
|---|---:|---:|---:|
| Bekleme (s/araç) | 20,2 → 16,2 (**−19,5 %**) | 32,2 → 21,3 (**−33,8 %**) | 33,1 → 20,8 (**−37,2 %**) |
| Kuyruk (duran araç, 3 kavşak) | 3,44 → 2,56 (−25,6 %) | 8,84 → 5,46 (−38,2 %) | 10,29 → 5,59 (−45,7 %) |
| Seyahat süresi (s/araç) | 96,9 → 93,8 (−3,3 %) | 101,8 → 92,8 (−8,8 %) | 103,3 → 91,4 (−11,5 %) |
| Throughput (araç/saat) | 552 → 555 (+0,5 %) | 969 → 963 (−0,6 %) | 981 → 1002 (+2,1 %) |
| Ortalama hız (m/s) | 12,24 → 12,29 (+0,4 %) | 12,30 → 12,63 (+2,7 %) | 12,22 → 13,08 (+7,0 %) |
| Durma (kez/araç) | 0,88 → 1,05 (+19,3 %) | 1,33 → 1,41 (+6,0 %) | 1,27 → 1,29 (+1,6 %) |
| CO₂ (g/araç) | 301,8 → 300,4 (−0,5 %) | 342,4 → 334,9 (−2,2 %) | 348,5 → 334,1 (−4,1 %) |

Değerler "sabit → adaptif (değişim)" biçimindedir. Koşular: sabit `birlesik_fixed_20261219T102014Z_54b21172`, adaptif `birlesik_adaptive_20261219T102014Z_7b4fe66f`.

- Adaptif kontrol üç senaryoda da bekleme, kuyruk, seyahat süresi ve CO₂'yi azaltıyor; kazanç trafik arttıkça büyüyor (bekleme normalde %20, bozulmada %37 azalıyor).
- Throughput neredeyse aynı: ağ doygun değil, geçen araç sayısını kontrol yöntemi değil talep belirliyor. Koşu sonunda yolda kalan araç sabitte 32, adaptifte 26.
- Durma sayısı arttı: adaptif planların döngüsü daha kısa (44–66 s, sabitte 90 s), araçlar daha sık kırmızıya denk geliyor ama her seferinde daha kısa bekliyor. Normal trafikte bu artış en belirgin (%19).
- Adaptif koşuda başlangıç planları dışında 7 plan değişikliği oldu (J1 3, J2 3, J3 1); yüksek plan yalnızca J1'de bozulmanın son dakikalarında seçildi. Faz süresi denetiminde 971 fazın hepsi planın verdiği sürede çalıştı.
- Sınır: tek tohum (42) ve sentetik talep. Ek denemeler bu ayarlarda bekleme farkının ±2–3 s oynadığını gösterdi; yön değişmiyor ama küçük farklar (örneğin CO₂ normalde −%0,5) anlamlı sayılmamalı. Kazancın önemli bölümü kısa döngü ve talebe göre yeşil dağılımından geliyor; seviye değiştirmeden hep "orta" planda kalmak da benzer bekleme veriyor (`src/decision/README.md`).

Tablonun tamamı (toplam CO₂, zaman kaybı dahil): `docs/results/karsilastirma.md`. Grafana panosunda "Yolculuk ölçüleri" tablosu aynı değerleri gösterir.

## 10. Yazılım ve çalışma ortamı

Depoda Docker Compose servis tanımları ve sabitlenmiş imaj etiketleri bulunmaktadır:

| Bileşen | Depodaki imaj etiketi |
|---|---|
| Apache Kafka | `apache/kafka:4.4.0` |
| Apache Spark | `apache/spark:4.3.0-python3` |
| ClickHouse | `clickhouse:26.10.11.12-jammy` |
| Grafana | `grafana/grafana:12.4.16` |

SUMO ağ ve yapılandırmaları SUMO 1.28.0 ile üretilmiştir. Ölçüm betiği Python standart kütüphanesini ve SUMO dağıtımından gelen TraCI modülünü kullanır.

## 11. Kaynaklar ve atıflar

- OpenStreetMap katkıcıları ve lisans bilgisi: <https://www.openstreetmap.org/copyright>
- Eclipse SUMO dokümantasyonu: <https://sumo.dlr.de/docs/>
- SUMO TraCI dokümantasyonu: <https://sumo.dlr.de/docs/TraCI/>
- Apache Kafka dokümantasyonu: <https://kafka.apache.org/documentation/>
- Apache Spark Structured Streaming: <https://spark.apache.org/docs/latest/streaming/index.html>
- ClickHouse dokümantasyonu: <https://clickhouse.com/docs/>
- Grafana dokümantasyonu: <https://grafana.com/docs/grafana/latest/>
