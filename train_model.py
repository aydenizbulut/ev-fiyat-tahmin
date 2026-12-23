"""
Temsili veri setini olusturur, Lineer Regresyon modelini egitir ve kaydeder.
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

FEATURES = ["alan_m2", "oda_sayisi", "bina_yasi"]


def veri_seti_olustur(n=300, seed=42):
    """Turkiye piyasasina kabaca yakin, temsili (sentetik) konut verisi uretir."""
    rng = np.random.default_rng(seed)  # Sabit seed: her calistirmada ayni veri
    alan = rng.integers(45, 260, size=n)                      # 45-260 m2
    oda = np.clip(np.round(alan / 38 + rng.normal(0, 0.6, n)), 1, 7).astype(int)
    yas = rng.integers(0, 41, size=n)                         # 0-40 yil

    # Fiyat formulu (TL): m2 basina ~40.000 TL + oda katkisi - yas indirimi + gurultu
    fiyat = (
        40_000 * alan
        + 150_000 * oda
        - 45_000 * yas
        + 500_000
        + rng.normal(0, 450_000, n)
    )
    fiyat = np.clip(fiyat, 750_000, None).round(-3)           # Bin TL'ye yuvarla

    os.makedirs(os.path.dirname(DATA_PATH), exist_ok=True)
    with open(DATA_PATH, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(FEATURES + ["fiyat_tl"])
        for row in zip(alan, oda, yas, fiyat):
            w.writerow([int(row[0]), int(row[1]), int(row[2]), int(row[3])])

    X = np.column_stack([alan, oda, yas]).astype(float)
    return X, fiyat


def egit():
    X, y = veri_seti_olustur()
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )
    model = LinearRegression()
    model.fit(X_train, y_train)
    y_pred = model.predict(X_test)
    r2 = r2_score(y_test, y_pred)                              # Test verisindeki basari
    rmse = float(np.sqrt(np.mean((y_test - y_pred) ** 2)))     # Ortalama hata payi (TL)

    os.makedirs(MODEL_DIR, exist_ok=True)
    joblib.dump(model, MODEL_PATH)
    metrics = {
        "model_adi": "Lineer Regresyon (scikit-learn)",
        "r2": round(float(r2), 3),
        "rmse": round(rmse),
        "egitim_ornek": int(len(X_train)),
        "test_ornek": int(len(X_test)),
        "ozellikler": FEATURES,
        "katsayilar": {k: round(float(v), 2) for k, v in zip(FEATURES, model.coef_)},
        "sabit": round(float(model.intercept_), 2),
        "fiyat_dagilimi": sorted(int(v) for v in y),           # Karsilastirma icin
    }
    with open(METRICS_PATH, "w", encoding="utf-8") as f:
        json.dump(metrics, f, ensure_ascii=False, indent=2)

    print(f"Model egitildi. Test R2 = {metrics['r2']}, RMSE = {metrics['rmse']:,} TL")
    print("Katsayilar:", dict(zip(FEATURES, model.coef_.round(0))))
    return model, metrics


if __name__ == "__main__":
    egit()
