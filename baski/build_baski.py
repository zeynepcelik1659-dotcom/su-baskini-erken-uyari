"""
Su Baskini Erken Uyari Sistemi - 3D BASKILI maket (kompakt, pompasiz, 0,5 L surumunun baskiya uyarlanmis hali).

Ne yapar:
  1) Basilacak tum parcalarin STL dosyalarini uretir (stl/ klasoru). Hepsi DESTEKSIZ basilacak sekilde
     tasarlandi ve 200 x 200 mm tablaya sigar (kopru 220 mm: 220 tablada caprazlama).
  2) Baskili maketin renkli montaj modelini uretir (maket_baski.glb): basilan parcalar filament renginde,
     hazir alinanlar (kutu, tepsi, sise, kap, hortum, elektronik) eski renklerinde.
  3) Her parcanin hacmi, yuzeyi, tahmini gram ve sure bilgisini parcalar.json'a yazar (sayfa ve PDF icin).

Calistirma:  pip install trimesh manifold3d   ->   python build_baski.py
Koordinatlar 3d/build_models.py ile ayni (mm, Y yukari, on = +z). Kaynak montaj: ../3d/maket_tam.glb
"""
import json
import os
import shutil

import numpy as np
import trimesh
from trimesh.creation import box, cylinder
from trimesh.transformations import rotation_matrix, translation_matrix
from trimesh.visual import TextureVisuals
from trimesh.visual.material import PBRMaterial

BURA = os.path.dirname(os.path.abspath(__file__))
KOK = os.path.dirname(BURA)
STL = os.path.join(BURA, "stl")
os.makedirs(STL, exist_ok=True)

# ----------------------------------------------------------------- kompakt maketin olculeri (build_models.py)
x0, x1, y0, z0, z1 = -240, 60, 104, -95, 95
ix0, ix1, iz0, iz1 = -238, 58, -93, 93
taban, yol_alt, sokak, kust = 106, 109, 149, 224
xp1, xr1, xr2, xp2 = -175, -115, -65, -5
hz0, hz1 = -7, 93
kxm, KB0, KB1, US_Z = -90, -128, -52, 30
BXL, BXR, BZ, PZ = -206.5, 26.5, -23, 73
F1X, F2X = -108, -72
KX, KZ, RAF = -240, -150, 330
TOL = 0.2                                     # gecme parcalarinda bosluk (mm)

# filament renkleri (montaj modelinde)
RENK = {"gri": (112, 118, 126), "beyaz": (236, 238, 240), "siyah": (44, 46, 50), "sari": (240, 190, 30)}


def B(a, b, c, d, e, f):
    m = box(extents=(b - a, d - c, f - e))
    m.apply_translation(((a + b) / 2, (c + d) / 2, (e + f) / 2))
    return m


def C(r, h, eksen="y", merkez=(0, 0, 0), n=48):
    m = cylinder(radius=r, height=h, sections=n)
    if eksen == "y":
        m.apply_transform(rotation_matrix(-np.pi / 2, (1, 0, 0)))
    elif eksen == "x":
        m.apply_transform(rotation_matrix(np.pi / 2, (0, 1, 0)))
    m.apply_translation(merkez)
    return m


def prizma_xy(noktalar, za, zb):
    """x-y duzlemindeki DISBUKEY cokgeni z boyunca uzatir."""
    p = [(x, y, z) for x, y in noktalar for z in (za, zb)]
    return trimesh.convex.convex_hull(np.array(p, float))


def U(lst):
    return trimesh.boolean.union(lst, engine="manifold")


def F(a, lst):
    return trimesh.boolean.difference([a] + list(lst), engine="manifold")


def tup(dis, ic_bosluk, y_a, y_b, x_c, z_c, a=20.0, et=2.4):
    """a x a kare boru (ici bos), y_a..y_b arasi."""
    return F(B(x_c - a / 2, x_c + a / 2, y_a, y_b, z_c - a / 2, z_c + a / 2),
             [B(x_c - a / 2 + et, x_c + a / 2 - et, y_a - 1, y_b + 1, z_c - a / 2 + et, z_c + a / 2 - et)])


# ================================================================ PARCALAR (montaj koordinatinda)
def yol_sol():
    platform = B(ix0 + 0.5, xp1, taban, sokak, iz0 + 0.5, iz1 - 0.5)
    rampa = prizma_xy([(xp1, taban), (xr1 - 0.15, taban), (xr1 - 0.15, yol_alt), (xp1, sokak)], hz0, iz1 - 0.5)
    arka = B(xp1 - 1, xr1 - 0.15, taban, sokak, iz0 + 0.5, hz0)
    m = U([platform, rampa, arka])
    oyuk = [B(-178, -122, sokak - 2.5, sokak + 1, -52, -10)]                       # yagmur sensoru cebi
    oyuk += [B(x - 2, x + 2, sokak - 2.5, sokak + 1, -12, hz0 + 1) for x in (-162, -138)]   # cep -> hendek kanallari
    oyuk += [C(1.25, 14, "y", (BXL + dx, sokak - 5, BZ)) for dx in (-20.5, 20.5)]  # bariyer kutusu vida pilotlari
    oyuk += [C(4.2, 14, "y", (BXL, sokak - 5, PZ))]                                # trafik isigi soketi
    return F(m, oyuk)


def yol_orta():
    plaka = B(xr1 + 0.15, xr2 - 0.15, taban, yol_alt, hz0, iz1 - 0.5)
    arka = B(xr1 + 0.15, xr2 - 0.15, taban, sokak, iz0 + 0.5, hz0 + 0.01)
    return F(U([plaka, arka]), [C(4, 12, "y", (kxm - 10, yol_alt, 8))])           # tahliye eki deligi


def yol_sag():
    platform = B(xp2, ix1 - 0.5, taban, sokak, iz0 + 0.5, iz1 - 0.5)
    rampa = prizma_xy([(xr2 + 0.15, taban), (xp2, taban), (xp2, sokak), (xr2 + 0.15, yol_alt)], hz0, iz1 - 0.5)
    arka = B(xr2 + 0.15, xp2 + 1, taban, sokak, iz0 + 0.5, hz0)
    m = U([platform, rampa, arka])
    oyuk = [C(1.25, 14, "y", (BXR + dx, sokak - 5, BZ)) for dx in (-20.5, 20.5)]
    oyuk += [C(4.2, 14, "y", (BXR, sokak - 5, PZ))]
    return F(m, oyuk)


def kopru():
    tabliye = B(KB0, KB1, kust, kust + 8, z0 - 15, z1 + 15)
    korkuluk = [B(KB0, KB0 + 4, kust + 8, kust + 20, z0 - 15, z1 + 15), B(KB1 - 4, KB1, kust + 8, kust + 20, z0 - 15, z1 + 15)]
    m = U([tabliye] + korkuluk)
    oyuk = [B(sx - 11, sx + 11, kust - 0.1, kust + 3.6, iz1 - 4.5, z1 + 5) for sx in (F1X, F2X)]   # samandira askisi ceplri
    oyuk += [C(1.6, 20, "y", (kxm + dx, kust + 4, US_Z)) for dx in (-31, 31)]       # HC-SR04 tutucu vidalari
    return F(m, oyuk)


def oled_cercevesi():
    plaka = B(kxm - 17, kxm + 17, kust - 22, kust + 8, z1 + 15.2, z1 + 17.2)
    kol = B(kxm - 17, kxm + 17, kust + 8, kust + 10, z1 + 3, z1 + 17.2)
    m = U([plaka, kol])
    oyuk = [B(kxm + sx * 11.5 - 1.75, kxm + sx * 11.5 + 1.75, kust - 7 + sy * 11.5 - 1.75, kust - 7 + sy * 11.5 + 1.75,
              z1 + 15, z1 + 18) for sx in (-1, 1) for sy in (-1, 1)]               # M2 icin ayarli pencereler
    oyuk += [B(kxm - 5, kxm + 5, kust + 4, kust + 11, z1 + 15, z1 + 18)]            # kablo yarigi
    return F(m, oyuk)


def trafik_isigi(bx, yon):
    gov = B(bx - 7, bx + 7, sokak + 55, sokak + 95, PZ - 6, PZ + 6)
    gecis = trimesh.convex.convex_hull(np.vstack([C(4, 0.2, "y", (bx, sokak + 49, PZ)).vertices,
                                                  B(bx - 7, bx + 7, sokak + 55, sokak + 55.2, PZ - 6, PZ + 6).vertices]))
    direk = C(4, 67, "y", (bx, sokak + 21.5, PZ))                                   # 12 mm sokete girer
    m = U([gov, gecis, direk])
    arka_x = bx - yon * 8
    oyuk = [B(min(arka_x, bx + yon * 5.4), max(arka_x, bx + yon * 5.4), sokak + 57, sokak + 93.4, PZ - 4.4, PZ + 4.4)]
    oyuk += [C(2.6, 5, "x", (bx + yon * 6, sokak + h, PZ)) for h in (64, 75, 86)]   # 5 mm LED delikleri
    oyuk += [C(2.5, 80, "y", (bx, sokak + 18, PZ))]                                  # kablo kanali
    oyuk += [B(min(bx, bx + yon * 5), max(bx, bx + yon * 5), sokak + 3, sokak + 9, PZ - 1.5, PZ + 1.5)]   # kablo cikisi
    return F(m, oyuk)


PX, PZK = -285, -150                                  # kule direginin ekseni (sisenin solunda)


def kule_taban():
    taban_p = B(-299, -199, 4, 10, -195, -105)
    yaka = F(B(PX - 13, PX + 13, 10, 30, PZK - 13, PZK + 13),
             [B(PX - 10.2, PX + 10.2, 9, 31, PZK - 10.2, PZK + 10.2)])
    m = U([taban_p, yaka])
    return F(m, [C(1.75, 20, "y", (x, 7, z)) for x in (-292, -206) for z in (-188, -112)])


def kule_direk(y_a):
    return tup(None, None, y_a, y_a + 160, PX, PZK)


def kule_baglanti():
    return B(PX - 7.5, PX + 7.5, 155, 185, PZK - 7.5, PZK + 7.5)


def sise_rafi():
    plaka = B(-299, -199, RAF, RAF + 5, -195, -105)
    yaka = F(B(PX - 13, PX + 13, RAF - 15, RAF + 0.01, PZK - 13, PZK + 13),
             [B(PX - 10.2, PX + 10.2, RAF - 16, RAF, PZK - 10.2, PZK + 10.2)])
    return U([plaka, yaka])


def sise_halkasi():
    return F(C(36, 15, "y", (KX, RAF + 12.5, KZ), 96), [C(33.3, 17, "y", (KX, RAF + 12.5, KZ), 96)])


def musluk_askisi():
    tab = B(-254, -226, RAF - 3, RAF, -116, -105.5)
    plaka = B(-254, -226, 284, RAF, -108, -105.5)
    m = U([tab, plaka])
    return F(m, [B(x - 1.5, x + 1.5, y - 3, y + 3, -109, -104) for x in (-248, -232) for y in (300, 312)])


CAMX, CAMZ = kxm, -178


def kamera_diregi():
    taban_p = B(CAMX - 25, CAMX + 25, 4, 9, -199, -149)
    direk = tup(None, None, 9, 215, CAMX, CAMZ)
    return F(U([taban_p, direk]), [C(1.75, 20, "y", (CAMX + x, 6, CAMZ + z)) for x in (-18, 18) for z in (-14, 18)])


def kamera_tablasi():
    yaka = F(B(CAMX - 13, CAMX + 13, 203, 217, CAMZ - 13, CAMZ + 13),
             [B(CAMX - 10.2, CAMX + 10.2, 202, 215, CAMZ - 10.2, CAMZ + 10.2)])
    plaka = B(CAMX - 22, CAMX + 22, 217, 220, CAMZ - 12, CAMZ + 28)
    m = U([yaka, plaka])
    oyuk = [C(3.3, 8, "y", (CAMX, 218.5, CAMZ + 12))]                                # 1/4" vida
    oyuk += [B(CAMX + s * 17 - 1.5, CAMX + s * 17 + 1.5, 216, 221, CAMZ + 4, CAMZ + 20) for s in (-1, 1)]   # kablo bagi
    return F(m, oyuk)


EX0, EX1, EZ0, EZ1, EY0, EH = 90, 220, 45, 165, 120, 50
DIREK = [(EX0 + 8, EZ0 + 8), (EX1 - 8, EZ0 + 8), (EX0 + 8, EZ1 - 8), (EX1 - 8, EZ1 - 8)]


def elektronik_kutusu():
    dis = B(EX0, EX1, EY0, EY0 + EH, EZ0, EZ1)
    ic = B(EX0 + 2.2, EX1 - 2.2, EY0 + 2.4, EY0 + EH + 1, EZ0 + 2.2, EZ1 - 2.2)
    m = F(dis, [ic])
    direkler = [B(x - 8, x + 8, EY0, EY0 + EH - 2, z - 8, z + 8) for x, z in DIREK]
    ayak_alt = [C(3.5, 6, "y", (x, EY0 + 5, z)) for x, z in ((168, 63), (212, 63), (168, 127), (212, 127))]
    m = U([m] + direkler + ayak_alt)
    oyuk = [C(1.3, 12, "y", (x, EY0 + EH - 6, z)) for x, z in DIREK]                 # kapak vidalari (M3)
    oyuk += [B(x - 6.2, x + 6.2, EY0 - 0.1, EY0 + 8, z - 6.2, z + 6.2) for x, z in DIREK]   # ayak soketleri
    oyuk += [C(1.3, 10, "y", (x, EY0 + 6, z)) for x, z in ((168, 63), (212, 63), (168, 127), (212, 127))]  # kart M3
    oyuk += [B(EX0 - 1, EX0 + 3, EY0 + 2.4, EY0 + 12.4, zc - 6, zc + 6) for zc in (75, 105, 135)]   # kablo girisleri
    oyuk += [B(112, 128, EY0 + 5, EY0 + 13, EZ1 - 3, EZ1 + 1)]                     # USB
    oyuk += [B(180.4, 199.6, EY0 + 18.5, EY0 + 31.5, EZ0 - 1, EZ0 + 3)]            # KCD1 anahtar
    oyuk += [C(4.25, 6, "z", (155, EY0 + 25, EZ0 + 1))]                              # DC099 panel soketi (M8) / adaptor kablosu
    return F(m, oyuk)


def elektronik_kapak():
    p = B(EX0, EX1, EY0 + EH, EY0 + EH + 2, EZ0, EZ1)
    oyuk = [C(1.7, 6, "y", (x, EY0 + EH + 1, z)) for x, z in DIREK]
    oyuk += [B(x - 1.5, x + 1.5, EY0 + EH - 1, EY0 + EH + 3, 75, 135) for x in range(115, 200, 10)]   # havalandirma
    return F(p, oyuk)


def raf_ayagi(x, z):
    return B(x - 6, x + 6, 4, EY0 + 7.8, z - 6, z + 6)


KAIDE_AYAK = [(x, z) for x in (x0 + 10, kxm, x1 - 10) for z in (z0 + 10, z1 - 10)]


def kaide_ayagi(x, z):
    return F(B(x - 15, x + 15, 4, y0 - 5, z - 15, z + 15), [B(x - 12.6, x + 12.6, 3, y0, z - 12.6, z + 12.6)])


def araba(cx, cy, cz, aci_z=0.0, aci_y=0.0):
    m = U([B(-22, 22, 2, 11, -9, 9), B(-11, 11, 11, 17, -8, 8)] +
          [C(4, 3, "z", (x, 4, z)) for x in (-14, 14) for z in (-9.5, 9.5)])
    m.apply_transform(translation_matrix((cx, cy, cz)) @ rotation_matrix(aci_y, (0, 1, 0)) @
                      rotation_matrix(aci_z, (0, 0, 1)))
    return m


# --- yalniz baski koordinatinda tasarlanan kucuk parcalar (Z yukari)
def hortum_klipsi():
    halka = F(C(5, 6, "z", (0, 0, 3)), [C(3.15, 8, "z", (0, 0, 3)), B(0, 6, -2.3, 2.3, -1, 7)])
    tab = F(B(-16, -4.5, -5, 5, 0, 2), [C(1.7, 4, "z", (-11, 0, 1))])
    return U([halka, tab])


def kablo_klipsi():
    u = F(B(0, 8.4, 0, 14, 0, 8), [B(2, 6.4, 2, 15, -1, 9)])                         # 2 mm duvar icin 4,4 mm U
    halka = F(C(5.5, 8, "z", (14, 6, 4)), [C(3.5, 10, "z", (14, 6, 4)), B(16, 20, 4.5, 7.5, -1, 9)])
    return U([u, B(8.4, 10, 0, 10, 0, 8), halka])


# ================================================================ STL: baski yonu
def yatir(m, yukari):
    """Montajdaki 'yukari' ekseni baskida +Z olacak sekilde cevirir, tablaya oturtur, ortalar."""
    m = m.copy()
    v = {"+x": (1, 0, 0), "-x": (-1, 0, 0), "+y": (0, 1, 0), "-y": (0, -1, 0), "+z": (0, 0, 1), "-z": (0, 0, -1)}[yukari]
    m.apply_transform(trimesh.geometry.align_vectors(v, (0, 0, 1)))
    lo, hi = m.bounds
    m.apply_translation((-(lo[0] + hi[0]) / 2, -(lo[1] + hi[1]) / 2, -lo[2]))
    return m


# (dosya, adet, renk, montaj parcasi, baski yonu)
PARCA = [
    ("yol_modulu_sol", 1, "gri", yol_sol(), "+y"),
    ("yol_modulu_orta", 1, "gri", yol_orta(), "+y"),
    ("yol_modulu_sag", 1, "gri", yol_sag(), "+y"),
    ("kopru", 1, "beyaz", kopru(), "+y"),
    ("oled_cercevesi", 1, "siyah", oled_cercevesi(), "-z"),
    ("trafik_isigi", 2, "siyah", trafik_isigi(BXR, 1), "+y"),
    ("kule_taban", 1, "beyaz", kule_taban(), "+y"),
    ("kule_direk", 2, "beyaz", kule_direk(10), "+y"),
    ("kule_baglanti", 1, "beyaz", kule_baglanti(), "+y"),
    ("sise_rafi", 1, "beyaz", sise_rafi(), "-y"),
    ("sise_halkasi", 1, "beyaz", sise_halkasi(), "+y"),
    ("musluk_askisi", 1, "beyaz", musluk_askisi(), "-z"),
    ("kamera_diregi", 1, "beyaz", kamera_diregi(), "+y"),
    ("kamera_tablasi", 1, "beyaz", kamera_tablasi(), "-y"),
    ("elektronik_kutusu", 1, "siyah", elektronik_kutusu(), "+y"),
    ("elektronik_kapak", 1, "siyah", elektronik_kapak(), "-y"),
    ("raf_ayagi", 4, "siyah", raf_ayagi(*DIREK[0]), "+y"),
    ("kaide_ayagi", 6, "gri", kaide_ayagi(*KAIDE_AYAK[0]), "+y"),
    ("hortum_klipsi", 8, "beyaz", hortum_klipsi(), None),
    ("kablo_klipsi", 6, "gri", kablo_klipsi(), None),
    ("araba", 3, "sari", araba(0, 0, 0), "+y"),
]
# mevcut 7 parca (3d/ klasorunden kopyalanir; zaten baski yonunde)
ESKI = [("bariyer_kutusu", 2, "sari"), ("bariyer_kol", 2, "beyaz"), ("hcsr04_tutucu", 1, "siyah"),
        ("samandira_askisi", 2, "beyaz"), ("samandira_rafi", 2, "beyaz"), ("yagmur_basligi", 1, "beyaz"),
        ("tahliye_izgarasi", 1, "siyah")]

YOGUNLUK = 1.27e-3          # PETG g/mm3


def tahmin(m, dolgu):
    """Kaba gram tahmini: 1 mm kabuk (3 duvar, 4 alt/ust kat) + kalan hacim x dolgu orani."""
    kabuk = min(m.volume, m.area * 1.0)
    return YOGUNLUK * (kabuk + max(0.0, m.volume - kabuk) * dolgu)


DOLGU = {"yol_modulu_sol": 0.10, "yol_modulu_orta": 0.10, "yol_modulu_sag": 0.10, "kopru": 0.20,
         "kaide_ayagi": 0.20, "raf_ayagi": 0.20, "kule_baglanti": 0.40, "araba": 0.15}

bilgi = []
for ad, adet, renk, m, yon in PARCA:
    s = m if yon is None else yatir(m, yon)
    s.export(os.path.join(STL, ad + ".stl"))
for ad, adet, renk in ESKI:
    shutil.copy(os.path.join(KOK, "3d", ad + ".stl"), os.path.join(STL, ad + ".stl"))
for ad, adet, renk in [(p[0], p[1], p[2]) for p in PARCA] + ESKI:
    s = trimesh.load(os.path.join(STL, ad + ".stl"))
    g = tahmin(s, DOLGU.get(ad, 0.25))
    bilgi.append(dict(ad=ad, adet=adet, renk=renk, olcu=[round(float(v), 1) for v in s.extents],
                      hacim_cm3=round(s.volume / 1000, 1), gram=round(g, 1), toplam_gram=round(g * adet, 1),
                      sizdirmaz=bool(s.is_watertight), dolgu=int(DOLGU.get(ad, 0.25) * 100)))
    print(f"{ad:20s} x{adet}  {renk:5s}  olcu {np.round(s.extents, 1).tolist()}  ~{g:5.0f} g  "
          f"sizdirmaz={s.is_watertight}")
json.dump(bilgi, open(os.path.join(BURA, "parcalar.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
renk_top = {}
for b in bilgi:
    renk_top[b["renk"]] = renk_top.get(b["renk"], 0) + b["toplam_gram"]
print("renge gore gram:", {k: round(v) for k, v in renk_top.items()}, "toplam", round(sum(renk_top.values())))

# ================================================================ MONTAJ MODELI (maket_baski.glb)
sahne = trimesh.load(os.path.join(KOK, "3d", "maket_tam.glb"))
for ad in ("rampa_dolgusu_strafor", "arka_kaldirim_dolgu", "yol_asfalt_forex", "ust_gecit_koprusu", "oled_levha",
           "trafik_isigi_sol_direk", "trafik_isigi_sag_direk", "yagis_kulesi", "kamera_diregi", "elektronik_rafi",
           "proje_kutusu", "kaide_ayaklari", "araba_rampada", "araba_rampada_tekerler", "araba_koprude",
           "araba_koprude_tekerler", "araba_sag_rampada", "araba_sag_rampada_tekerler"):
    sahne.delete_geometry(ad)


def kaydir(dugum, d):
    T, _ = sahne.graph[dugum]
    sahne.graph.update(frame_from=sahne.graph.base_frame, frame_to=dugum, matrix=translation_matrix(d) @ T)


for n in ("kamera_govde", "kamera_lens"):
    kaydir(n, (0, 8, 0))                       # kamera yeni tablanin ustunde
kaydir("led_aydinlatma", (0, -6, 0))           # LED serit kameranin ustune yapisik
for n in ("oled_ekran", "oled_yuz"):
    kaydir(n, (0, 0, 2.4))                     # OLED karti cercevenin onunde


def malz(renk):
    r, g, b = RENK[renk]
    return PBRMaterial(name="baski_" + renk, baseColorFactor=[r / 255, g / 255, b / 255, 1.0], metallicFactor=0.0,
                       roughnessFactor=0.55, doubleSided=True)


def ekle(ad, m, renk):
    m = m.copy()
    m.visual = TextureVisuals(material=malz(renk))
    sahne.add_geometry(m, node_name=ad, geom_name=ad)


ekle("yol_modulu_sol", yol_sol(), "gri")
ekle("yol_modulu_orta", yol_orta(), "gri")
ekle("yol_modulu_sag", yol_sag(), "gri")
ekle("kopru_baski", kopru(), "beyaz")
ekle("oled_cercevesi", oled_cercevesi(), "siyah")
ekle("trafik_isigi_sol", trafik_isigi(BXL, -1), "siyah")
ekle("trafik_isigi_sag", trafik_isigi(BXR, 1), "siyah")
ekle("kule_taban", kule_taban(), "beyaz")
ekle("kule_direkleri", U([kule_direk(10), kule_direk(170)]), "beyaz")
ekle("sise_rafi", sise_rafi(), "beyaz")
ekle("sise_halkasi", sise_halkasi(), "beyaz")
ekle("musluk_askisi", musluk_askisi(), "beyaz")
ekle("kamera_diregi_baski", kamera_diregi(), "beyaz")
ekle("kamera_tablasi", kamera_tablasi(), "beyaz")
ekle("elektronik_kutusu", elektronik_kutusu(), "siyah")
ekle("raf_ayaklari", U([raf_ayagi(x, z) for x, z in DIREK]), "siyah")
ekle("kaide_ayaklari_baski", U([kaide_ayagi(x, z) for x, z in KAIDE_AYAK]), "gri")
aci = np.arctan2(40, 60)
ekle("araba_rampada", araba((xp1 + xr1) / 2, (sokak + yol_alt) / 2 - 2, 25, -aci), "sari")
ekle("araba_koprude", araba(kxm, kust + 6, 60, 0, np.pi / 2), "sari")
ekle("araba_sag_rampada", araba((xp2 + xr2) / 2, (sokak + yol_alt) / 2 - 2, 25, aci), "sari")
for n, d in (("bariyer_sol_govde", "sari"), ("bariyer_sag_govde", "sari"), ("hcsr04_tutucu_baski", "siyah"),
             ("tahliye_izgarasi", "siyah"), ("samandira_askisi_1", "beyaz"), ("samandira_askisi_2", "beyaz"),
             ("yagmur_basligi", "beyaz")):
    sahne.geometry[n].visual = TextureVisuals(material=malz(d))
kap = elektronik_kapak()
kap.apply_translation((0, 40, 0))             # kapak kaldirilmis: icerisi gorunsun
ekle("elektronik_kapak", kap, "siyah")
sahne.export(os.path.join(BURA, "maket_baski.glb"))
print("maket_baski.glb:", len(sahne.graph.nodes_geometry), "dugum")
