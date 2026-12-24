# 🏠 Aydeniz Ev Fiyat: Ev Fiyatı Tahmini

Şehir, ilan türü (**satılık / kiralık**) ve evin alanı (m²) girildiğinde **makine öğrenmesi** ile tahmini satış fiyatını veya aylık kirayı TL cinsinden gösteren tek sayfalık web uygulaması.
Uygulama **Docker** imajı olarak paketlenip **Render** bulut platformunda yayınlanmıştır.

**🔗 Canlı adres:** https://aydenizevfiyat.onrender.com

> Ücretsiz sunucu 15 dakika kullanılmazsa uykuya geçer; ilk açılış 50 saniye kadar sürebilir.

---

## Özellikler

- **Satılık / Kiralık** seçimi: satılıkta tahmini piyasa değeri, kiralıkta tahmini **aylık kira**
- **6 şehir:** İstanbul, İzmir, Antalya, Ankara, Bursa, Konya. Seçilen şehre göre m² fiyatı değişir
- Zorunlu tek sayısal girdi: **alan (m²)**. Oda sayısı ve bina yaşı isteğe bağlıdır; boş bırakılırsa makul varsayılanlar kullanılır.
- Aynı evin kira ↔ satış karşılığı ve **amortisman süresi** (satış fiyatı ÷ yıllık kira)
- Yazarken **anlık hesaplama**, kaydırıcı ve hazır **1+1 / 2+1 / 3+1 / 4+1** seçenekleri
- **%90 olası fiyat aralığı** (seçilen şehirdeki hata payından hesaplanır)
- **"Fiyat nasıl oluştu?"** dökümü: her özelliğin fiyata katkısı
- Aynı şehirdeki diğer evlerle karşılaştırma
- Negatif, boş, sayı olmayan ve aşırı uç değerler için Türkçe uyarılar
- Son 5 hesaplama, karanlık mod ve mobil uyumlu tasarım

## Mimari

```mermaid
flowchart LR
    A[Tarayıcı] -- HTTPS --> B[Render<br/>yük dengeleyici]
    B -- "PORT env" --> C[Docker konteyneri]
    subgraph C[Docker konteyneri · python:3.12-slim]
        D[gunicorn<br/>0.0.0.0:$PORT] --> E[Flask app.py]
        E --> F[(model.joblib<br/>Lineer Regresyon)]
    end
    G[GitHub deposu] -- "docker build<br/>(model burada eğitilir)" --> C
```

## Teknolojiler

| Katman | Teknoloji |
|---|---|
| Makine öğrenmesi | Python, scikit-learn (`LinearRegression`), NumPy |
| Web | Flask, HTML/CSS, JavaScript (fetch API) |
| Sunucu | gunicorn (prodüksiyon WSGI sunucusu) |
| Konteyner | Docker (`python:3.12-slim`) |
| Bulut | Render Web Service (Free plan, Frankfurt) |
| Kod deposu | GitHub |

## Proje yapısı

```
ev-fiyat-tahmin/
├── app.py              # Flask uygulaması: sayfa, /api/tahmin, /health
├── train_model.py      # Temsili veri setini üretir, modeli eğitip kaydeder
├── templates/
│   └── index.html      # Arayüz
├── requirements.txt    # Sabit sürümlü bağımlılıklar
├── Dockerfile          # İmaj tarifi (model build sırasında eğitilir)
└── .dockerignore
```

## Model

- **Veri:** 6 şehir × 100 ev = **600 örneklik temsili (sentetik) veri seti**. Her ev için hem satış fiyatı hem aylık kira üretilir. Sabit `seed=42` ile her seferinde aynı veri üretilir.
  - Satış ≈ şehrin m² fiyatı × m² + 150.000 TL × oda − 45.000 TL × bina yaşı + 500.000 TL (±%7 gürültü)
  - Kira ≈ şehrin m² kirası × m² + 1.500 TL × oda − 120 TL × bina yaşı + 2.000 TL (±%7 gürültü)

| Şehir | m² satış (temsili) | m² aylık kira (temsili) |
|---|---|---|
| İstanbul | 62.000 TL | 330 TL |
| İzmir | 50.000 TL | 270 TL |
| Antalya | 47.000 TL | 260 TL |
| Ankara | 36.000 TL | 210 TL |
| Bursa | 33.000 TL | 190 TL |
| Konya | 25.000 TL | 150 TL |

- **İki ayrı model:** satılık fiyat ve aylık kira için birer Lineer Regresyon
- **Özellikler:** her şehir için ayrı alan sütunu (`alan_İstanbul`, `alan_Ankara`, …), `oda_sayisi`, `bina_yasi`. Böylece her şehrin kendi m² katsayısı öğrenilir ve model yine tek bir doğrusal denklem olarak kalır.
- **Değerlendirme:** %80 eğitim (480 örnek) / %20 test (120 örnek)

| Metrik | Satılık | Kiralık |
|---|---|---|
| R² (test) | **0.975** | **0.977** |
| RMSE (test) | **613.288 TL** | **3.075 TL / ay** |

Öğrenilen m² katsayıları (satış): İstanbul ≈ 61.991 TL, Konya ≈ 24.981 TL. Oda başına ≈ +141.401 TL, bina yaşı başına ≈ −45.127 TL.

> ⚠️ Model temsili veriyle eğitilmiştir; sonuçlar gerçek piyasa değeri değildir.

## Yerelde çalıştırma (Docker)

```bash
docker build -t ev-fiyat-tahmin .
docker run --rm -p 8080:8080 ev-fiyat-tahmin
```

Ardından tarayıcıda http://localhost:8080 adresini açın.

Bulut platformunun yaptığı gibi farklı bir port vermek için:

```bash
docker run --rm -e PORT=5050 -p 5050:5050 ev-fiyat-tahmin
```

## Buluta deploy (Render)

1. Render'da **New → Web Service → Public Git Repository** seçin ve bu deponun adresini girin.
2. Language: **Docker**, Branch: `main`, Region: **Frankfurt**, Instance: **Free**
3. Advanced → Health Check Path: `/health`
4. **Deploy Web Service** butonuna tıklayın. Render `Dockerfile` ile imajı kurar, model build sırasında eğitilir ve konteyner Render'ın verdiği `PORT` değerini dinler.

## API

| Uç nokta | Yöntem | Açıklama |
|---|---|---|
| `/` | GET / POST | Web arayüzü (JavaScript kapalıysa form gönderimiyle çalışır) |
| `/api/tahmin` | POST | JSON ile tahmin |
| `/health` | GET | Sağlık kontrolü |

```bash
curl -X POST https://aydenizevfiyat.onrender.com/api/tahmin \
     -H "Content-Type: application/json" -d '{"alan": 120, "sehir": "Ankara", "tur": "kiralik"}'
```
