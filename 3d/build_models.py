"""
Su Baskini Erken Uyari Sistemi - parametrik 3D model ureticisi (KOMPAKT, POMPASIZ / yercekimli surum).

Kompakt maket: 30 x 19 x 12 cm seffaf kutu, 0,5 L'lik Mariotte sisesi yeter.
Su yalniz yol boyunca acilan 10 cm genisligindeki hendekte (alt gecitte) birikir:
    15 mm (uyari) = 0,11 L,   30 mm (kritik) = 0,29 L.

Su yolu: 0,5 L yagis sisesi (Mariotte) -> akvaryum hava ayar vanasi -> 4 mm silikon hortum -> yagmur basligi
         (altinda egik yagmur sensoru) -> sol rampa -> alt gecit -> tahliye izgarasi -> tabandaki 4 mm duz ek
         -> tahliye vanasi -> toplama kabi -> (deneyler arasinda elle) sise.

Cikti:
  maket_tam.glb          Tum maketin renkli montaj modeli (Blender, Windows 3D Viewer, web)
  bariyer_kol.stl        3D baski (x2): 80 mm bariyer kolu (servo kolu yapistirma cebi ile)
  bariyer_kutusu.stl     3D baski (x2): SG90/MG90S servo yuvasi
  hcsr04_tutucu.stl      3D baski: ultrasonik sensor tutucu (kopru altina vidalanir)
  samandira_askisi.stl   3D baski (x2): kutu on duvarina takilan 110 mm aski; M4 vida icin dikey ayar yarigi
  samandira_rafi.stl     3D baski (x2): askiya M4 ile baglanan L raf; mini samandiranin M8 govdesi icin 8,5 mm delik
  yagmur_basligi.stl     3D baski: 62 x 48 x 25 mm delikli yagmur tavasi; yagmur sensorunun ustune oturur
  tahliye_izgarasi.stl   3D baski: 25 mm izgara; tahliye ekinin agzina gecer

Calistirma:  pip install trimesh manifold3d   ->   python build_models.py
Birim: milimetre. Montaj modelinde Y ekseni yukari bakar (glTF standardi). On (izleyici) = +z, arka = -z.
Olculeri degistirmek icin asagidaki PARAMETRELER bolumunu duzenleyin.
"""
import os
import numpy as np
import trimesh
from trimesh.creation import box, cylinder, icosphere
from trimesh.transformations import rotation_matrix, translation_matrix
from trimesh.visual.material import PBRMaterial
from trimesh.visual import TextureVisuals

OUT = os.path.dirname(os.path.abspath(__file__))

# ----------------------------------------------------------------- PARAMETRELER
TEPSI = (600, 400)            # tasma tepsisi ic olcusu (x, z)
KUTU = (300, 120, 190)        # seffaf kutu dis olcusu (x uzunluk, y yukseklik, z derinlik)
KUTU_MERKEZ_X = -90           # kutunun tepsi uzerindeki x konumu
DUVAR = 2                     # kutu et kalinligi (2 mm seffaf PET/akrilik)
YOL_KALINLIK = 3              # Forex yol plakasi
SOKAK_YUKSEKLIK = 40          # sokak seviyesinin alt gecit yol yuzeyine gore yuksekligi
PLATFORM_L = 63               # kutu icindeki sokak platformu uzunlugu (x)
RAMPA_L = 60                  # rampa yatay uzunlugu
HENDEK_Z = (-7, 93)           # suyun biriktigi hendek (alt gecit) z araligi; arkasi sokak seviyesinde XPS kaldirim
SERIT_Z = (-5, 55)            # arac yolu (60 mm); onundeki 38 mm seritte samandiralar ve cetvel durur
US_Z = 30                     # ultrasonik sensorun z konumu (isini hendek duvarlarina ve samandiralara degmez)
KOPRU_GENISLIK = 76           # ust gecit tabliyesi (x)
UYARI_MM, KRITIK_MM = 15, 30  # su derinligi esikleri (maket olcegi)
SU_GOSTERIM_MM = 22           # GLB icindeki ornek su derinligi
KAIDE_H = 100                 # kaide yuksekligi: tahliye suyu alcaktaki toplama kabina yercekimiyle aksin
SISE = (32.5, 200)            # 0,5 L PET sise: yaricap, govde yuksekligi
# -----------------------------------------------------------------------------


def mat(name, rgba, alpha_mode=None, metal=0.0, rough=0.7):
    r, g, b, a = rgba
    return PBRMaterial(name=name, baseColorFactor=[r / 255, g / 255, b / 255, a / 255],
                       metallicFactor=metal, roughnessFactor=rough,
                       alphaMode=alpha_mode or ("BLEND" if a < 255 else "OPAQUE"),
                       doubleSided=True)


MAT = {
    "tepsi": mat("tepsi", (70, 76, 84, 255)),
    "taban": mat("taban", (196, 164, 120, 255)),
    "seffaf": mat("seffaf_kutu", (200, 225, 240, 70), rough=0.1),
    "asfalt": mat("asfalt", (58, 60, 64, 255), rough=0.9),
    "serit": mat("serit", (245, 245, 240, 255)),
    "kopru": mat("beton", (176, 176, 170, 255)),
    "kopuk": mat("kopuk_dolgu", (215, 210, 196, 255)),
    "su": mat("su", (40, 120, 220, 150), rough=0.05),
    "rezervuar": mat("rezervuar", (60, 90, 120, 200)),
    "sari": mat("sari", (240, 190, 30, 255)),
    "kirmizi": mat("kirmizi", (210, 40, 40, 255)),
    "beyaz": mat("beyaz", (240, 240, 240, 255)),
    "siyah": mat("siyah", (25, 25, 28, 255)),
    "yesil": mat("yesil", (40, 170, 70, 255)),
    "pcb_mavi": mat("pcb_mavi", (20, 80, 160, 255)),
    "pcb_siyah": mat("pcb_siyah", (30, 30, 30, 255)),
    "metal": mat("metal", (190, 195, 200, 255), metal=0.8, rough=0.3),
    "hortum": mat("hortum", (230, 235, 240, 220)),
    "kutu_gri": mat("proje_kutusu", (150, 155, 160, 120)),
    "pompa": mat("pompa", (30, 30, 35, 255)),
    "araba1": mat("araba_kirmizi", (200, 30, 40, 255)),
    "araba2": mat("araba_mavi", (30, 90, 200, 255)),
    "araba3": mat("araba_sari", (230, 180, 20, 255)),
    "isik_k": mat("isik_kirmizi", (120, 20, 20, 255)),
    "isik_s": mat("isik_sari", (120, 95, 10, 255)),
    "isik_y": mat("isik_yesil", (20, 110, 40, 255)),
    "ekran": mat("oled", (20, 40, 90, 255)),
    "led": mat("led_isik", (255, 250, 230, 255)),
}


def B(x0, x1, y0, y1, z0, z1):
    m = box(extents=(x1 - x0, y1 - y0, z1 - z0))
    m.apply_translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
    return m


def C(r, h, axis="y", center=(0, 0, 0), sections=40):
    m = cylinder(radius=r, height=h, sections=sections)  # z ekseni boyunca
    if axis == "y":
        m.apply_transform(rotation_matrix(-np.pi / 2, (1, 0, 0)))
    elif axis == "x":
        m.apply_transform(rotation_matrix(np.pi / 2, (0, 1, 0)))
    m.apply_translation(center)
    return m


def S(r, center):
    m = icosphere(subdivisions=2, radius=r)
    m.apply_translation(center)
    return m


def prizma(x_yuksek, x_alcak, y_alt, y_ust, z0, z1):
    """Ucgen prizma: x_yuksek ucunda y_ust'e cikan, x_alcak ucunda y_alt'a inen rampa dolgusu."""
    v = np.array([
        [x_yuksek, y_alt, z0], [x_alcak, y_alt, z0], [x_yuksek, y_ust, z0],
        [x_yuksek, y_alt, z1], [x_alcak, y_alt, z1], [x_yuksek, y_ust, z1],
    ], dtype=float)
    f = np.array([[0, 1, 2], [3, 5, 4], [0, 3, 4], [0, 4, 1], [0, 2, 5], [0, 5, 3], [1, 4, 5], [1, 5, 2]])
    m = trimesh.Trimesh(v, f, process=True)
    m.fix_normals()
    return m


def boru(noktalar, r=5):
    """Nokta listesinden hortum (silindir parcalari + dirsek kureleri)."""
    parcalar = []
    for a, b in zip(noktalar[:-1], noktalar[1:]):
        a, b = np.array(a, float), np.array(b, float)
        d = b - a
        L = np.linalg.norm(d)
        m = cylinder(radius=r, height=L, sections=20)
        m.apply_transform(trimesh.geometry.align_vectors((0, 0, 1), d / L))
        m.apply_translation((a + b) / 2)
        parcalar.append(m)
    for p in noktalar[1:-1]:
        parcalar.append(S(r, p))
    return trimesh.util.concatenate(parcalar)


def gorsel(m, anahtar):
    m = m.copy()
    m.visual = TextureVisuals(material=MAT[anahtar])
    return m


sahne = trimesh.Scene()


def ekle(ad, parcalar, anahtar, T=None):
    m = trimesh.util.concatenate(parcalar) if isinstance(parcalar, list) else parcalar
    sahne.add_geometry(gorsel(m, anahtar), node_name=ad, geom_name=ad,
                       transform=T if T is not None else np.eye(4))


def bakis(merkez, hedef):
    """Yerel +x eksenini merkezden hedefe cevirir, yerel +y yukari kalir."""
    f = np.array(hedef, float) - np.array(merkez, float)
    f /= np.linalg.norm(f)
    r = np.cross(f, (0, 1, 0))
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    T = np.eye(4)
    T[:3, 0], T[:3, 1], T[:3, 2] = f, u, np.cross(f, u)
    T[:3, 3] = merkez
    return T


# ------------------------------------------------------------------ geometri
tx, tz = TEPSI
ekle("tasma_tepsisi", [B(-tx / 2 - 6, tx / 2 + 6, 0, 4, -tz / 2 - 6, tz / 2 + 6),
                       B(-tx / 2 - 6, -tx / 2, 4, 30, -tz / 2 - 6, tz / 2 + 6),
                       B(tx / 2, tx / 2 + 6, 4, 30, -tz / 2 - 6, tz / 2 + 6),
                       B(-tx / 2, tx / 2, 4, 30, -tz / 2 - 6, -tz / 2),
                       B(-tx / 2, tx / 2, 4, 30, tz / 2, tz / 2 + 6)], "tepsi")

kx, ky, kz = KUTU
x0, x1 = KUTU_MERKEZ_X - kx / 2, KUTU_MERKEZ_X + kx / 2
y0 = 4 + KAIDE_H                           # kutu kaidenin ustune oturur (tepsi tabani 4 mm)
z0, z1 = -kz / 2, kz / 2
kxm = KUTU_MERKEZ_X

# Kaide: 5 mm Forex tabla + 6 XPS ayak (30 x 30); tablada tahliye eki icin 7 mm delik
ekle("kaide_tabla", [B(x0 - 5, x1 + 5, y0 - 5, y0, z0 - 5, z1 + 5)], "beyaz")
ekle("kaide_ayaklari", [B(x - 15, x + 15, 4, y0 - 5, z - 15, z + 15)
                        for x in (x0 + 10, kxm, x1 - 10) for z in (z0 + 10, z1 - 10)], "kopuk")
ekle("seffaf_alt_gecit_kutusu", [B(x0, x1, y0, y0 + DUVAR, z0, z1),
                                 B(x0, x0 + DUVAR, y0, y0 + ky, z0, z1), B(x1 - DUVAR, x1, y0, y0 + ky, z0, z1),
                                 B(x0, x1, y0, y0 + ky, z0, z0 + DUVAR), B(x0, x1, y0, y0 + ky, z1 - DUVAR, z1)],
     "seffaf")

ix0, ix1 = x0 + DUVAR, x1 - DUVAR          # ic x sinirlari
iz0, iz1 = z0 + DUVAR, z1 - DUVAR
taban = y0 + DUVAR                         # kutu ic tabani
yol_alt = taban + YOL_KALINLIK             # alt gecit yol yuzeyi (derinlik sifiri)
sokak = yol_alt + SOKAK_YUKSEKLIK          # sokak seviyesi
hz0, hz1 = HENDEK_Z

# yol dilimleri (x)
xp1 = ix0 + PLATFORM_L
xr1 = xp1 + RAMPA_L
xr2 = ix1 - PLATFORM_L - RAMPA_L
xp2 = ix1 - PLATFORM_L
sz0, sz1 = SERIT_Z
szm = (sz0 + sz1) / 2

# XPS dolgular: iki platform (tum genislik), iki rampa (hendek genisliginde), arka kaldirim (hendegin arkasi)
dolgu = [B(ix0, xp1, taban, sokak - YOL_KALINLIK, iz0, iz1), B(xp2, ix1, taban, sokak - YOL_KALINLIK, iz0, iz1),
         prizma(xp1, xr1, taban, sokak - YOL_KALINLIK, hz0, hz1), prizma(xp2, xr2, taban, sokak - YOL_KALINLIK, hz0, hz1)]
ekle("rampa_dolgusu_strafor", dolgu, "kopuk")
ekle("arka_kaldirim_dolgu", [B(xp1, xp2, taban, sokak, iz0, hz0)], "kopuk")

# Yol yuzeyleri (3 mm Forex, antrasit): platformlar, rampalar, alt gecit tabani
aci = np.arctan2(SOKAK_YUKSEKLIK, RAMPA_L)
L_r = np.hypot(SOKAK_YUKSEKLIK, RAMPA_L)
HG = hz1 - hz0


def rampa_yuzeyi(x_ust, x_alt, isaret):
    m = box(extents=(L_r, YOL_KALINLIK, HG))
    m.apply_transform(rotation_matrix(isaret * aci, (0, 0, 1)))
    m.apply_translation(((x_ust + x_alt) / 2, (sokak + yol_alt) / 2 - YOL_KALINLIK / 2, (hz0 + hz1) / 2))
    return m


yol = [B(ix0, xp1, sokak - YOL_KALINLIK, sokak, iz0, iz1), B(xp2, ix1, sokak - YOL_KALINLIK, sokak, iz0, iz1),
       B(xr1, xr2, taban, yol_alt, hz0, hz1),
       rampa_yuzeyi(xp1, xr1, -1), rampa_yuzeyi(xp2, xr2, 1)]
ekle("yol_asfalt_forex", yol, "asfalt")

# Serit boyasi: orta kesik cizgi ve sag kenar cizgisi (alt gecit tabani ve platformlar)
serit = [B(x, x + 9, yol_alt, yol_alt + 0.6, szm - 1, szm + 1) for x in np.arange(xr1 + 4, xr2 - 8, 16)]
serit += [B(xr1, xr2, yol_alt, yol_alt + 0.6, sz1 - 1, sz1 + 1)]
for xa, xb in ((ix0 + 4, xp1 - 4), (xp2 + 4, ix1 - 4)):
    serit += [B(x, x + 9, sokak, sokak + 0.6, szm - 1, szm + 1) for x in np.arange(xa, xb - 8, 16)]
    serit += [B(xa, xb, sokak, sokak + 0.6, sz1 - 1, sz1 + 1)]
ekle("yol_serit_boyasi", serit, "serit")

# Ust gecit (kopru) tabliyesi: kutunun on ve arka duvarina oturur, 15 mm tasar
kb0, kb1 = kxm - KOPRU_GENISLIK / 2, kxm + KOPRU_GENISLIK / 2
kust = y0 + ky
ekle("ust_gecit_koprusu", [B(kb0, kb1, kust, kust + 8, z0 - 15, z1 + 15),
                           B(kb0, kb0 + 4, kust + 8, kust + 20, z0 - 15, z1 + 15),
                           B(kb1 - 4, kb1, kust + 8, kust + 20, z0 - 15, z1 + 15)], "kopru")
ekle("kopru_yol_cizgisi", [B(kxm - 1, kxm + 1, kust + 8, kust + 8.6, z - 6, z + 6)
                           for z in np.arange(z0 - 5, z1 + 5, 22)], "serit")

# Derinlik cetveli (on ic duvarda, alt gecidin en alcak noktasinda; kamera arkadan bakar)
CX0, CX1 = kxm - 7, kxm + 7
ekle("derinlik_cetveli", [B(CX0, CX1, yol_alt, yol_alt + 60, iz1 - 0.8, iz1 - 0.1)], "beyaz")
cizgi = []
for d in range(0, 61, 5):
    w = 9 if d % 10 == 0 else 5
    cizgi.append(B(CX0, CX0 + w, yol_alt + d - 0.4, yol_alt + d + 0.4, iz1 - 1.1, iz1 - 0.8))
cizgi.append(B(CX0, CX1, yol_alt + UYARI_MM - 0.6, yol_alt + UYARI_MM + 0.6, iz1 - 1.2, iz1 - 0.8))
ekle("cetvel_cizgileri", cizgi, "siyah")
ekle("cetvel_kritik_cizgi", [B(CX0, CX1, yol_alt + KRITIK_MM - 0.8, yol_alt + KRITIK_MM + 0.8,
                               iz1 - 1.3, iz1 - 0.8)], "kirmizi")

# Ornek su (goruntuleyicide canli olarak yeniden boyutlandirilir): yalniz hendekte
d = SU_GOSTERIM_MM
sx0 = xr1 - d * RAMPA_L / SOKAK_YUKSEKLIK
sx1 = xr2 + d * RAMPA_L / SOKAK_YUKSEKLIK
ekle("su", [B(sx0, sx1, yol_alt, yol_alt + d, hz0 + 0.5, hz1 - 0.5)], "su")

# Ultrasonik sensor (kopru altinda, asagi bakar) + 3D baski tutucu. Alici alt yuzu ile yol arasi H0 = 90 mm
us_y = kust - 14
ekle("hcsr04_tutucu_baski", [B(kxm - 25, kxm + 25, us_y + 2, us_y + 4.5, US_Z - 12.5, US_Z + 12.5),
                             C(4, 10, "y", (kxm - 31, us_y + 9, US_Z)), C(4, 10, "y", (kxm + 31, us_y + 9, US_Z)),
                             B(kxm - 36, kxm - 25, us_y + 2, us_y + 4.5, US_Z - 6, US_Z + 6),
                             B(kxm + 25, kxm + 36, us_y + 2, us_y + 4.5, US_Z - 6, US_Z + 6)], "beyaz")
ekle("hcsr04_ultrasonik_sensor", [B(kxm - 22.5, kxm + 22.5, us_y + 0.5, us_y + 2, US_Z - 10, US_Z + 10)], "pcb_mavi")
ekle("hcsr04_alicilar", [C(8, 12, "y", (kxm - 13, us_y - 5, US_Z)), C(8, 12, "y", (kxm + 13, us_y - 5, US_Z))],
     "metal")

# Mini samandira askilari (2) + M8 dikey samandiralar: cetvelin iki yaninda, on seritte
SZ = 75                                     # samandira ekseni z
for i, (ad, h, sx) in enumerate((("samandira_1_uyari", UYARI_MM, kxm - 18), ("samandira_2_kritik", KRITIK_MM, kxm + 18))):
    raf_y = yol_alt + h + 22
    ekle(f"samandira_askisi_{i + 1}", [B(sx - 10, sx + 10, yol_alt + 20, kust, iz1 - 3, iz1),     # ic plaka
                                      B(sx - 10, sx + 10, kust, kust + 3, iz1 - 3, z1 + 4),       # duvar ustu
                                      B(sx - 10, sx + 10, kust - 22, kust + 3, z1 + 1, z1 + 4),   # dis bacak
                                      B(sx - 10, sx + 10, raf_y, raf_y + 3, SZ - 12, iz1 - 3),    # L raf yatay
                                      B(sx - 10, sx + 10, raf_y, raf_y + 22, iz1 - 6, iz1 - 3)],  # L raf dikey
         "beyaz")
    ekle(ad, [C(2, 34, "y", (sx, raf_y - 8, SZ)),               # M8 govde / mil
              C(7.5, 12, "y", (sx, yol_alt + h, SZ)),          # samandira (tetik aninda su yuzeyinde)
              C(6.5, 3, "y", (sx, raf_y + 4.5, SZ))], "sari")  # somun

# Bariyerler: govde (servo yuvasi) arka kaldirimda, 80 mm kol kapaninca yolu enlemesine keser
for ad, bx in (("sol", ix0 + PLATFORM_L / 2), ("sag", ix1 - PLATFORM_L / 2)):
    bz = sz0 - 18
    ekle(f"bariyer_{ad}_govde", [B(bx - 17, bx + 17, sokak, sokak + 30, bz - 11, bz + 11),
                                 B(bx - 24, bx + 24, sokak, sokak + 3, bz - 11, bz + 11)], "sari")
    kol = [B(-2, 2, 0, 80, -5, 5)]
    seritler = [B(-2.2, 2.2, y, y + 10, -5.2, 5.2) for y in range(12, 80, 20)]
    T = translation_matrix((bx, sokak + 34, bz))
    ekle(f"bariyer_{ad}_kol", [C(7, 6, "x", (0, 0, 0))] + kol, "beyaz", T)
    ekle(f"bariyer_{ad}_kol_serit", seritler, "kirmizi", T)

# Trafik isiklari (platformlarin on seridinde). Isiklar alt gecide giren araca bakar: sol -x, sag +x.
for ad, bx, yon in (("sol", ix0 + PLATFORM_L / 2, -1), ("sag", ix1 - PLATFORM_L / 2, 1)):
    pz = 73
    ekle(f"trafik_isigi_{ad}_direk", [C(2.5, 55, "y", (bx, sokak + 27.5, pz)),
                                      B(bx - 7, bx + 7, sokak + 55, sokak + 95, pz - 6, pz + 6)], "siyah")
    ekle(f"isik_{ad}_kirmizi", [S(4, (bx + yon * 7, sokak + 86, pz))], "isik_k")
    ekle(f"isik_{ad}_sari", [S(4, (bx + yon * 7, sokak + 75, pz))], "isik_s")
    ekle(f"isik_{ad}_yesil", [S(4, (bx + yon * 7, sokak + 64, pz))], "isik_y")

# OLED durum levhasi: koprunun on yuzune asili "degisken mesaj levhasi", izleyiciye bakar
ekle("oled_levha", [B(kxm - 17, kxm + 17, kust - 24, kust + 8, z1 + 13, z1 + 15)], "siyah")
ekle("oled_ekran", [B(kxm - 13.5, kxm + 13.5, kust - 20, kust + 6, z1 + 15, z1 + 16.6)], "pcb_mavi")
ekle("oled_yuz", [B(kxm - 12, kxm + 12, kust - 15, kust + 1, z1 + 16.6, z1 + 17.2)], "ekran")

# Yagmur sensoru plakasi (arka kaldirimda, sol rampanin arkasinda; one dogru egik) + uzerine oturan yagmur basligi
yb_x, yb_z = xp1 + 25, hz0 - 24
ekle("yagmur_sensoru", [B(yb_x - 27, yb_x + 27, sokak + 1, sokak + 2.6, yb_z - 20, yb_z + 20),
                        B(yb_x - 27, yb_x + 27, sokak, sokak + 3, yb_z - 20, yb_z - 16)], "pcb_siyah")
ekle("yagmur_basligi", [B(yb_x - 31, yb_x + 31, sokak + 14, sokak + 16, yb_z - 24, yb_z + 24),
                        B(yb_x - 31, yb_x - 29, sokak, sokak + 25, yb_z - 24, yb_z + 24),
                        B(yb_x + 29, yb_x + 31, sokak, sokak + 25, yb_z - 24, yb_z + 24),
                        B(yb_x - 31, yb_x + 31, sokak, sokak + 25, yb_z - 24, yb_z - 22),
                        B(yb_x - 31, yb_x + 31, sokak + 9, sokak + 25, yb_z + 22, yb_z + 24)], "beyaz")


# Oyuncak arabalar (1:87, H0)
def araba(cx, cy, cz, aci_z, anahtar, ad, aci_y=0.0):
    govde = [B(-22, 22, 0, 9, -9, 9), B(-11, 11, 9, 15, -8, 8)]
    T = translation_matrix((cx, cy, cz)) @ rotation_matrix(aci_y, (0, 1, 0)) @ rotation_matrix(aci_z, (0, 0, 1))
    ekle(ad, govde, anahtar, T)
    tek = [C(4, 3, "z", (x, 1, z)) for x in (-14, 14) for z in (-9, 9)]
    ekle(ad + "_tekerler", tek, "siyah", T)


araba((xp1 + xr1) / 2, (sokak + yol_alt) / 2 + 1, szm, -aci, "araba1", "araba_rampada")
araba(kxm, kust + 8, 60, 0, "araba2", "araba_koprude", aci_y=np.pi / 2)
araba((xp2 + xr2) / 2, (sokak + yol_alt) / 2 + 1, szm, aci, "araba3", "araba_sag_rampada")

# ---- TAHLIYE: alt gecidin en alcak noktasindaki izgara -> tabandaki 4 mm duz ek -> kaidenin alti -> vana -> toplama kabi
tx_, tz_ = kxm - 10, sz0 + 13
ekle("tahliye_izgarasi", [C(12.5, 2, "y", (tx_, yol_alt + 1, tz_))], "siyah")
ekle("tahliye_rakoru", [C(3, 26, "y", (tx_, yol_alt - 13, tz_)), C(5, 2, "y", (tx_, y0 - 6, tz_))], "pompa")
ekle("tahliye_hortumu", [boru([(tx_, yol_alt - 26, tz_), (tx_, 81, tz_ - 20), (tx_, 80, -55), (80, 79, -55),
                               (80, 78, -122)], r=3),
                         boru([(80, 78, -138), (82, 77, -142), (110, 76, -142), (112, 55, -142)], r=3)], "hortum")
ekle("tahliye_vanasi", [B(74, 86, 72, 84, -136, -124), B(78, 82, 84, 92, -132, -128), B(78, 96, 90, 93, -132, -128)],
     "kirmizi")
hx0, hx1, hz0_, hz1_ = 90, 230, -185, -95              # toplama kabi (alcak, 140 x 90 x 70 mm = 0,88 L)
ekle("toplama_haznesi", [B(hx0, hx1, 4, 6, hz0_, hz1_), B(hx0, hx0 + 2, 4, 74, hz0_, hz1_), B(hx1 - 2, hx1, 4, 74, hz0_, hz1_),
                         B(hx0, hx1, 4, 74, hz0_, hz0_ + 2), B(hx0, hx1, 4, 74, hz1_ - 2, hz1_)], "rezervuar")
ekle("toplama_suyu", [B(hx0 + 2, hx1 - 2, 6, 24, hz0_ + 2, hz1_ - 2)], "su")

# ---- YAGIS: kule + 0,5 L Mariotte sisesi -> akvaryum hava ayar vanasi -> hortum -> yagmur basligi
kx_, kz_ = -240, -150                                 # sise ekseni
sr, sh = SISE
raf = 330
ekle("yagis_kulesi", [B(kx_ - 50, kx_ + 50, 4, 9, kz_ - 45, kz_ + 25),          # taban (Forex, tepsiye yapisik)
                      B(kx_ - 10, kx_ + 10, 9, raf, kz_ - 20, kz_ - 0),         # dikme 20 x 20 ahsap cita
                      B(kx_ - 45, kx_ + 45, raf, raf + 5, kz_ - 45, kz_ + 45),   # raf
                      fark_halka := C(sr + 4, 12, "y", (kx_, raf + 11, kz_))], "taban")
ekle("yagis_sisesi", [C(sr, sh, "y", (kx_, raf + 5 + sh / 2, kz_)), C(13, 22, "y", (kx_, raf + 5 + sh + 11, kz_)),
                      C(15, 10, "y", (kx_, raf + 5 + sh + 27, kz_))], "seffaf")
ekle("yagis_sisesi_suyu", [C(sr - 2, 141, "y", (kx_, raf + 7 + 70.5, kz_))], "su")
ekle("mariotte_hava_borusu", [C(2, 230, "y", (kx_ + 8, raf + 15 + 115, kz_))], "hortum")
cik_y = raf + 20
ekle("sise_cikis_rakoru", [C(3, 12, "z", (kx_, cik_y, kz_ + sr + 6)), C(5, 2, "z", (kx_, cik_y, kz_ + sr + 1))], "pompa")
ekle("yagis_hortumu", [boru([(kx_, cik_y, kz_ + sr + 12), (kx_, cik_y, -100), (kx_, 316, -100)], r=3),
                       boru([(kx_, 296, -100), (kx_, 285, -100), (yb_x, 205, yb_z), (yb_x, sokak + 20, yb_z)], r=3)],
     "hortum")
ekle("yagis_vanasi", [B(kx_ - 6, kx_ + 6, 296, 316, -106, -94), B(kx_ + 6, kx_ + 14, 304, 308, -102, -98),
                      B(kx_ + 14, kx_ + 17, 300, 312, -103, -97)], "kirmizi")

# Kamera: kutunun arkasinda, kopru tabliyesinin altindan on duvardaki cetvele bakar; LED ustunde
cam = np.array([kxm, 225, -160])
hedef = np.array([kxm, yol_alt + 25, iz1])
ekle("kamera_diregi", [B(kxm - 25, kxm + 25, 4, 9, -200 + 5, -150), C(4, 206, "y", (kxm, 112, -178)),
                       B(kxm - 4, kxm + 4, 211, 217, -178, -168), C(3.5, 50, "y", (kxm, 240, -178))], "metal")
Tk = bakis(cam, hedef)
ekle("kamera_govde", [B(-12, 12, -15, 15, -35, 35)], "siyah", Tk)
ekle("kamera_lens", [C(7, 6, "x", (14, 0, 0))], "metal", Tk)
led_merkez = np.array([kxm, 262, -172])
ekle("led_aydinlatma", [B(-4, 4, -8, 8, -45, 45)], "led", bakis(led_merkez, (kxm, yol_alt + 20, 30)))

# Elektronik rafi (sag on) + proje kutusu + ESP32 + surucu karti (5 V dagitim, servo basliklari, siren)
ex0, ex1, ez0, ez1 = 80, 230, 30, 180
raf_e = 120
ekle("elektronik_rafi", [B(ex0, ex1, raf_e - 5, raf_e, ez0, ez1)] +
     [B(x - 6, x + 6, 4, raf_e - 5, z - 6, z + 6) for x in (ex0 + 10, ex1 - 10) for z in (ez0 + 10, ez1 - 10)], "beyaz")
ekle("proje_kutusu", [B(ex0 + 10, ex1 - 10, raf_e, raf_e + 3, ez0 + 15, ez1 - 15),
                      B(ex0 + 10, ex0 + 12, raf_e, raf_e + 50, ez0 + 15, ez1 - 15),
                      B(ex1 - 12, ex1 - 10, raf_e, raf_e + 50, ez0 + 15, ez1 - 15),
                      B(ex0 + 10, ex1 - 10, raf_e, raf_e + 50, ez0 + 15, ez0 + 17),
                      B(ex0 + 10, ex1 - 10, raf_e, raf_e + 50, ez1 - 17, ez1 - 15)], "kutu_gri")
ekle("esp32_genisletme_karti", [B(ex0 + 15, ex0 + 80, raf_e + 3, raf_e + 15, ez0 + 25, ez0 + 110)], "pcb_siyah")
ekle("esp32_devkit", [B(ex0 + 22, ex0 + 50, raf_e + 15, raf_e + 21, ez0 + 40, ez0 + 95)], "pcb_mavi")
ekle("surucu_karti", [B(ex0 + 88, ex0 + 138, raf_e + 3, raf_e + 13, ez0 + 32, ez0 + 102)], "pcb_mavi")

sahne.export(os.path.join(OUT, "maket_tam.glb"))
print("maket_tam.glb yazildi:", len(sahne.graph.nodes_geometry), "parca")
v15 = 100 * (50 * 15 + 1.5 * 15 ** 2) / 1e6
v30 = 100 * (50 * 30 + 1.5 * 30 ** 2) / 1e6
print(f"H0 = {us_y - 11 - yol_alt:.0f} mm  |  15 mm = {v15:.3f} L  30 mm = {v30:.3f} L  |  "
      f"kutu x {x0:.0f}..{x1:.0f}  y {y0:.0f}..{kust:.0f}  yol {yol_alt:.0f}  sokak {sokak:.0f}")

# ------------------------------------------------------------ BASKI PARCALARI
# Baski koordinati: Z yukari, parcalar tablaya yatik.


def Bz(x0, x1, y0, y1, z0, z1):
    return B(x0, x1, y0, y1, z0, z1)


def Cz(r, h, center, sections=64):
    m = cylinder(radius=r, height=h, sections=sections)
    m.apply_translation(center)
    return m


def birlesim(lst):
    return trimesh.boolean.union(lst, engine="manifold")


def fark(a, lst):
    return trimesh.boolean.difference([a] + lst, engine="manifold")


# 1) Bariyer kolu: 80 x 10 x 4, gobek r=8, servo kolu (tek kollu horn) icin 1.8 mm cep + 2.5 mm vida deligi
kol = birlesim([Bz(0, 80, -5, 5, 0, 4), Cz(8, 4, (0, 0, 2))])
cep = birlesim([Bz(0, 17, -3.1, 3.1, 0, 1.8), Cz(3.7, 1.8, (0, 0, 0.9)), Cz(3.1, 1.8, (17, 0, 0.9))])
kol = fark(kol, [cep, Cz(1.25, 10, (0, 0, 2))])
kol.export(os.path.join(OUT, "bariyer_kol.stl"))

# 2) Bariyer kutusu / servo yuvasi: SG90 ve MG90S govdesi ~22.8 x 12.2 mm, kulak vida araligi ~27.5 mm
govde = birlesim([Bz(-17, 17, -11, 11, 0, 30), Bz(-24, 24, -11, 11, 0, 3)])
govde = fark(govde, [Bz(-11.7, 11.7, -6.3, 6.3, 3, 31),          # servo cebi
                     Cz(1.0, 9, (-13.75, 0, 26)), Cz(1.0, 9, (13.75, 0, 26)),   # kulak vida pilot delikleri
                     Bz(-18, -11, -3, 3, 3, 11),                    # kablo cikisi
                     Cz(1.7, 8, (-20.5, 0, 1.5)), Cz(1.7, 8, (20.5, 0, 1.5))])  # taban vida delikleri
govde.export(os.path.join(OUT, "bariyer_kutusu.stl"))

# 3) HC-SR04 tutucu: 45x20 mm PCB, 16 mm alicilar (merkezler arasi ~26 mm). Plaka asagi bakar, ayaklar kopruye vidalanir.
tut = birlesim([Bz(-25.5, 25.5, -13, 13, 0, 2.5),
                Bz(-25, -23, -12.4, 12.4, 2.5, 7), Bz(23, 25, -12.4, 12.4, 2.5, 7),
                Bz(-25, 25, -12.4, -10.4, 2.5, 7), Bz(-25, 25, 10.4, 12.4, 2.5, 7),
                Bz(-36, -25, -6, 6, 0, 2.5), Bz(25, 36, -6, 6, 0, 2.5),
                Cz(4, 14, (-31, 0, 7)), Cz(4, 14, (31, 0, 7))])
tut = fark(tut, [Cz(8.3, 10, (-13, 0, 1)), Cz(8.3, 10, (13, 0, 1)),
                 Cz(1.6, 40, (-31, 0, 7)), Cz(1.6, 40, (31, 0, 7)),
                 Bz(-6, 6, 9, 14, 2.5, 8)])                     # pin/kablo cikis boslugu
tut.export(os.path.join(OUT, "hcsr04_tutucu.stl"))

# 4) Samandira askisi: 2 mm kutu duvarina takilan U kanca (4 mm bosluk) + M4 vida icin 4.5 mm genis, 60 mm ayar yarigi.
# Profil y-z duzleminde, x boyunca 20 mm; tablaya yan yatik basilir (destek gerekmez).
ask = birlesim([Bz(-10, 10, 0, 110, 0, 3),             # ic plaka (kutunun icinde asagi sarkar)
                Bz(-10, 10, 107, 110, 0, 10),          # kopru (duvarin ustunden gecer)
                Bz(-10, 10, 85, 110, 7, 10)])          # dis bacak; bosluk 4 mm
yarik = birlesim([Bz(-2.25, 2.25, 12, 72, -1, 4), Cz(2.25, 5, (0, 12, 1.5)), Cz(2.25, 5, (0, 72, 1.5))])
ask = fark(ask, [yarik])
ask.apply_transform(rotation_matrix(np.pi / 2, (0, 1, 0)))
ask.apply_translation((0, 0, -ask.bounds[0][2]))
ask.export(os.path.join(OUT, "samandira_askisi.stl"))

# 5) Samandira rafi: L profil (dikey bacak askiya M4 ile; yatay bacakta mini samandiranin M8 govdesi icin 8.5 mm delik,
#    merkezi askidan 15 mm iceride). Profil x-y duzleminde, z boyunca 20 mm; tablaya profil yuzuyle basilir.
raf_p = birlesim([Bz(0, 3, 0, 22, 0, 20), Bz(0, 26, 0, 3, 0, 20),
                  prizma(2.5, 8, 2.5, 8, 0, 20)])            # ic kose takviyesi
raf_p = fark(raf_p, [C(2.2, 20, "x", (1.5, 15, 10)),          # M4 vida deligi (dikey bacak)
                     C(4.25, 20, "y", (18, 1.5, 10))])        # M8 samandira govdesi deligi (yatay bacak)
raf_p.export(os.path.join(OUT, "samandira_rafi.stl"))

# 6) Yagmur basligi: 62 x 48 x 25 mm tava; yagmur sensoru plakasinin (54 x 40) ustune oturur. Delikli taban 14-16 mm
#    yukseklikte; on duvarin alti acik (su kaldirimdan hendege aksin), diger duvarlarda pencereler. Duz basilir.
yb = birlesim([Bz(-31, 31, -24, 24, 14, 16),
               Bz(-31, 31, -24, -22, 0, 25), Bz(-31, 31, 22, 24, 9, 25),
               Bz(-31, -29, -24, 24, 0, 25), Bz(29, 31, -24, 24, 0, 25)])
delikler = [Cz(0.6, 6, (x, y, 15)) for x in np.arange(-24, 25, 6) for y in (-14, -7, 0, 7, 14)]
pencereler = [Bz(xc - 6, xc + 6, -25, -21, -1, 8) for xc in (-15, 15)] + \
             [Bz(-32, -28, -6, 6, -1, 8), Bz(28, 32, -6, 6, -1, 8)]
yb = fark(yb, delikler + pencereler)
yb.export(os.path.join(OUT, "yagmur_basligi.stl"))

# 7) Tahliye izgarasi: 25 mm disk + alta donen etek (4 mm duz ekin ucuna gecer), 1,5 mm delikler.
#    Etek yukari bakacak sekilde basilir, ters cevrilip takilir.
iz = birlesim([Cz(12.5, 2, (0, 0, 1)), fark(Cz(4.6, 6, (0, 0, 3)), [Cz(3.1, 8, (0, 0, 3))])])
izd = [Cz(0.75, 6, (x, y, 1)) for x in np.arange(-9, 10, 3) for y in np.arange(-9, 10, 3)
       if 5.5 * 5.5 <= x * x + y * y <= 9.5 * 9.5]
iz = fark(iz, izd)
iz.export(os.path.join(OUT, "tahliye_izgarasi.stl"))

for ad in ("bariyer_kol", "bariyer_kutusu", "hcsr04_tutucu", "samandira_askisi", "samandira_rafi", "yagmur_basligi",
           "tahliye_izgarasi"):
    m = trimesh.load(os.path.join(OUT, ad + ".stl"))
    print(f"{ad}.stl  sizdirmaz={m.is_watertight}  olcu(mm)={np.round(m.extents, 1).tolist()}  hacim(cm3)={m.volume / 1000:.1f}")
