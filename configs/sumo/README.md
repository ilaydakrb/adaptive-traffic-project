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

## Birleşik veri seti: üç senaryo tek koşuda

Üç senaryo tek bir 3600 saniyelik koşuda art arda akar ve tek bir veri seti üretir:

| Zaman (s) | Senaryo etiketi | Talep kaynağı | Araç |
|---|---|---|---:|
| 0–1200 | `normal` | `normal_600.trips.xml` içinde kalkışı bu aralıktaki araçlar | 200 |
| 1200–2400 | `yogun` | `yogun_1000.rou.xml` içinde kalkışı bu aralıktaki araçlar | 333 |
| 2400–3600 | `bozulma` | `yogun_1000.rou.xml` içinde kalkışı bu aralıktaki araçlar; `1037344617#2_1` ve `_2` şeritleri kapalı | 333 |

- Tanım: `birlesik_3600.json` (aralıklar, kaynak dosyalar, kapanan şeritler).
- Üretici: `python scripts/build_combined_scenario.py`. Bu komut `birlesik_3600.net.xml.gz`, `birlesik_3600.rou.xml` ve `birlesik_3600.add.xml` dosyalarını yeniden üretir; bu üç dosya elle düzenlenmez.
- Sabit kontrol yapılandırması: `birlesik_3600_fixed.sumocfg` (seed 42, 3600 s, teleport kapalı).
- Kalkış zamanları ve rotalar kaynak dosyalardakiyle aynıdır, bu yüzden her bölüm kendi senaryosunun temposunu korur (saatte 600 ve 1000 araç).
- Şerit kapanması ayrı ağ yerine zamanlı uygulanır: `birlesik_3600.add.xml` içindeki `closingLaneReroute` 2400. saniyede başlar.

### Tek ağ

`birlesik_3600.net.xml.gz`, `bozulma_1000.net.xml.gz` üzerine `birlesik_3600.con.xml` bağlantı düzeltmesi uygulanarak netconvert ile üretilir. Bozulma ağı, ana OSM ağına yalnızca açık kalan `_0` şeridinden düz akışı sağlayan bağlantıları ekler. Üç sinyalize kavşağın faz programları ve sinyal bağlantıları `osm.net.xml.gz` ile birebir aynıdır (karşılaştırılarak doğrulandı).

### Kilitlenme düzeltmesi

15 metrelik `230240803#1` kenarında iki akış şerit değiştirmek zorunda kalıyordu: `157215057#0` yönünden gelen araçlar `_0` şeridine girip J1 güneybatı girişi için `_1`'e geçmeli, `230240803#0` yönünden gelen düz akış ise `_1`'e girip `_0`'a geçmelidir. Teleport kapalı olduğu için bu iki akış bazı rastgelelik tohumlarında birbirini kalıcı olarak kilitler. Bu sorun eski senaryolarda da vardır: sabit kontrollü normal senaryo 3, 5 ve 8 tohumlarında bu noktada kilitlenip 90–375 araç yolda kalarak bitiyor. Actuated normal senaryo da 1, 5 ve 8 tohumlarında 200–375 araçla bitiyor (kilitlenme yeri bu koşularda ayrıca incelenmedi). Birleşik koşu da seed 42 ile aynı noktada kilitleniyordu.

`birlesik_3600.con.xml`, `_0` şeridinin de `1037344618#0` yönüne gitmesine izin vererek zorunlu şerit değişimini kaldırır. Düzeltmeden sonra birleşik sabit koşu 1–15 ve 42 tohumlarının hepsinde 27–32 araç yolda kalarak bitti.

### Doğrulama koşusu (sabit kontrol, seed 42)

- 866 aracın tamamı ağa girdi; 3600. saniyede 32 araç hâlâ simülasyondaydı; teleport olmadı.
- Bozulma bölümünde 2 acil duruş uyarısı var. Rotası kapalı `1037344617#2` kenarında biten araçlardan geliyor; aynı uyarılar eski `bozulma_1000_fixed` koşusunda da görülüyor.
- TraCI ölçümü: 360 pencere × 17 şerit = 6120 kayıt, her bölüm 2040 kayıt.

## Üretilen çıktılar

Simülasyon çalıştırıldığında gezi bilgisi, genel istatistik ve şerit ölçüm dosyaları `data/output/` altında üretilir. Bunlar girdi/yapılandırma dosyası değildir; yeniden çalıştırmada tekrar üretilebilir.

- Normal: `normal_600.tripinfos.xml`, `normal_600.stats.xml`
- Yoğun: `yogun_1000_tripinfos.xml`, `yogun_1000_stats.xml`
- Bozulma: `bozulma_1000_tripinfos.xml`, `bozulma_1000_stats.xml`, `bozulma_1000_lanes.xml`

## Sonraki deney aşaması

Sabit zamanlı ve adaptif sinyal kontrolü bu trafik senaryoları üzerinde daha sonraki aşamada karşılaştırılacaktır. Karşılaştırmada her kontrol yaklaşımı aynı senaryonun aynı talebini ve ağını kullanmalıdır. Proje yönergesindeki tekrar sayısı, başlangıç koşulları ve ortalama sonuç raporlama gereklilikleri deney/değerlendirme aşamasında uygulanmalıdır.
