# -*- coding: utf-8 -*-
"""
Yol grafi ve rota motoru (PDF mimarisindeki H3: "Yol grafi + rota").

Harita bir gorsel (maketin ustten fotografi ya da cizilmis sehir haritasi) ve bu gorsel uzerine yerlestirilmis
bir yol agindan olusur:
    dugumler : kavsak / mahalle noktalari  {id, ad, x, y, durak}
    kenarlar : yollar                       {id, a, b, ad, sure_dk, sensor, ara: [[x, y], ...]}
Koordinatlar gorsel pikselidir (x saga, y asagi). Bir kenarin "sensor" alani bir saha dugumunun kimligidir
(ornegin "altgecit1"); o dugumun risk durumu kenarin maliyetini belirler:
    NORMAL  -> sure x 1      IZLEME -> sure x 1,5      YUKSEK -> yol kapali
Rota Dijkstra ile bulunur. Yollar iki yonludur; "tek_yon": true olan yol yalniz a -> b yonunde kullanilir.

Iki harita vardir (ayarlar.json -> "harita"):
    "gercek" : harita/gercek_harita.json, OpenStreetMap yol agi; dugumlerde x, y yerine lat, lon bulunur
    "maket"  : harita/harita.json, kendi gorseliniz uzerindeki yol agi; /harita-duzenle sayfasinda duzenlenir

    python rota.py        -> oz test
"""
import heapq
import sys as _sys
import json
import os
import shutil
for _a in (_sys.stdout, _sys.stderr):
    try:
        _a.reconfigure(errors="replace")
    except Exception:
        pass

BURA = os.path.dirname(os.path.abspath(__file__))
KLASOR = os.path.join(BURA, "harita")
DOSYA = os.path.join(KLASOR, "harita.json")
ORNEK = os.path.join(KLASOR, "ornek_harita.json")
GERCEK = os.path.join(KLASOR, "gercek_harita.json")
SECIM = "gercek"          # sunucu.py bunu ayarlar.json'a gore ayarlar
_onbellek = {}
CARPAN = {"NORMAL": 1.0, "IZLEME": 1.5, "YUKSEK": None}


def gercek_mi():
    return SECIM == "gercek" and os.path.exists(GERCEK)


def yukle():
    if gercek_mi():
        if "gercek" not in _onbellek:
            with open(GERCEK, encoding="utf-8") as f:
                _onbellek["gercek"] = json.load(f)
        return _onbellek["gercek"]
    if not os.path.exists(DOSYA):
        shutil.copy(ORNEK, DOSYA)
    with open(DOSYA, encoding="utf-8") as f:
        return json.load(f)


def kaydet(h):
    gecici = DOSYA + ".tmp"
    with open(gecici, "w", encoding="utf-8") as f:
        json.dump(h, f, ensure_ascii=False, indent=1)
    os.replace(gecici, DOSYA)


def dogrula(h):
    """Panelden gelen haritayi denetler; hata varsa ValueError (Turkce mesaj)."""
    if not isinstance(h, dict):
        raise ValueError("Harita bir nesne olmalı")
    dug = h.get("dugumler")
    ken = h.get("kenarlar")
    if not isinstance(dug, list) or not isinstance(ken, list):
        raise ValueError("dugumler ve kenarlar liste olmalı")
    if len(dug) > 500 or len(ken) > 1000:
        raise ValueError("Harita çok büyük (en fazla 500 düğüm, 1000 yol)")
    kimlik = set()
    temiz_d = []
    for d in dug:
        i = str(d.get("id", "")).strip()[:40]
        if not i or i in kimlik:
            raise ValueError("Düğüm kimliği boş ya da tekrar ediyor: %r" % i)
        kimlik.add(i)
        temiz_d.append({"id": i, "ad": str(d.get("ad", ""))[:60], "x": float(d["x"]), "y": float(d["y"]),
                        "durak": bool(d.get("durak", False))})
    temiz_k, kk = [], set()
    for k in ken:
        i = str(k.get("id", "")).strip()[:40]
        a, b = str(k.get("a", "")), str(k.get("b", ""))
        if not i or i in kk:
            raise ValueError("Yol kimliği boş ya da tekrar ediyor: %r" % i)
        if a not in kimlik or b not in kimlik or a == b:
            raise ValueError("Yol %s geçersiz düğümlere bağlı" % i)
        sure = float(k.get("sure_dk", 1))
        if not (0 < sure <= 1000):
            raise ValueError("Yol %s süresi 0–1000 dk arasında olmalı" % i)
        sensor = k.get("sensor") or None
        kk.add(i)
        temiz_k.append({"id": i, "a": a, "b": b, "ad": str(k.get("ad", ""))[:60], "sure_dk": sure,
                        "sensor": None if sensor is None else str(sensor)[:40],
                        "ara": [[float(p[0]), float(p[1])] for p in (k.get("ara") or [])][:200]})
    bas, hed = h.get("baslangic"), h.get("hedef")
    if bas not in kimlik or hed not in kimlik:
        raise ValueError("Başlangıç ve hedef düğümleri seçilmeli")
    return {"ad": str(h.get("ad", "Harita"))[:80], "resim": h.get("resim"), "genislik": float(h.get("genislik", 0)),
            "yukseklik": float(h.get("yukseklik", 0)), "dugumler": temiz_d, "kenarlar": temiz_k,
            "baslangic": bas, "hedef": hed}


def kenar_durumu(k, durumlar):
    """durumlar: {sensor_id: "NORMAL"/"IZLEME"/"YUKSEK"}; sensorsuz ya da verisi olmayan yol NORMAL sayilir."""
    if not k.get("sensor"):
        return None
    return durumlar.get(k["sensor"], "VERI_YOK")


def rota(h, durumlar, bas=None, hedef=None):
    bas = bas or h["baslangic"]
    hedef = hedef or h["hedef"]
    komsu = {d["id"]: [] for d in h["dugumler"]}
    kenar_durum, kapali = {}, []
    for k in h["kenarlar"]:
        dur = kenar_durumu(k, durumlar)
        if dur is not None or h.get("tur") != "cografi":   # gercek haritada yalniz sensorlu yollar bildirilir
            kenar_durum[k["id"]] = dur
        carpan = CARPAN.get(dur, 1.0)
        if carpan is None:
            kapali.append(k["id"])
            continue
        w = k["sure_dk"] * carpan
        komsu[k["a"]].append((k["b"], w, k["id"]))
        if not k.get("tek_yon"):
            komsu[k["b"]].append((k["a"], w, k["id"]))

    def dijkstra(kom):
        mesafe, onceki, kuyruk = {bas: 0.0}, {}, [(0.0, bas)]
        while kuyruk:
            m, u = heapq.heappop(kuyruk)
            if u == hedef:
                break
            if m > mesafe.get(u, float("inf")):
                continue
            for v, w, kid in kom.get(u, []):
                if m + w < mesafe.get(v, float("inf")):
                    mesafe[v], onceki[v] = m + w, (u, kid)
                    heapq.heappush(kuyruk, (m + w, v))
        if hedef not in mesafe:
            return None, None, None
        yol, ken, u = [hedef], [], hedef
        while u != bas:
            u, kid = onceki[u]
            yol.append(u)
            ken.append(kid)
        return mesafe[hedef], yol[::-1], ken[::-1]

    sure, yol, ken = dijkstra(komsu)
    # karsilastirma: tum yollar acik ve normalken en kisa sure
    tum = {d["id"]: [] for d in h["dugumler"]}
    for k in h["kenarlar"]:
        tum[k["a"]].append((k["b"], k["sure_dk"], k["id"]))
        if not k.get("tek_yon"):
            tum[k["b"]].append((k["a"], k["sure_dk"], k["id"]))
    normal_sure, _, _ = dijkstra(tum)
    adlar = {d["id"]: d["ad"] or d["id"] for d in h["dugumler"]}
    uzunluk = {k["id"]: k.get("uzunluk_m", 0) for k in h["kenarlar"]}
    return {"baslangic": bas, "hedef": hedef, "yol": yol, "kenarlar": ken,
            "sure_dk": None if sure is None else round(sure, 2),
            "normal_sure_dk": None if normal_sure is None else round(normal_sure, 2),
            "kapali": kapali, "kenar_durum": kenar_durum,
            "uzunluk_m": None if ken is None else sum(uzunluk.get(i, 0) for i in ken) or None,
            "ozet": "Hedefe açık yol yok" if yol is None else ozetle(h, yol, ken, adlar)}


def ozetle(h, yol, ken, adlar):
    """Maket haritasinda ugranan noktalar, gercek haritada sirayla kullanilan ana caddeler."""
    if h.get("tur") != "cografi":
        return " → ".join(adlar[i] for i in yol)
    yollar = {k["id"]: k for k in h["kenarlar"]}
    parca = []                                   # [ad, uzunluk, sensorlu mu]
    for i in ken:
        k = yollar[i]
        if parca and (parca[-1][0] == k["ad"] or not k["ad"]):
            parca[-1][1] += k["uzunluk_m"]
        elif k["ad"]:
            parca.append([k["ad"], k["uzunluk_m"], bool(k["sensor"])])
    onemli = [p[0] for p in parca if p[1] >= 120 or p[2]] or [p[0] for p in parca]
    tekil = [a for n, a in enumerate(onemli) if n == 0 or a != onemli[n - 1]]
    kisalt = lambda a: a.replace("Caddesi", "Cd.").replace("Bulvarı", "Blv.").replace("Sokağı", "Sk.").replace("Sokak", "Sk.")
    if len(tekil) > 6:
        tekil = tekil[:3] + ["…"] + tekil[-2:]
    return " → ".join(kisalt(a) for a in tekil)


def _oztest():
    with open(ORNEK, encoding="utf-8") as f:
        h = dogrula(json.load(f))
    for dur in ("NORMAL", "IZLEME", "YUKSEK"):
        r = rota(h, {"altgecit1": dur})
        print("%-7s %4s dk  kapalı=%s  %s" % (dur, r["sure_dk"], r["kapali"], r["ozet"]))
    assert rota(h, {"altgecit1": "NORMAL"})["kenarlar"][2] == "e3"
    assert "e3" not in rota(h, {"altgecit1": "YUKSEK"})["kenarlar"]
    # gercek harita: alt gecit acikken kullanilir, kapaninca baska yoldan gidilir ve tek yonler ihlal edilmez
    with open(GERCEK, encoding="utf-8") as f:
        g = json.load(f)
    yollar = {k["id"]: k for k in g["kenarlar"]}
    for dur in ("NORMAL", "IZLEME", "YUKSEK"):
        r = rota(g, {"altgecit1": dur})
        print("%-7s %5s dk %5s m  kapalı=%d  %s" % (dur, r["sure_dk"], r["uzunluk_m"], len(r["kapali"]), r["ozet"]))
        gecti = any(yollar[i]["sensor"] for i in r["kenarlar"])
        assert gecti == (dur != "YUKSEK") or dur == "IZLEME"
        for u, v, i in zip(r["yol"], r["yol"][1:], r["kenarlar"]):
            k = yollar[i]
            assert (k["a"], k["b"]) == (u, v) or (not k["tek_yon"] and (k["b"], k["a"]) == (u, v)), "ters yön: %s" % i
    duraklar = [d["id"] for d in g["dugumler"] if d["durak"]]
    for a in duraklar:
        for b in duraklar:
            if a != b:
                assert rota(g, {"altgecit1": "YUKSEK"}, a, b)["yol"], "%s -> %s yolu yok" % (a, b)
    print("OZ TEST GECTI")


if __name__ == "__main__":
    _oztest()
