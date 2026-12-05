# SUMO yapılandırmaları

Ağ, araç rotaları, trafik ışıkları ve senaryolar burada tutulur. Projenin hedefi en az üç bağlantılı sinyalize kavşaktır.

## OSM Web Wizard ağı

- Bölge: Baraj Yolu, Esenşehir, Ümraniye, İstanbul
- Oluşturulma: 5 Aralık 2026
- Ana yapılandırma: `osm.sumocfg`
- Doğrulama: ağ dosyasında 3 sinyalize kavşak ve 3 sinyal denetleyicisi bulundu; üçü de aynı bağlı yol ağında.
- Kaynak alan sınırları (lon/lat): 29.1724219, 41.0064668, 29.1801703, 41.0080165.

- Çalıştırma kontrolü: SUMO 1.28.0 ile 3600 saniyelik simülasyon tamamlandı; 203 araç ağa girdi, bitiş anında 3 araç hâlâ yoldaydı. Bu, zaman sınırında simülasyonun beklenen davranışıdır.
