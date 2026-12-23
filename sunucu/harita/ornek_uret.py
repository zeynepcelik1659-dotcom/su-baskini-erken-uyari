# -*- coding: utf-8 -*-
"""
Ornek sehir haritasi (ornek_harita.svg) ve yol agi (ornek_harita.json) uretir.
Kendi haritanizi panelden ("Haritayi duzenle") yuklediginizde bu dosyalar yalniz "ornege don" icin kalir.
    python ornek_uret.py
"""
import json
import os

BURA = os.path.dirname(os.path.abspath(__file__))
W, H = 1200, 800

DUGUM = [  # id, ad, x, y, durak
    ("A", "A Mahallesi", 60, 430, True), ("K1", "Batı Kavşağı", 200, 430, False),
    ("AGB", "Alt geçit batı girişi", 520, 430, False), ("AGD", "Alt geçit doğu girişi", 680, 430, False),
    ("K2", "Doğu Kavşağı", 1000, 430, False), ("B", "B Merkez", 1140, 430, True),
    ("N1", "Kuzey-Batı", 200, 200, False), ("N2", "Kuzey Meydanı", 600, 200, True), ("N3", "Kuzey-Doğu", 1000, 200, False),
    ("S1", "Güney-Batı", 200, 650, False), ("S2", "Güney Meydanı", 600, 650, True), ("S3", "Güney-Doğu", 1000, 650, False),
]
KENAR = [  # id, a, b, ad, sure_dk, sensor
    ("e1", "A", "K1", "Atatürk Cd.", 1.0, None), ("e2", "K1", "AGB", "Atatürk Cd.", 1.5, None),
    ("e3", "AGB", "AGD", "Alt Geçit 1 (maket)", 0.5, "altgecit1"), ("e4", "AGD", "K2", "Atatürk Cd.", 1.5, None),
    ("e5", "K2", "B", "Atatürk Cd.", 1.0, None), ("e6", "K1", "N1", "Batı Bağlantı", 1.5, None),
    ("e7", "N1", "N2", "Kuzey Sk.", 2.0, None), ("e8", "N2", "N3", "Kuzey Sk.", 2.0, None),
    ("e9", "N3", "K2", "Doğu Bağlantı", 1.5, None), ("e10", "K1", "S1", "Batı Bağlantı", 1.5, None),
    ("e11", "S1", "S2", "Güney Sk.", 2.5, None), ("e12", "S2", "S3", "Güney Sk.", 2.5, None),
    ("e13", "S3", "K2", "Doğu Bağlantı", 1.5, None), ("e14", "N2", "S2", "Köprü Cd. (üst geçit)", 2.5, None),
]

harita = {
    "ad": "Örnek şehir: Alt Geçit 1 ve çevresi", "resim": "ornek_harita.svg", "genislik": W, "yukseklik": H,
    "dugumler": [{"id": i, "ad": a, "x": x, "y": y, "durak": d} for i, a, x, y, d in DUGUM],
    "kenarlar": [{"id": i, "a": a, "b": b, "ad": ad, "sure_dk": s, "sensor": se, "ara": []} for i, a, b, ad, s, se in KENAR],
    "baslangic": "A", "hedef": "B",
}
with open(os.path.join(BURA, "ornek_harita.json"), "w", encoding="utf-8") as f:
    json.dump(harita, f, ensure_ascii=False, indent=1)

yol = lambda x1, y1, x2, y2, w=26: (
    f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#8f99a4" stroke-width="{w}" stroke-linecap="round"/>'
    f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="#ffffff" stroke-width="2" stroke-dasharray="14 12"/>')
blok = lambda x, y, w, h: f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="6" fill="#d9d4c7"/>'
yazi = lambda x, y, s, boy=18, renk="#3d4652", a="middle", k=600: (
    f'<text x="{x}" y="{y}" font-family="Segoe UI, Arial, sans-serif" font-size="{boy}" font-weight="{k}" '
    f'fill="{renk}" text-anchor="{a}">{s}</text>')

el = [f'<rect width="{W}" height="{H}" fill="#eef1e4"/>',
      '<rect x="250" y="250" width="300" height="130" rx="14" fill="#cfe3c4"/>',
      '<path d="M0 760 C 300 720, 500 790, 800 750 S 1100 700, 1200 740 L1200 800 L0 800 Z" fill="#cfe2ef"/>']
for x, y, w, h in [(240, 90, 120, 70), (380, 90, 160, 70), (660, 90, 150, 70), (830, 90, 140, 70),
                   (240, 470, 120, 140), (380, 470, 170, 140), (660, 470, 170, 140), (850, 470, 120, 140),
                   (660, 250, 300, 130), (1040, 250, 120, 140), (1040, 480, 120, 140), (40, 250, 120, 140),
                   (40, 480, 120, 140)]:
    el.append(blok(x, y, w, h))
for x1, y1, x2, y2 in [(200, 200, 1000, 200), (200, 650, 1000, 650), (200, 200, 200, 650), (1000, 200, 1000, 650)]:
    el.append(yol(x1, y1, x2, y2, 22))
el.append(yol(40, 430, 1160, 430, 30))
# alt gecit bolumu (maket)
el.append('<rect x="510" y="408" width="180" height="44" rx="6" fill="#5b6570"/>')
el.append('<rect x="505" y="402" width="190" height="56" rx="8" fill="none" stroke="#1971c2" stroke-width="3" '
          'stroke-dasharray="8 6"/>')
# ust gecit koprusu: ana yolun ustunden gecer
el.append('<rect x="584" y="60" width="32" height="680" fill="#8f99a4"/>')
el.append('<rect x="578" y="395" width="44" height="70" fill="#b7bec6" stroke="#6b7480" stroke-width="2"/>')
el.append('<line x1="600" y1="60" x2="600" y2="740" stroke="#ffffff" stroke-width="2" stroke-dasharray="14 12"/>')
el += [yazi(400, 150, "Kuzey Mahallesi", 16),
       yazi(400, 720, "Güney Mahallesi", 16, "#3d4652"), yazi(400, 320, "Park", 15, "#4c7a3c"),
       yazi(600, 490, "ALT GEÇİT 1 (maket)", 15, "#1971c2", k=700), yazi(640, 52, "Köprü Cd. · üst geçit", 14, "#3d4652", "start"),
       yazi(820, 420, "Atatürk Cd.", 14, "#ffffff", k=600), yazi(820, 192, "Kuzey Sk.", 13, "#ffffff"),
       yazi(820, 642, "Güney Sk.", 13, "#ffffff"), yazi(1180, 790, "Örnek harita · kendi haritanızı panelden yükleyin", 12,
                                                           "#6b7480", "end", 400)]
with open(os.path.join(BURA, "ornek_harita.svg"), "w", encoding="utf-8") as f:
    f.write(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">'
            + "".join(el) + "</svg>")
print("ornek_harita.svg ve ornek_harita.json yazildi")
