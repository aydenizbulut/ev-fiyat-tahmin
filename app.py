"""Ev Fiyati Tahmin - Flask web uygulamasi."""
import bisect
import json
import os

import joblib
import numpy as np
from flask import Flask, jsonify, render_template, request

import train_model

app = Flask(__name__)

# Model yoksa (ornegin yerelde ilk calistirma) uygulama acilirken egitilir.
if not os.path.exists(train_model.MODEL_PATH):
    train_model.egit()

MODELLER = joblib.load(train_model.MODEL_PATH)
with open(train_model.METRICS_PATH, encoding="utf-8") as f:
    METRICS = json.load(f)
# Eski formatta (tek model) kaydedilmis bir model varsa yeniden egit
if not isinstance(MODELLER, dict) or "sehirler" not in METRICS:
    METRICS = train_model.egit()
    MODELLER = joblib.load(train_model.MODEL_PATH)

SEHIRLER = METRICS["sehirler"]
VARSAYILAN_SEHIR = "İstanbul"
TURLER = {"satilik": "Satılık", "kiralik": "Kiralık"}
VARSAYILAN_YAS = 10
MIN_DEGER = {"satilik": 250_000, "kiralik": 2_000}
SINIRLAR = {"alan": (20, 1000), "oda": (1, 10), "yas": (0, 100)}
Z_90 = 1.645  # %90 tahmin araligi icin normal dagilim katsayisi


def tl_format(deger):
    """1234567 -> '1.234.567 TL' (Turkce binlik ayraci)."""
    return f"{int(round(deger)):,}".replace(",", ".") + " TL"


def kisa_tl(deger):
    """5340624 -> '5,34 milyon TL' (ozet gosterimler icin)."""
    if abs(deger) >= 1_000_000:
        return f"{deger / 1_000_000:.2f}".replace(".", ",") + " milyon TL"
    return tl_format(deger)


def sayi_oku(veri, ad, etiket, tam_sayi=False):
    """Form alanini okur. Bos ise None, gecersizse ValueError (Turkce mesaj)."""
    ham = str(veri.get(ad) or "").strip().replace(",", ".")
    if ham == "":
        return None
    try:
        deger = float(ham)
    except ValueError:
        raise ValueError(f"{etiket} için geçerli bir sayı girin.")
    if not np.isfinite(deger):
        raise ValueError(f"{etiket} için geçerli bir sayı girin.")
    if tam_sayi and deger != int(deger):
        raise ValueError(f"{etiket} tam sayı olmalıdır.")
    return deger


def tahmin_et(tur, sehir, alan, oda, yas):
    """Secilen modelle ham tahmin (alt sinira kirpilmis) ve kirpilmamis degeri dondurur."""
    satir = train_model.ozellik_satiri(sehir, alan, oda, yas)
    ham = float(MODELLER[tur].predict([satir])[0])
    return max(ham, MIN_DEGER[tur]), ham


def hesapla(veri):
    """Girdileri dogrular, tahmini yapar. (sonuc, notlar) dondurur; hata varsa ValueError."""
    notlar = []
    tur = str(veri.get("tur") or "satilik").strip()
    if tur not in TURLER:
        raise ValueError("İlan türü satılık veya kiralık olmalıdır.")
    sehir = str(veri.get("sehir") or VARSAYILAN_SEHIR).strip()
    if sehir not in SEHIRLER:
        raise ValueError("Lütfen listeden bir şehir seçin: " + ", ".join(SEHIRLER) + ".")

    alan = sayi_oku(veri, "alan", "Alan (m²)")
    oda = sayi_oku(veri, "oda", "Oda sayısı", tam_sayi=True)
    yas = sayi_oku(veri, "yas", "Bina yaşı", tam_sayi=True)

    if alan is None:
        raise ValueError("Lütfen evin alanını (m²) girin.")
    lo, hi = SINIRLAR["alan"]
    if not lo <= alan <= hi:
        raise ValueError(f"Alan {lo} ile {hi} m² arasında olmalıdır.")

    if oda is None:  # Bos ise alana gore makul bir oda sayisi
        oda = int(min(max(round(alan / 38), 1), 7))
        notlar.append(f"Oda sayısı girilmedi, alana göre {oda} kabul edildi.")
    elif not SINIRLAR["oda"][0] <= oda <= SINIRLAR["oda"][1]:
        raise ValueError("Oda sayısı 1 ile 10 arasında olmalıdır.")

    if yas is None:
        yas = VARSAYILAN_YAS
        notlar.append(f"Bina yaşı girilmedi, {yas} yıl kabul edildi.")
    elif not SINIRLAR["yas"][0] <= yas <= SINIRLAR["yas"][1]:
        raise ValueError("Bina yaşı 0 ile 100 arasında olmalıdır.")

    oda, yas = int(oda), int(yas)
    m = METRICS[tur]
    tahmin, ham_tahmin = tahmin_et(tur, sehir, alan, oda, yas)

    # %90 tahmin araligi: tahmin +/- 1.645 x (o sehrin RMSE'si)
    pay = Z_90 * m["sehir_rmse"][sehir]
    alt, ust = max(tahmin - pay, MIN_DEGER[tur]), tahmin + pay

    # Lineer modelde deger = sabit + sum(katsayi x deger) -> her kalemin katkisi
    k = m["katsayilar"]
    alan_yazi = f"{alan:g}".replace(".", ",")
    k_alan = k[f"alan_{sehir}"]
    katkilar = [
        {"ad": "Taban değer", "detay": "modelin sabit terimi", "tutar": m["sabit"]},
        {"ad": f"Alan · {sehir}", "detay": f"{alan_yazi} m² × {tl_format(k_alan)}",
         "tutar": k_alan * alan},
        {"ad": "Oda sayısı", "detay": f"{oda} oda × {tl_format(k['oda_sayisi'])}",
         "tutar": k["oda_sayisi"] * oda},
        {"ad": "Bina yaşı", "detay": f"{yas} yıl × {tl_format(k['bina_yasi'])}",
         "tutar": k["bina_yasi"] * yas},
    ]
    en_buyuk = max(abs(x["tutar"]) for x in katkilar) or 1
    for x in katkilar:
        x["tutar_tl"] = ("+ " if x["tutar"] >= 0 else "− ") + tl_format(abs(x["tutar"]))
        x["oran"] = round(abs(x["tutar"]) / en_buyuk * 100, 1)
        x["pozitif"] = x["tutar"] >= 0

    dagilim = m["dagilim"][sehir]
    yuzdelik = round(bisect.bisect_left(dagilim, tahmin) / len(dagilim) * 100)

    # Ayni evin diger turdeki karsiligi ve amortisman suresi (satis fiyati / yillik kira)
    diger_tur = "kiralik" if tur == "satilik" else "satilik"
    diger, _ = tahmin_et(diger_tur, sehir, alan, oda, yas)
    satis, kira = (tahmin, diger) if tur == "satilik" else (diger, tahmin)
    amortisman = satis / (kira * 12)

    if alan > 260:
        notlar.append("Girilen alan eğitim verisinin aralığı (45–260 m²) dışında; tahmin daha belirsizdir.")
    if ham_tahmin < MIN_DEGER[tur]:
        notlar.append("Model bu girdiler için çok düşük bir değer üretti; alt sınır gösteriliyor.")

    ay = " / ay" if tur == "kiralik" else ""
    sonuc = {
        "tur": tur, "tur_ad": TURLER[tur], "sehir": sehir,
        "fiyat": round(tahmin),
        "fiyat_tl": tl_format(tahmin),
        "birim": ay,
        "alt_tl": kisa_tl(alt),
        "ust_tl": kisa_tl(ust),
        "m2_tl": tl_format(tahmin / alan) + ay,
        "ozet": f"{sehir} · {alan_yazi} m² · {oda} oda · {yas} yaşında bina",
        "alan": alan, "oda": oda, "yas": yas,
        "katkilar": katkilar,
        "yuzdelik": yuzdelik,
        "diger_etiket": "Aynı ev kiralık olsaydı" if tur == "satilik" else "Aynı evi satın almak",
        "diger_tl": tl_format(diger) + " / ay" if tur == "satilik" else kisa_tl(diger),
        "amortisman": f"{amortisman:.1f}".replace(".", ",") + " yıl",
    }
    return sonuc, notlar


@app.route("/", methods=["GET", "POST"])
def index():
    """JavaScript kapaliysa da calisan klasik form gonderimi."""
    sonuc, hata, notlar = None, None, []
    form = {"alan": "", "oda": "", "yas": "", "sehir": VARSAYILAN_SEHIR, "tur": "satilik"}
    if request.method == "POST":
        form = {k: (request.form.get(k) or "").strip() for k in form}
        try:
            sonuc, notlar = hesapla(request.form)
        except ValueError as e:
            hata = str(e)
    return render_template("index.html", sonuc=sonuc, hata=hata, notlar=notlar,
                           form=form, metrics=METRICS, sehirler=SEHIRLER)


@app.route("/api/tahmin", methods=["POST"])
def api_tahmin():
    """Sayfadaki anlik hesaplama icin JSON uc noktasi."""
    veri = request.get_json(silent=True) or request.form
    try:
        sonuc, notlar = hesapla(veri)
        return jsonify(ok=True, sonuc=sonuc, notlar=notlar)
    except ValueError as e:
        return jsonify(ok=False, hata=str(e)), 400


@app.route("/health")
def health():
    """Bulut platformunun saglik kontrolu icin basit uc nokta."""
    return {"durum": "ok", "r2_satilik": METRICS["satilik"]["r2"],
            "r2_kiralik": METRICS["kiralik"]["r2"], "sehirler": SEHIRLER}


if __name__ == "__main__":
    # Yerelde dogrudan 'python app.py' ile calistirmak icin
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 8080)))
