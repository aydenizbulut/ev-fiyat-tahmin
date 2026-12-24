# 🏠 Aydeniz Ev Fiyat: Ev Fiyatı Tahmini

Evin alanı (m²) girildiğinde **makine öğrenmesi** ile tahmini fiyatı TL cinsinden gösteren tek sayfalık web uygulaması.
Uygulama **Docker** imajı olarak paketlenip **Render** bulut platformunda yayınlanmıştır.

**🔗 Canlı adres:** https://ev-fiyat-tahmin-s1d6.onrender.com

> Ücretsiz sunucu 15 dakika kullanılmazsa uykuya geçer; ilk açılış 50 saniye kadar sürebilir.

---

## Özellikler

- Zorunlu tek girdi: **alan (m²)**. Oda sayısı ve bina yaşı isteğe bağlıdır; boş bırakılırsa makul varsayılanlar kullanılır.
- Yazarken **anlık hesaplama**, kaydırıcı ve hazır **1+1 / 2+1 / 3+1 / 4+1** seçenekleri
- **%90 olası fiyat aralığı** (modelin hata payından hesaplanır)
- **"Fiyat nasıl oluştu?"** dökümü: her özelliğin fiyata katkısı
- Veri setindeki diğer evlerle karşılaştırma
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

- **Veri:** Türkiye konut piyasasına kabaca benzeyen **300 örneklik temsili (sentetik) veri seti**. Sabit `seed=42` ile her seferinde aynı veri üretilir.
  Fiyat ≈ 40.000 TL × m² + 150.000 TL × oda − 45.000 TL × bina yaşı + 500.000 TL + rastgele gürültü
- **Özellikler:** `alan_m2`, `oda_sayisi`, `bina_yasi`
- **Algoritma:** Lineer Regresyon (en küçük kareler yöntemi)
- **Değerlendirme:** %80 eğitim (240 örnek) / %20 test (60 örnek)

| Metrik | Değer |
|---|---|
| R² (test) | **0.97** |
| RMSE (test) | **462.427 TL** |

Öğrenilen katsayılar: m² başına ≈ +41.472 TL, oda başına ≈ +93.197 TL, bina yaşı başına ≈ −50.363 TL.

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
curl -X POST https://ev-fiyat-tahmin-s1d6.onrender.com/api/tahmin \
     -H "Content-Type: application/json" -d '{"alan": 120}'
```
