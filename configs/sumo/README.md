# SUMO yapılandırmaları

Ağ, araç rotaları, trafik ışıkları ve senaryolar burada tutulur. Projenin hedefi en az üç bağlantılı sinyalize kavşaktır.

## OSM Web Wizard ağı

- Bölge: Baraj Yolu, Esenşehir, Ümraniye, İstanbul
- Oluşturulma: 5 Aralık 2026
- Ana yapılandırma: `osm.sumocfg`
- Doğrulama: ağ dosyasında 3 sinyalize kavşak ve 3 sinyal denetleyicisi bulundu; üçü de aynı bağlı yol ağında.
- Kaynak alan sınırları (lon/lat): 29.1724219, 41.0064668, 29.1801703, 41.0080165.

- Çalıştırma kontrolü: SUMO 1.28.0 ile 3600 saniyelik simülasyon tamamlandı; 203 araç ağa girdi, bitiş anında 3 araç hâlâ yoldaydı. Bu, zaman sınırında simülasyonun beklenen davranışıdır.


## Normal trafik senaryosu

- Senaryo yapılandırması: `normal_600.sumocfg`.
- Araç talebi: `normal_600.trips.xml`; 600 sentetik araç 3600 saniyeye dağıtılmıştır.
- Mevcut 203 araçlık OSM Wizard akışı korunmuştur; ek araçlar aynı başlangıç/hedef dağılımından türetilip saate dengeli yayılmıştır.
- SUMO 1.28.0 doğrulaması: 600 araç ağa girdi; 3600. saniyede 13 araç hâlâ simülasyondaydı. Bir araç yanlış şerit nedeniyle teleport edildi; bu uyarı rota uygunluğu değerlendirmesinde izlenecek.
- Bu, gerçek trafik sayımı değil, görsel olarak onaylanan sentetik normal trafik başlangıç senaryosudur.


## Yoğun trafik denemesi (ön inceleme)

- Yapılandırma: `heavy_900.sumocfg`; talep: `heavy_900.trips.xml`.
- Normal senaryo ile aynı ağ, SUMO varsayılan actuated ışıkları, araç türü ve 3600 saniyelik süre kullanılır.
- Toplam 900 araçtır: normal senaryodaki 600 araç + 300 ek araç. Ek araçlar 1200–2400 saniye aralığında üç adet iki şeritli ana giriş kolundan dengeli eklenmiştir.
- SUMO 1.28.0 kontrolünde 900 araç ağa girmiştir. Bir sert fren ve bir yanlış şerit kaynaklı teleport uyarısı oluşmuştur; bu senaryo henüz nihai yoğun senaryo olarak onaylanmamıştır.
- Talep sentetiktir; performans ölçümleri alındıktan ve görsel olarak incelendikten sonra araç sayısı/dağılımı ayarlanabilir.
