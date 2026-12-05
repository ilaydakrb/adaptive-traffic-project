# Ekip ve Git Çalışma Akışı

1. İki kişi aynı GitHub deposunun güncel main dalını kullanır.
2. İşe başlamadan önce güncel değişiklikler alınır; mümkünse her iş ayrı dalda yapılır.
3. Küçük değişiklikler commit edilip GitHub'a gönderilir.
4. main dalına almadan önce diğer ekip üyesi inceler.
5. Aynı dosyada çakışma varsa dosyayı ezmeden önce değişiklikler karşılaştırılır.
6. .env, büyük ham veri, simülasyon çıktısı ve önbellek Git'e eklenmez.
7. Özel depoya arkadaş ancak daveti kabul ettikten sonra erişir.

İlk ortak kontrol: her iki bilgisayarda aynı compose.yaml olsun; Docker servis imajlarını her makine kendi indirir.
