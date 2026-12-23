# -*- coding: utf-8 -*-
"""
Leaflet harita kutuphanesini (1.9.4) bir kez indirip static/leaflet klasorune koyar.
Panel ve harita duzenleyici once bu yerel kopyayi kullanir; yoksa internetteki kopyaya (unpkg) gecer.
Sunum salonunda internet yoksa haritanin calismasi icin bunu onceden bir kez calistirin:
    python leaflet_indir.py
"""
import os
import urllib.request

KOK = "https://unpkg.com/leaflet@1.9.4/dist/"
HEDEF = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "leaflet")
os.makedirs(os.path.join(HEDEF, "images"), exist_ok=True)
for ad in ("leaflet.js", "leaflet.css", "images/marker-icon.png", "images/marker-icon-2x.png", "images/marker-shadow.png",
           "images/layers.png", "images/layers-2x.png"):
    with urllib.request.urlopen(KOK + ad, timeout=30) as r:
        veri = r.read()
    with open(os.path.join(HEDEF, ad), "wb") as f:
        f.write(veri)
    print("indirildi:", ad, len(veri), "bayt")
print("Tamam:", HEDEF)
