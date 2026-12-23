# -*- coding: utf-8 -*-
"""
Deney analizi -> rapor tablolari ve grafik.

    python analiz.py                               # tum kayit, etiketlere gore bolunur
    python analiz.py --etiket siddetli             # yalniz etiketinde "siddetli" gecen deneyler
    python analiz.py --dogruluk dogruluk.csv       # cetvel karsilastirmasi (MAE / RMSE)

Cikti: ekrana tablo, analiz_sonuc.csv, analiz_grafik.png

Gercek deger ("su 30 mm'ye ulasti" ani): simulasyonda gercek su seviyesi; makette kritik samandiranin (30 mm'ye
kalibre edilmis) kalkma ani. Erken uyari suresi = bu an - yolun kapandigi an.
dogruluk.csv bicimi (noktali virgul):  cetvel_mm;us_mm;kamera_mm   (her satir bir olcum noktasi)
"""
import argparse
import sys as _sys
import csv
import math
import os
import sqlite3
import time
for _a in (_sys.stdout, _sys.stderr):
    try:
        _a.reconfigure(errors="replace")
    except Exception:
        pass

BURA = os.path.dirname(os.path.abspath(__file__))


def oku(db):
    c = sqlite3.connect(db)
    c.row_factory = sqlite3.Row
    olcum = [dict(r) for r in c.execute("SELECT * FROM olcum ORDER BY t")]
    olay = [dict(r) for r in c.execute("SELECT * FROM olay ORDER BY t")]
    return olcum, olay


def bolumler(olcum, olay, filtre):
    etiketler = [o for o in olay if o["tur"] == "etiket"]
    if not etiketler:
        return [("tüm kayıt", olcum)]
    sinirlar = [(e["mesaj"], e["t"]) for e in etiketler] + [(None, float("inf"))]
    out = []
    for (ad, bas), (_, son) in zip(sinirlar[:-1], sinirlar[1:]):
        if filtre and filtre.lower() not in ad.lower():
            continue
        parca = [r for r in olcum if bas <= r["t"] < son]
        if parca:
            out.append((ad, parca))
    return out


def kritik_an(rs, i0):
    """i0'dan sonra suyun gercekten 30 mm'ye ulastigi ilk an."""
    for r in rs[i0:]:
        if r["gercek"] is not None:
            if r["gercek"] >= 30:
                return r["t"]
        elif r["fs2"]:
            return r["t"]
    return None


def analiz_et(ad, rs, olay):
    sonuc = []
    for i in range(1, len(rs)):
        if rs[i]["durum"] == "YUKSEK" and rs[i - 1]["durum"] != "YUKSEK":
            tk = rs[i]["t"]
            # kapanis aninda su zaten kritikse erken uyari 0
            tkrit = kritik_an(rs, max(0, i - 3))
            maks = max((r["gercek"] if r["gercek"] is not None else r["derinlik"] or 0) for r in rs[i:i + 240])
            sonuc.append({"deney": ad, "olcut": "erken_uyari_s",
                          "deger": None if tkrit is None else round(max(0.0, tkrit - tk), 1),
                          "not": "kapanis derinligi %.1f mm; sonraki 4 dk en yuksek %.1f mm%s" % (
                              rs[i]["derinlik"] or 0, maks, "" if tkrit else " (kritiğe ulaşmadı: gereksiz kapanma?)")})
    degisim = sum(1 for i in range(1, len(rs)) if rs[i]["durum"] != rs[i - 1]["durum"])
    sonuc.append({"deney": ad, "olcut": "durum_degisimi", "deger": degisim, "not": "%d ölçüm, %.0f s" % (
        len(rs), rs[-1]["t"] - rs[0]["t"])})
    # ariza tespit gecikmesi
    for o in olay:
        if o["tur"] == "deney" and "US_" in o["mesaj"] and rs[0]["t"] <= o["t"] <= rs[-1]["t"]:
            tespit = next((r["t"] for r in rs if r["t"] >= o["t"] - 1 and r["supheli"]), None)
            sonuc.append({"deney": ad, "olcut": "ariza_tespit_s",
                          "deger": None if tespit is None else round(max(0.0, tespit - o["t"]), 1),
                          "not": o["mesaj"] + ("" if tespit else " · bu bölümde tespit edilmedi")})
    return sonuc


def dogruluk(yol):
    satir = list(csv.DictReader(open(yol, encoding="utf-8-sig"), delimiter=";"))
    out = []
    for k in ("us_mm", "kamera_mm"):
        hata = [float(r[k]) - float(r["cetvel_mm"]) for r in satir if r.get(k) not in (None, "")]
        if hata:
            out.append({"deney": "doğruluk", "olcut": k + "_MAE", "deger": round(sum(map(abs, hata)) / len(hata), 2),
                        "not": "RMSE %.2f mm, en büyük %.2f mm, n=%d" % (
                            math.sqrt(sum(h * h for h in hata) / len(hata)), max(map(abs, hata)), len(hata))})
    return out


def grafik(olcum, yol):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        print("matplotlib yok; grafik atlandi")
        return
    if not olcum:
        return
    t0 = olcum[0]["t"]
    t = [(r["t"] - t0) / 60 for r in olcum]
    fig, ax = plt.subplots(figsize=(11, 4.2), dpi=140)
    renk = {"NORMAL": "#cfeedd", "IZLEME": "#fbe7b5", "YUKSEK": "#f8c4bf"}
    for i in range(len(olcum) - 1):
        ax.axvspan(t[i], t[i + 1], color=renk.get(olcum[i]["durum"], "white"), lw=0)
    if any(r["gercek"] is not None for r in olcum):
        ax.plot(t, [r["gercek"] for r in olcum], color="black", lw=1, label="gerçek (simülasyon)")
    ax.plot(t, [r["us"] for r in olcum], color="#7048e8", lw=0.8, label="ultrasonik")
    ax.plot(t, [r["kamera"] for r in olcum], color="#e8890c", lw=0.8, label="kamera")
    ax.plot(t, [r["derinlik"] for r in olcum], color="#0d67b3", lw=1.8, label="birleşik derinlik")
    for v, c in ((15, "#c08a00"), (30, "#c4302a")):
        ax.axhline(v, color=c, ls="--", lw=0.8)
    ax.set_xlabel("dakika")
    ax.set_ylabel("derinlik (mm)")
    ax.set_title("Su derinliği ve kartın kararı (arka plan: yeşil NORMAL, sarı İZLEME, kırmızı YÜKSEK)")
    ax.legend(loc="upper left", fontsize=8)
    ax.set_ylim(0, max(45, max((r["derinlik"] or 0) for r in olcum) + 5))
    fig.tight_layout()
    fig.savefig(yol)
    print("grafik:", yol)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--db", default=os.path.join(BURA, "kayitlar.sqlite"))
    p.add_argument("--etiket")
    p.add_argument("--dogruluk")
    a = p.parse_args()
    olcum, olay = oku(a.db)
    if not olcum:
        print("Kayıt yok:", a.db)
        return
    sonuc = []
    for ad, rs in bolumler(olcum, olay, a.etiket):
        sonuc += analiz_et(ad, rs, olay)
    if a.dogruluk:
        sonuc += dogruluk(a.dogruluk)
    print("\n%-28s %-18s %10s   %s" % ("deney", "ölçüt", "değer", "not"))
    print("-" * 100)
    for s in sonuc:
        print("%-28s %-18s %10s   %s" % (s["deney"][:28], s["olcut"], "—" if s["deger"] is None else s["deger"], s["not"]))
    eu = [s["deger"] for s in sonuc if s["olcut"] == "erken_uyari_s" and s["deger"] is not None]
    if eu:
        ort = sum(eu) / len(eu)
        ss = math.sqrt(sum((x - ort) ** 2 for x in eu) / max(1, len(eu) - 1))
        print("\nErken uyarı süresi: ortalama %.1f s, std %.1f s, en az %.1f s, n=%d" % (ort, ss, min(eu), len(eu)))
    with open(os.path.join(BURA, "analiz_sonuc.csv"), "w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["deney", "olcut", "deger", "not"], delimiter=";")
        w.writeheader()
        w.writerows(sonuc)
    print("tablo:", os.path.join(BURA, "analiz_sonuc.csv"))
    grafik(olcum, os.path.join(BURA, "analiz_grafik.png"))


if __name__ == "__main__":
    main()
