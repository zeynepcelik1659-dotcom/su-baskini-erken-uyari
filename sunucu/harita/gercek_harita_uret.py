# -*- coding: utf-8 -*-
"""
OpenStreetMap yol verisinden, rota motorunun kullandigi gercek yol agini uretir (gercek_harita.json).

    python gercek_harita_uret.py                 # veriyi Overpass API'den ceker (internet gerekir)
    python gercek_harita_uret.py --kaynak x.json # daha once indirilmis Overpass ciktisini kullanir

Baska bir sehir ya da alt gecit icin asagidaki AYAR bolumunu degistirin. Alt gecidin OSM yol numarasi (way id),
openstreetmap.org uzerinde yola tiklayinca adres cubugunda gorunur.

Yaptigi is:
  1. Yollari kavsaklardan boler; ara noktalar cizim icin "ara" listesinde kalir.
  2. Tek yonleri ("tek_yon") ve yaklasik surus suresini (uzunluk / ortalama hiz) yazar.
  3. Cikmaz kalan parcalari atar: her noktadan her noktaya gidilebilen en buyuk ag kalir.
Donus yasaklari ve anlik trafik hesaba katilmaz.

Harita verisi (c) OpenStreetMap katkida bulunanlar, ODbL 1.0: https://www.openstreetmap.org/copyright
"""
import argparse
import json
import math
import os
import urllib.parse
import urllib.request

BURA = os.path.dirname(os.path.abspath(__file__))
HEDEF = os.path.join(BURA, "gercek_harita.json")

# ------------------------------------------------------------------ AYAR
AD = "Ankara · Kuğulu Alt Geçidi ve çevresi"
KUTU = (39.8880, 32.8430, 39.9250, 32.8760)               # guney, bati, kuzey, dogu
ALT_GECIT = {227090524, 233924260, 227090527}             # sensorun izledigi alt gecidin OSM yollari (iki yon)
ALT_GECIT_AD = "Kuğulu Alt Geçidi"
SENSOR = "altgecit1"
NOKTALAR = [                                               # listede gorunen yerler: kimlik, ad, enlem, boylam
    ("ersan", "Şehit Ersan Cd. (güney)", 39.8925, 32.8610),
    ("cinnah", "Cinnah Cd. (güney)", 39.8915, 32.8570),
    ("dikmen", "Dikmen Vadisi metro", 39.8967841, 32.8441290),
    ("esat", "Esat metro", 39.9093237, 32.8597262),
    ("kizilay", "Kızılay Meydanı", 39.9205370, 32.8539508),
    ("kolej", "Kolej metro", 39.9234186, 32.8614410),
    ("necatibey", "Necatibey metro", 39.9150973, 32.8443864),
]
BASLANGIC, BITIS = "ersan", "kizilay"
HIZ = {"trunk": 45, "primary": 34, "secondary": 28, "tertiary": 24, "unclassified": 20, "residential": 17}  # km/sa
SUNUCU = "https://overpass-api.de/api/interpreter"


def indir():
    turler = "|".join(HIZ)
    sorgu = '[out:json][timeout:60];way(%s)["highway"~"^(%s)(_link)?$"];out body geom qt;' % (",".join(map(str, KUTU)), turler)
    istek = urllib.request.Request(SUNUCU, data=urllib.parse.urlencode({"data": sorgu}).encode(), headers={"User-Agent": "flood-demo/1.0"})
    with urllib.request.urlopen(istek, timeout=90) as r:
        return json.load(r)


def metre(a, b):
    k = math.cos(math.radians((a[0] + b[0]) / 2))
    return math.hypot((a[0] - b[0]) * 111320.0, (a[1] - b[1]) * 111320.0 * k)


def en_buyuk_ag(dugumler, kenarlar):
    """Tek yonler dikkate alinarak birbirine gidip gelinebilen en buyuk dugum kumesi (Kosaraju)."""
    ileri, geri = {d: [] for d in dugumler}, {d: [] for d in dugumler}
    for k in kenarlar:
        for a, b in [(k["a"], k["b"])] + ([] if k["tek_yon"] else [(k["b"], k["a"])]):
            ileri[a].append(b)
            geri[b].append(a)

    def gez(bas, kom, gorulen):
        sira, yigin = [], [(bas, iter(kom[bas]))]
        gorulen.add(bas)
        while yigin:
            u, it = yigin[-1]
            v = next((x for x in it if x not in gorulen), None)
            if v is None:
                sira.append(u)
                yigin.pop()
            else:
                gorulen.add(v)
                yigin.append((v, iter(kom[v])))
        return sira

    gorulen, bitis = set(), []
    for d in dugumler:
        if d not in gorulen:
            bitis += gez(d, ileri, gorulen)
    gorulen, en_iyi = set(), []
    for d in reversed(bitis):
        if d not in gorulen:
            parca = gez(d, geri, gorulen)
            if len(parca) > len(en_iyi):
                en_iyi = parca
    return set(en_iyi)


def uret(veri):
    yollar = [e for e in veri["elements"] if e["type"] == "way" and e["tags"].get("access") not in ("private", "no")]
    konum, kullanim = {}, {}
    for y in yollar:
        for i, (n, g) in enumerate(zip(y["nodes"], y["geometry"])):
            konum[n] = (g["lat"], g["lon"])
            kullanim[n] = kullanim.get(n, 0) + (2 if i in (0, len(y["nodes"]) - 1) else 1)
    kenarlar = []
    for y in yollar:
        t = y["tags"]
        sinif = t["highway"].replace("_link", "")
        hiz = HIZ.get(sinif, 20) * (0.8 if t["highway"].endswith("_link") else 1)
        tek = t.get("oneway") == "yes" or t.get("junction") == "roundabout"
        sensor = SENSOR if y["id"] in ALT_GECIT else None
        parca = [y["nodes"][0]]
        for n in y["nodes"][1:]:
            parca.append(n)
            if kullanim[n] > 1:
                if parca[0] != n:
                    boy = sum(metre(konum[p], konum[q]) for p, q in zip(parca, parca[1:]))
                    kenarlar.append({"a": parca[0], "b": n, "ad": ALT_GECIT_AD if sensor else t.get("name", ""), "sinif": sinif,
                                     "tek_yon": tek, "sensor": sensor, "uzunluk_m": round(boy), "sure_dk": boy / 1000 / hiz * 60,
                                     "ara": [list(konum[p]) for p in parca[1:-1]]})
                parca = [n]

    # iki yolun ucu olup kavsak olmayan dugumleri birlestir (ayni ad, sinif, yon ve sensor)
    while True:
        bag = {}
        for k in kenarlar:
            bag.setdefault(k["a"], []).append(k)
            bag.setdefault(k["b"], []).append(k)
        silinen, birlesen = set(), []
        for n, ks in bag.items():
            if len(ks) != 2 or ks[0] is ks[1] or id(ks[0]) in silinen or id(ks[1]) in silinen:
                continue
            p, q = ks
            if any(p[o] != q[o] for o in ("ad", "sinif", "tek_yon", "sensor")):
                continue
            if p["b"] != n:
                p, q = q, p
            if p["b"] != n or q["a"] != n:
                if p["tek_yon"]:
                    continue
                if p["b"] != n:
                    p = dict(p, a=p["b"], b=p["a"], ara=p["ara"][::-1])
                if q["a"] != n:
                    q = dict(q, a=q["b"], b=q["a"], ara=q["ara"][::-1])
            if p["a"] == q["b"]:
                continue
            silinen |= {id(ks[0]), id(ks[1])}
            birlesen.append(dict(p, b=q["b"], ara=p["ara"] + [list(konum[n])] + q["ara"], uzunluk_m=p["uzunluk_m"] + q["uzunluk_m"],
                                 sure_dk=p["sure_dk"] + q["sure_dk"]))
        if not birlesen:
            break
        kenarlar = [k for k in kenarlar if id(k) not in silinen] + birlesen

    ag = en_buyuk_ag({k[u] for k in kenarlar for u in "ab"}, kenarlar)
    kenarlar = [k for k in kenarlar if k["a"] in ag and k["b"] in ag]
    kalan = {k[u] for k in kenarlar for u in "ab"}
    adlar = {}
    for kimlik, ad, enlem, boylam in NOKTALAR:
        ana = {k[u] for k in kenarlar if k["sinif"] != "residential" for u in "ab"} - set(adlar)
        n = min(ana, key=lambda d: metre(konum[d], (enlem, boylam)))
        adlar[n] = (kimlik, ad)
    yeni = {n: adlar[n][0] if n in adlar else "n%d" % i for i, n in enumerate(sorted(kalan))}
    yuvarla = lambda p: [round(p[0], 6), round(p[1], 6)]
    return {
        "ad": AD, "tur": "cografi", "kaynak": "© OpenStreetMap katkıda bulunanlar (ODbL 1.0)",
        "veri_tarihi": veri.get("osm3s", {}).get("timestamp_osm_base", "")[:10],
        "kutu": [[KUTU[0], KUTU[1]], [KUTU[2], KUTU[3]]],
        "dugumler": [dict(zip(("lat", "lon"), yuvarla(konum[n])), id=yeni[n], ad=adlar[n][1] if n in adlar else "", durak=n in adlar)
                     for n in sorted(kalan)],
        "kenarlar": [{"id": "y%d" % i, "a": yeni[k["a"]], "b": yeni[k["b"]], "ad": k["ad"], "sinif": k["sinif"], "tek_yon": k["tek_yon"],
                      "uzunluk_m": k["uzunluk_m"], "sure_dk": round(k["sure_dk"], 3), "sensor": k["sensor"], "ara": [yuvarla(p) for p in k["ara"]]}
                     for i, k in enumerate(kenarlar)],
        "baslangic": BASLANGIC, "hedef": BITIS}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--kaynak", help="indirilmis Overpass JSON dosyasi")
    a = p.parse_args()
    if a.kaynak:
        with open(a.kaynak, encoding="utf-8") as f:
            veri = json.load(f)
    else:
        veri = indir()
    h = uret(veri)
    if not any(k["sensor"] for k in h["kenarlar"]):
        raise SystemExit("Alt gecit yol aginda bulunamadi; ALT_GECIT numaralarini kontrol edin")
    with open(HEDEF, "w", encoding="utf-8", newline="\n") as f:
        json.dump(h, f, ensure_ascii=False, separators=(",", ":"))
    print("%d kavsak, %d yol -> %s (%d KB)" % (len(h["dugumler"]), len(h["kenarlar"]), os.path.basename(HEDEF), os.path.getsize(HEDEF) // 1024))
