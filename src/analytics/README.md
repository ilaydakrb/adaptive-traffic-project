# Analiz

Sabit ve adaptif koşuların karşılaştırması.

- `run_metrics.py`: bir koşunun senaryo başına ölçüleri (SUMO tripinfo'dan bekleme, seyahat süresi, zaman kaybı, durma, hız, CO₂; varışlardan throughput; 10 s ölçümlerden kuyruk). `src/streaming/kafka_producer.py` koşu sonunda bunu `data/output/<run_id>_summary.json` dosyasına ve ClickHouse `traffic.run_summary` tablosuna yazar.
- `compare_runs.py`: iki özeti yan yana koyar, sabite göre yüzde değişimi hesaplar; `--markdown` ile dosyaya yazar, `--load` ile özetleri ClickHouse'a yükler (Grafana "Yolculuk ölçüleri" tablosu).

```powershell
python src/analytics/compare_runs.py --markdown docs/results/karsilastirma.md
```

Güncel sonuç: `docs/results/karsilastirma.md`. Koşu çıktıları (`data/`) Git'e eklenmez.
