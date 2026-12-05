# Deney Protokolü

| Kod | Senaryo | Tanım |
|---|---|---|
| normal | Normal trafik | Kavşak kapasitesinin altında, dengeli akış |
| high | Yüksek yoğunluk | Kapasiteye yaklaşan araç akışı |
| disruption | Trafik bozulması | Örneğin şerit kapanması veya akışın engellenmesi |

Araç sayıları ve giriş dağılımları SUMO yapılandırmalarında tutulur; stratejiler arasında değiştirilmez.

## Stratejiler
- fixed: SUMO'da tanımlı sabit faz süreleri.
- adaptive: TraCI ölçümlerine göre yeşil süreyi eşiklerle ayarlar; minimum/azami süreler ve sarı/all-red geçişleri korunur.

## Karşılaştırma
Her senaryo-strateji koşusunda aynı ağ, talep, simülasyon süresi ve rastgelelik tohumu kullanılır. Her koşu benzersiz run_id alır. Ortalama bekleme, kuyruk uzunluğu ve seyahat süresi raporlanır; tekrar sayısı ve süre belirtilir.

| Senaryo | Strateji | Tekrar | Ortalama bekleme (s) | Ortalama kuyruk | Ortalama seyahat (s) |
|---|---|---:|---:|---:|---:|
