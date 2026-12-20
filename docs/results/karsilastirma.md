# Sabit ve adaptif karşılaştırma (birleşik veri seti, senaryo bazında)

Değişim % = (adaptif − sabit) / sabit. Üretim: `python src/analytics/compare_runs.py --markdown ...`.

Sabit koşu: `birlesik_fixed_20261219T102014Z_54b21172`  
Adaptif koşu: `birlesik_adaptive_20261219T102014Z_7b4fe66f` (başlangıç planlarından sonra 7 plan değişikliği)

| Senaryo | Ölçü | Birim | Sabit | Adaptif | Değişim % |
|---|---|---|---:|---:|---:|
| Normal | Bekleme | s/araç | 20.16 | 16.23 | -19.5 ✓ |
| Normal | Kuyruk | araç | 3.44 | 2.56 | -25.6 ✓ |
| Normal | Seyahat süresi | s/araç | 96.92 | 93.75 | -3.3 ✓ |
| Normal | Zaman kaybı | s/araç | 38.08 | 34.97 | -8.2 ✓ |
| Normal | Throughput | araç/saat | 552.00 | 555.00 | +0.5 |
| Normal | Ortalama hız | m/s | 12.24 | 12.29 | +0.4 |
| Normal | Durma | kez/araç | 0.88 | 1.05 | +19.3 ✗ |
| Normal | CO₂ | g/araç | 301.81 | 300.42 | -0.5 |
| Normal | Toplam CO₂ | kg | 60.36 | 60.08 | -0.5 |
| Yoğun | Bekleme | s/araç | 32.21 | 21.31 | -33.8 ✓ |
| Yoğun | Kuyruk | araç | 8.84 | 5.46 | -38.2 ✓ |
| Yoğun | Seyahat süresi | s/araç | 101.75 | 92.80 | -8.8 ✓ |
| Yoğun | Zaman kaybı | s/araç | 51.74 | 42.82 | -17.2 ✓ |
| Yoğun | Throughput | araç/saat | 969.00 | 963.00 | -0.6 |
| Yoğun | Ortalama hız | m/s | 12.30 | 12.63 | +2.7 ✓ |
| Yoğun | Durma | kez/araç | 1.33 | 1.41 | +6.0 ✗ |
| Yoğun | CO₂ | g/araç | 342.44 | 334.85 | -2.2 ✓ |
| Yoğun | Toplam CO₂ | kg | 113.69 | 111.51 | -1.9 ✓ |
| Bozulma | Bekleme | s/araç | 33.11 | 20.79 | -37.2 ✓ |
| Bozulma | Kuyruk | araç | 10.29 | 5.59 | -45.7 ✓ |
| Bozulma | Seyahat süresi | s/araç | 103.28 | 91.36 | -11.5 ✓ |
| Bozulma | Zaman kaybı | s/araç | 52.75 | 41.08 | -22.1 ✓ |
| Bozulma | Throughput | araç/saat | 981.00 | 1002.00 | +2.1 ✓ |
| Bozulma | Ortalama hız | m/s | 12.22 | 13.08 | +7.0 ✓ |
| Bozulma | Durma | kez/araç | 1.27 | 1.29 | +1.6 ✗ |
| Bozulma | CO₂ | g/araç | 348.46 | 334.07 | -4.1 ✓ |
| Bozulma | Toplam CO₂ | kg | 105.24 | 102.56 | -2.5 ✓ |

Koşu sonunda yolda kalan araç (tamamlanmamış yolculuk): sabit 32 (+0 giriş bekliyor), adaptif 26 (+0 giriş bekliyor)

✓: adaptif daha iyi, ✗: adaptif daha kötü (|değişim| < %1 işaretsiz).
