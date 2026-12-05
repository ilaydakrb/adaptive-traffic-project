# Proje Planı

## Amaç
SUMO'da en az üç sinyalize kavşaklı bir ağ kurmak; sabit zamanlı kontrolü, trafik yoğunluğuna göre sinyal sürelerini uyarlayan yöntemle karşılaştırmak. Simülasyon ölçümleri Kafka ve Spark ile taşınacak, ClickHouse'a kaydedilecek ve Grafana'da gösterilecek.

## Teslim kapsamı
- En az üç bağlı sinyalize kavşak içeren tekrarlanabilir SUMO ağı.
- Normal trafik, yüksek yoğunluk ve trafik bozulması olmak üzere üç senaryo.
- Sabit zamanlı ve adaptif sinyal stratejileri.
- SUMO → Kafka → Spark → ClickHouse veri hattı.
- Sonuçları karşılaştıran Grafana panoları.
- Windows'ta kurulum, çalıştırma, tekrar üretme ve sonuçları açıklama belgeleri.

## Aşamalar ve tamamlanma ölçütleri
1. Ortam: Compose sürümleri sabit; yapılandırma geçerli.
2. SUMO ağı: En az üç sinyalize kavşak ve geçerli araç rotaları; simülasyon tamamlanıyor.
3. Temel ölçüm: Sabit zamanlı yöntem üç senaryoda çalışıyor; bekleme, kuyruk, seyahat süresi kaydediliyor.
4. Adaptif kontrol: TraCI faz kararları uyguluyor; minimum/azami yeşil ve güvenli faz geçişleri korunuyor.
5. Akış: Ölçümler Kafka'ya, Spark üzerinden ClickHouse'a gidiyor.
6. Gösterim: Grafana senaryo ve strateji sonuçlarını gösteriyor.
7. Karşılaştırma: Her yöntem aynı ağ/talep/tohumla çalıştırılıyor ve sonuçlar özetleniyor.
8. Teslim: Yöntem, deney ayarları, sonuçlar, sınırlamalar, kullanım kılavuzu ve rapor/sunum tamamlanıyor.

## İlkeler
- Önce küçük, çalışan uçtan uca örnek; sonra kapsamı büyüt.
- Karşılaştırmada ağ, talep, süre ve rastgelelik tohumu aynı olsun.
- Gizli değerler yerel .env dosyasında tutulsun.
- Her anlamlı parça Git ile kaydedilsin.
- 8 GB RAM için Compose kaynak sınırları korunsun.

## Açık kararlar
OSM ağı mı kontrollü küçük ağ mı; adaptif eşikler ve yeşil süre sınırları; nihai metrik/tekrar sayısı; rapor ve sunum biçimi.
