"""
Temsili veri setini olusturur; satilik fiyat ve aylik kira icin iki ayri
Lineer Regresyon modeli egitir ve kaydeder.
Calistirma: python train_model.py
Ciktilar:  data/ev_verisi.csv, model/model.joblib, model/metrics.json
"""
import csv
import json
import os

import joblib
import numpy as np
from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score
from sklearn.model_selection import train_test_split

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_PATH = os.path.join(BASE_DIR, "data", "ev_verisi.csv")
MODEL_DIR = os.path.join(BASE_DIR, "model")
MODEL_PATH = os.path.join(MODEL_DIR, "model.joblib")
METRICS_PATH = os.path.join(MODEL_DIR, "metrics.json")

# Sehir -> (satilik m2 fiyati TL, aylik kira m2 fiyati TL).
# TEMSILI degerlerdir; sehirler arasindaki farki gostermek icin secilmistir.
SEHIRLER = {
    "İstanbul": (62_000, 330),
    "İzmir": (50_000, 270),
    "Antalya": (47_000, 260),
    "Ankara": (36_000, 210),
    "Bursa": (33_000, 190),
    "Konya": (25_000, 150),
}
SEHIR_ADLARI = list(SEHIRLER)

# Model ozellikleri: her sehir icin ayri "alan" sutunu (sehre ozgu m2 etkisi)
# + oda sayisi + bina yasi. Boylece model hala tek bir lineer denklem olur.
FEATURES = [f"alan_{s}" for s in SEHIR_ADLARI] + ["oda_sayisi", "bina_yasi"]


def ozellik_satiri(sehir, alan, oda, yas):
    """(sehir, alan, oda, yas) -> modelin bekledigi sayisal satir."""
    satir = [alan if s == sehir else 0.0 for s in SEHIR_ADLARI]
    return satir + [float(oda), float(yas)]


def veri_seti_olustur(sehir_basina=100, seed=42):
    """Her sehir icin temsili (sentetik) konut verisi uretir: satis fiyati ve aylik kira."""
    rng = np.random.default_rng(seed)  # Sabit seed: her calistirmada ayni veri
    n = sehir_basina * len(SEHIR_ADLARI)
    sehir = np.repeat(SEHIR_ADLARI, sehir_basina)
    alan = rng.integers(45, 260, size=n)                      # 45-260 m2
    oda = np.clip(np.round(alan / 38 + rng.normal(0, 0.6, n)), 1, 7).astype(int)
    yas = rng.integers(0, 41, size=n)                         # 0-40 yil
    m2_satis = np.array([SEHIRLER[s][0] for s in sehir])
    m2_kira = np.array([SEHIRLER[s][1] for s in sehir])

    # Satis fiyati (TL): sehre gore m2 fiyati + oda katkisi - yas indirimi + %7 gurultu
    fiyat = m2_satis * alan + 150_000 * oda - 45_000 * yas + 500_000
    fiyat = fiyat * (1 + rng.normal(0, 0.07, n))
    fiyat = np.clip(fiyat, 750_000, None).round(-3)           # Bin TL'ye yuvarla

    # Aylik kira (TL): sehre gore m2 kirasi + oda katkisi - yas indirimi + %7 gurultu
    kira = m2_kira * alan + 1_500 * oda - 120 * yas + 2_000
    kira = kira * (1 + rng.normal(0, 0.07, n))
    kira = np.clip(kira, 4_000, None).round(-2)               # 100 TL'ye yuvarla

    os.makedirs(os.path.dirname(DATA_PATH), exist_ok=True)
    with open(DATA_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["sehir", "alan_m2", "oda_sayisi", "bina_yasi", "fiyat_tl", "kira_tl"])
        for row in zip(sehir, alan, oda, yas, fiyat, kira):
            w.writerow([row[0], int(row[1]), int(row[2]), int(row[3]), int(row[4]), int(row[5])])

    X = np.array([ozellik_satiri(s, a, o, y) for s, a, o, y in zip(sehir, alan, oda, yas)])
    return X, sehir, fiyat, kira


def tek_model_egit(X, sehir, y):
    """Bir hedef (fiyat veya kira) icin modeli egitir, test metriklerini dondurur."""
    X_tr, X_te, y_tr, y_te, s_tr, s_te = train_test_split(
        X, y, sehir, test_size=0.2, random_state=42
    )
    model = LinearRegression()
    model.fit(X_tr, y_tr)
    tahmin = model.predict(X_te)
    hata = y_te - tahmin
    sehir_rmse = {  # Her sehrin kendi hata payi -> daha dogru tahmin araligi
        s: round(float(np.sqrt(np.mean(hata[s_te == s] ** 2)))) for s in SEHIR_ADLARI
    }
    metrik = {
        "r2": round(float(r2_score(y_te, tahmin)), 3),
        "rmse": round(float(np.sqrt(np.mean(hata ** 2)))),
        "sehir_rmse": sehir_rmse,
        "katsayilar": {k: round(float(v), 2) for k, v in zip(FEATURES, model.coef_)},
        "sabit": round(float(model.intercept_), 2),
        "dagilim": {s: sorted(int(v) for v in y[sehir == s]) for s in SEHIR_ADLARI},
        "egitim_ornek": int(len(X_tr)),
        "test_ornek": int(len(X_te)),
    }
    return model, metrik


def egit():
    X, sehir, fiyat, kira = veri_seti_olustur()
    model_satis, m_satis = tek_model_egit(X, sehir, fiyat)
    model_kira, m_kira = tek_model_egit(X, sehir, kira)

    os.makedirs(MODEL_DIR, exist_ok=True)
    joblib.dump({"satilik": model_satis, "kiralik": model_kira}, MODEL_PATH)
    metrics = {
        "model_adi": "Lineer Regresyon (scikit-learn)",
        "sehirler": SEHIR_ADLARI,
        "ozellikler": FEATURES,
        "toplam_ornek": int(len(X)),
        "satilik": m_satis,
        "kiralik": m_kira,
    }
    with open(METRICS_PATH, "w", encoding="utf-8") as f:
        json.dump(metrics, f, ensure_ascii=False, indent=2)

    print(f"Satilik modeli egitildi. Test R2 = {m_satis['r2']}, RMSE = {m_satis['rmse']:,} TL")
    print(f"Kiralik modeli egitildi. Test R2 = {m_kira['r2']}, RMSE = {m_kira['rmse']:,} TL/ay")
    return metrics


if __name__ == "__main__":
    egit()
