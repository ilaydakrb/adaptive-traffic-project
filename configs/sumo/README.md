# SUMO yapılandırmaları

Bu klasörde SUMO yol ağı, araç talepleri ve senaryo yapılandırmaları bulunur. Proje ağı İstanbul, Ümraniye, Esenşehir'deki Baraj Yolu çevresinden OSM Web Wizard ile oluşturulmuştur.

## Yol ağı

- Ana OSM ağı: `osm.net.xml.gz`
- Ana yapılandırma: `osm.sumocfg`
- Bölge: Baraj Yolu, Esenşehir, Ümraniye, İstanbul
- Ağda aynı bağlı yol sistemi üzerinde 3 sinyalize kavşak ve 3 sinyal denetleyicisi bulunur.
- Kaynak alan sınırları (lon/lat): 29.1724219, 41.0064668, 29.1801703, 41.0080165.

## Ortak senaryo ayarları

- Trafik talepleri sentetiktir; gerçek trafik sayımı olarak değerlendirilmemelidir.
- Normal, yoğun ve bozulma yapılandırmalarının simülasyon bitiş sınırı 3600 saniyedir.
- `time-to-teleport` değeri `-1` olarak ayarlanmıştır; araçlar teleport edilerek kuyruktan çıkarılmaz.
- 3600. saniyede henüz varış yapmamış araçlar simülasyonun sonunda yolda kalabilir. Sonuç raporunda bitişte kalan araç sayısı da dikkate alınmalıdır.

## Normal trafik

- Yapılandırma: `normal_600.sumocfg`
- Araç talebi: `normal_600.trips.xml`
- Talep: 600 araç, simülasyon süresine dengeli biçimde dağıtılmıştır.
- Son doğrulama: 600 araç ağa girdi; 3600. saniyede 14 araç hâlâ simülasyondaydı, teleport olmadı.
- Bu senaryo, görsel olarak onaylanan sentetik normal trafik başlangıç senaryosudur.

## Yoğun trafik

- Yapılandırma: `yogun_1000.sumocfg`
- Araç talebi: `yogun_1000.rou.xml`
- Talep: 1000 araç, 0–3600 saniyelik simülasyon aralığına dağıtılmıştır. Son aracın kalkışı yaklaşık 3596. saniyedir.
- Son kayıtlı doğrulama: 1000 araç ağa girdi; 3600. saniyede 21 araç hâlâ simülasyondaydı, teleport olmadı.
- Bu senaryo, bozulma senaryosunda da kullanılan yoğun trafik talebidir.

## Bozulma: yoğun trafik altında şerit kapanması

- Yapılandırma: `bozulma_1000.sumocfg`
- Araç talebi: `yogun_1000.rou.xml` (yoğun senaryoyla aynı 1000 araçlık talep)
- Senaryoya özel ağ: `bozulma_1000.net.xml.gz`
- Bozulma ayarı: `bozulma_1000.add.xml`
- 600. saniyeden 3600. saniyeye kadar `1037344617#2` kenarındaki `1037344617#2_1` ve `1037344617#2_2` şeritleri kapatılır; `_0` şeridi açık kalır.
- Açık şeritten düz akışın sürdürülebilmesi için bozulma ağı kopyasında ilgili kavşak bağlantıları düzenlenmiştir. Fiziksel OSM yol ağı ve 3 sinyalize kavşak korunur; bu bağlantı düzenlemesi bozulma senaryosunun şerit birleşmesi varsayımının parçasıdır.
- Son doğrulama: 1000 araç ağa girdi; 3600. saniyede 27 araç hâlâ simülasyondaydı, teleport olmadı.
- Bu senaryo SUMO'da görsel olarak incelenip onaylanmıştır.

## Üretilen çıktılar

Simülasyon çalıştırıldığında gezi bilgisi, genel istatistik ve şerit ölçüm dosyaları `data/output/` altında üretilir. Bunlar girdi/yapılandırma dosyası değildir; yeniden çalıştırmada tekrar üretilebilir.

- Normal: `normal_600.tripinfos.xml`, `normal_600.stats.xml`
- Yoğun: `yogun_1000_tripinfos.xml`, `yogun_1000_stats.xml`
- Bozulma: `bozulma_1000_tripinfos.xml`, `bozulma_1000_stats.xml`, `bozulma_1000_lanes.xml`

## Sonraki deney aşaması

Sabit zamanlı ve adaptif sinyal kontrolü bu trafik senaryoları üzerinde daha sonraki aşamada karşılaştırılacaktır. Karşılaştırmada her kontrol yaklaşımı aynı senaryonun aynı talebini ve ağını kullanmalıdır. Proje yönergesindeki tekrar sayısı, başlangıç koşulları ve ortalama sonuç raporlama gereklilikleri deney/değerlendirme aşamasında uygulanmalıdır.
