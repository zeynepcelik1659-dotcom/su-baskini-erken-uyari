# -*- coding: utf-8 -*-
"""
Kamera ile su seviyesi olcumu (OpenCV).

Ilke: Derinlik cetveli alt gecidin arka duvarinda. Suya mavi gida boyasi damlatilir. Kameranin gordugu cetvel
seridinde (ROI) su altinda kalan kisim mavi gorunur. Seridin en altindan (0 mm cizgisi) yukari dogru mavi
satirlar sayilir; mavinin bittigi satir su cizgisidir. Iki referans cizgisi (0 mm ve 50 mm) piksel -> mm donusumunu verir.

Kamera kaynagi (ayarlar.json > kamera):
    "adres": "http://192.168.1.35:4747/video"   telefon + DroidCam (Wi-Fi). Telefon ekranindaki IP yazilir.
    "adres": ""  ve  "indeks": 0, 1, 2          USB web kamerasi ya da DroidCam Windows istemcisinin sanal kamerasi

Kullanim:
    python kamera.py --adres 192.168.1.35  telefonu (DroidCam) dener; goruntu gelirse adresi ayarlar.json'a yazar
                                           ve kamerayi etkinlestirir. "--adres 1" USB / sanal kamera indeksi demektir.
    python kamera.py --dene                ayarlar.json'daki kameradan 5 s goruntu alir, kamera_deneme.jpg kaydeder
    python kamera.py --oztest              sentetik goruntuyle algoritmayi dogrular (kamera gerekmez)
    python kamera.py --kalibre             canli goruntude 0 mm ve 50 mm cizgilerine tiklayin, 's' ile kaydedin
    python kamera.py --canli               canli olcumu ve maskeyi gosterir (ayar yaparken)
    python kamera.py --resim foto.jpg      kayitli bir fotografta olcum yapar

DroidCam ucretsiz surumu ayni anda TEK baglanti kabul eder: sunucu.py calisirken --kalibre / --canli / --dene
calistirmayin, telefonun adresini tarayicida acik birakmayin.
"""
import argparse
import collections
import json
import os
import sys
import threading
import time
import urllib.parse

import cv2
import numpy as np

BURA = os.path.dirname(os.path.abspath(__file__))
AYAR_DOSYASI = os.path.join(BURA, "ayarlar.json")


def ayar_oku():
    with open(AYAR_DOSYASI, encoding="utf-8") as f:
        return json.load(f)


def su_seviyesi_olc(kare, k):
    """kare: BGR goruntu, k: ayarlar['kamera']. Donus: (mm ya da None, su cizgisi y ya da None, maske)."""
    x0, x1 = int(k["roi_x0"]), int(k["roi_x1"])
    y0, y50 = int(k["y_0mm"]), int(k["y_50mm"])
    if not (0 <= x0 < x1 <= kare.shape[1]) or not (0 <= y50 < y0 < kare.shape[0]):
        return None, None, None
    px_mm = (y0 - y50) / 50.0
    ust = max(0, int(y50 - 30 * px_mm))              # 80 mm'ye kadar ara
    serit = kare[ust:y0 + 1, x0:x1]
    hsv = cv2.cvtColor(serit, cv2.COLOR_BGR2HSV)
    maske = cv2.inRange(hsv, np.array(k["hsv_alt"], np.uint8), np.array(k["hsv_ust"], np.uint8))
    maske = cv2.morphologyEx(maske, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
    oran = maske.mean(axis=1) / 255.0                 # her satirdaki mavi pikselin orani
    esik = float(k.get("dolu_oran", 0.45))
    # en alttan yukari tara: kisa bosluklari (yansima, cetvel cizgisi) tolere et
    son = len(oran) - 1
    if oran[son - 2:son + 1].mean() < esik:            # 0 mm cizgisinde su yok -> kuru
        return 0.0, y0, maske
    su_y, bosluk = son, 0
    for i in range(son, -1, -1):
        if oran[i] >= esik:
            su_y, bosluk = i, 0
        else:
            bosluk += 1
            if bosluk > max(3, int(1.5 * px_mm)):     # ~1,5 mm'den uzun kuru bolge: su bitti
                break
    y_su = ust + su_y
    mm = (y0 - y_su) / px_mm
    return max(0.0, mm), y_su, maske


def isaretle(kare, k, mm, y_su):
    """Panel icin kareye ROI, referans cizgileri ve olculen su cizgisini ciz."""
    g = kare.copy()
    x0, x1, y0, y50 = int(k["roi_x0"]), int(k["roi_x1"]), int(k["y_0mm"]), int(k["y_50mm"])
    cv2.rectangle(g, (x0, y50 - 40), (x1, y0), (0, 200, 255), 1)
    cv2.line(g, (x0 - 15, y0), (x1 + 15, y0), (0, 255, 0), 1)
    cv2.line(g, (x0 - 15, y50), (x1 + 15, y50), (0, 255, 0), 1)
    cv2.putText(g, "0", (x1 + 18, y0 + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
    cv2.putText(g, "50", (x1 + 18, y50 + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (0, 255, 0), 1)
    if y_su is not None and mm is not None:
        cv2.line(g, (x0 - 40, y_su), (x1 + 40, y_su), (0, 0, 255), 2)
        cv2.putText(g, "%.1f mm" % mm, (x1 + 45, y_su + 6), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
    else:
        cv2.putText(g, "olcum yok", (x0, max(20, y50 - 50)), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 255), 2)
    return g


def adres_tamamla(adres):
    """'192.168.1.35' ya da '192.168.1.35:4747' -> 'http://192.168.1.35:4747/video' (DroidCam varsayilani).
    Tam adres (baska port / yol, rtsp://...) oldugu gibi kalir. Rakam (ornek '1') kamera indeksidir."""
    adres = str(adres or "").strip()
    if not adres or adres.isdigit():
        return adres
    if "://" not in adres:
        adres = "http://" + adres
    u = urllib.parse.urlsplit(adres)
    if u.scheme in ("http", "https"):
        netloc = u.netloc if u.port else u.netloc + ":4747"
        yol = u.path if u.path not in ("", "/") else "/video"
        adres = urllib.parse.urlunsplit((u.scheme, netloc, yol, u.query, u.fragment))
    return adres


def kaynak_tanim(k):
    """ayarlar['kamera'] -> OpenCV kaynagi: 'adres' doluysa ag akisi (str), degilse indeks (int)."""
    adres = adres_tamamla(k.get("adres"))
    if adres and not adres.isdigit():
        return adres
    return int(adres) if adres else int(k.get("indeks", 0))


def kaynak_yazi(k):
    kay = kaynak_tanim(k)
    return kay if isinstance(kay, str) else "kamera indeksi %d" % kay


def kamera_ac(k):
    kaynak = kaynak_tanim(k)
    if isinstance(kaynak, str):                           # telefon (DroidCam Wi-Fi) ya da IP kamera: ag akisi
        p = []
        for ad in ("CAP_PROP_OPEN_TIMEOUT_MSEC", "CAP_PROP_READ_TIMEOUT_MSEC"):
            if hasattr(cv2, ad):                          # baglanti yoksa sonsuza kadar beklemesin
                p += [getattr(cv2, ad), 6000]
        try:
            cap = cv2.VideoCapture(kaynak, cv2.CAP_FFMPEG, p)
        except (TypeError, cv2.error):
            cap = cv2.VideoCapture(kaynak, cv2.CAP_FFMPEG)
        return cap                                        # cozunurluk telefondan secilir (adres sonuna ?640x480)
    arka = cv2.CAP_DSHOW if sys.platform.startswith("win") else cv2.CAP_ANY
    cap = cv2.VideoCapture(kaynak, arka)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, int(k.get("genislik", 1280)))
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, int(k.get("yukseklik", 720)))
    if k.get("pozlama") is not None:                      # otomatik pozlamayi kapatip sabitlemek icin
        cap.set(cv2.CAP_PROP_AUTO_EXPOSURE, 0.25)
        cap.set(cv2.CAP_PROP_EXPOSURE, float(k["pozlama"]))
    return cap


ACILMADI_IPUCU = ("  Telefon (DroidCam): uygulama acik mi, telefon ile dizustu ayni Wi-Fi'de mi, adres telefon ekranindaki\n"
                  "  'WiFi IP' ve 'Port' ile ayni mi? Adresi tarayicida acip goruntu geliyor mu bakin, sonra tarayiciyi\n"
                  "  KAPATIN (ucretsiz surum tek baglanti kabul eder). DroidCam Windows istemcisi bagliysa onu da kapatin.\n"
                  "  USB kamera: ayarlar.json > kamera > adres bos, indeks 0, 1, 2 deneyin.")


class KameraOlcer(threading.Thread):
    """Sunucunun kullandigi arka plan olcer: son_mm, son_jpeg, taze()."""

    def __init__(self, k):
        super().__init__(daemon=True)
        self.k = k
        self.son_mm = None
        self.son_t = 0.0
        self.son_jpeg = None
        self.hata = None
        self._pencere = collections.deque(maxlen=5)
        self.calisiyor = True

    def taze(self, sn=3.0):
        return self.son_mm is not None and time.time() - self.son_t < sn

    def run(self):
        cap, kayip, son_islem = None, 0, 0.0
        while self.calisiyor:
            if cap is None:                               # ilk baglanti ya da kopmadan sonra yeniden baglan
                cap = kamera_ac(self.k)
                if not cap.isOpened():
                    cap.release()
                    cap = None
                    self.hata = "Kamera açılamadı: %s" % kaynak_yazi(self.k)
                    time.sleep(3)
                    continue
            ok, kare = cap.read()
            if not ok or kare is None:
                kayip += 1
                self.hata = "Kameradan görüntü gelmiyor (%s)" % kaynak_yazi(self.k)
                if kayip >= 10:                           # Wi-Fi koptu / telefon uyudu: baglantiyi yenile
                    cap.release()
                    cap, kayip = None, 0
                time.sleep(0.3)
                continue
            kayip = 0
            simdi = time.time()
            if simdi - son_islem < 0.25:                  # her kare okunur (tampon birikmez), saniyede 4 kare islenir
                continue
            son_islem = simdi
            mm, y_su, _ = su_seviyesi_olc(kare, self.k)
            if mm is not None:
                self._pencere.append(mm)
                self.son_mm = float(np.median(self._pencere))   # 5 karenin ortancasi
                self.son_t = time.time()
            g = isaretle(kare, self.k, self.son_mm, y_su)
            ok, buf = cv2.imencode(".jpg", g, [cv2.IMWRITE_JPEG_QUALITY, 75])
            if ok:
                self.son_jpeg = buf.tobytes()
            self.hata = None if mm is not None else "Kalibrasyon gerekli (python kamera.py --kalibre)"
        if cap is not None:
            cap.release()


# ------------------------------------------------------------------ araclar
def sentetik(su_mm, px_mm=5.0, y0=600, gurultu=6):
    """Test goruntusu: gri arka plan, beyaz cetvel, cetvel uzerinde su yuksekligine kadar mavi."""
    rng = np.random.default_rng(int(su_mm * 10))
    img = np.full((720, 1280, 3), (110, 115, 120), np.uint8)
    cv2.rectangle(img, (600, int(y0 - 90 * px_mm)), (660, y0 + 10), (235, 235, 235), -1)
    for mm in range(0, 91, 5):
        y = int(y0 - mm * px_mm)
        cv2.line(img, (600, y), (620 if mm % 10 else 635, y), (20, 20, 20), 1)
    if su_mm > 0:
        cv2.rectangle(img, (560, int(y0 - su_mm * px_mm)), (700, y0 + 10), (200, 120, 40), -1)
        # su altindaki cetvel mavimsi gorunur
        cv2.rectangle(img, (600, int(y0 - su_mm * px_mm)), (660, y0 + 10), (215, 150, 70), -1)
    img = np.clip(img.astype(np.int16) + rng.normal(0, gurultu, img.shape), 0, 255).astype(np.uint8)
    return img


def oztest():
    k = {"roi_x0": 610, "roi_x1": 650, "y_0mm": 600, "y_50mm": 350, "hsv_alt": [90, 60, 40],
         "hsv_ust": [130, 255, 255], "dolu_oran": 0.45}
    en_kotu = 0.0
    for gercek in (0, 5, 12.5, 15, 22, 30, 37.5, 45, 60):
        mm, y, _ = su_seviyesi_olc(sentetik(gercek), k)
        hata = abs(mm - gercek)
        en_kotu = max(en_kotu, hata)
        print("gercek %5.1f mm  ->  olculen %5.1f mm   hata %.2f" % (gercek, mm, hata))
    print("en buyuk hata: %.2f mm" % en_kotu)
    assert en_kotu <= 1.0, "algoritma sentetik testte 1 mm'den fazla hata yapti"
    print("OZ TEST GECTI")


def kalibre():
    a = ayar_oku()
    k = a["kamera"]
    cap = kamera_ac(k)
    if not cap.isOpened():
        print("Kamera acilamadi:", kaynak_yazi(k))
        print(ACILMADI_IPUCU)
        return
    tik = []

    def fare(ev, x, y, *_):
        if ev == cv2.EVENT_LBUTTONDOWN:
            tik.append((x, y))
            if len(tik) > 2:
                del tik[0]

    cv2.namedWindow("kalibrasyon")
    cv2.setMouseCallback("kalibrasyon", fare)
    yari = max(10, (int(k["roi_x1"]) - int(k["roi_x0"])) // 2)
    print("1) Cetvelin 0 mm cizgisine (yol yuzeyi) tiklayin  2) 50 mm cizgisine tiklayin")
    print("   +/- : serit genisligi   s : kaydet   q : cik")
    kayip = 0
    while True:
        ok, kare = cap.read()
        if not ok or kare is None:
            kayip += 1
            if kayip > 50:
                print("Goruntu kesildi:", kaynak_yazi(k))
                break
            time.sleep(0.1)
            continue
        kayip = 0
        g = kare.copy()
        for i, (x, y) in enumerate(tik):
            cv2.circle(g, (x, y), 5, (0, 255, 0), -1)
            cv2.putText(g, ["0 mm", "50 mm"][i], (x + 8, y), cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2)
        if len(tik) == 2:
            xc = (tik[0][0] + tik[1][0]) // 2
            k2 = dict(k, roi_x0=xc - yari, roi_x1=xc + yari, y_0mm=tik[0][1], y_50mm=tik[1][1])
            mm, y_su, _ = su_seviyesi_olc(kare, k2)
            g = isaretle(g, k2, mm, y_su)
        cv2.putText(g, "serit: %d px" % (2 * yari), (10, 25), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        cv2.imshow("kalibrasyon", g)
        t = cv2.waitKey(30) & 0xFF
        if t == ord("q"):
            break
        if t in (ord("+"), ord("=")):
            yari += 2
        if t == ord("-"):
            yari = max(4, yari - 2)
        if t == ord("s") and len(tik) == 2:
            if tik[0][1] <= tik[1][1]:
                print("0 mm noktasi 50 mm noktasinin ALTINDA olmali. Tekrar tiklayin.")
                continue
            k.update(roi_x0=xc - yari, roi_x1=xc + yari, y_0mm=tik[0][1], y_50mm=tik[1][1])
            with open(AYAR_DOSYASI, "w", encoding="utf-8") as f:
                json.dump(a, f, ensure_ascii=False, indent=2)
            print("Kaydedildi:", {x: k[x] for x in ("roi_x0", "roi_x1", "y_0mm", "y_50mm")})
    cap.release()
    cv2.destroyAllWindows()


def canli():
    k = ayar_oku()["kamera"]
    cap = kamera_ac(k)
    if not cap.isOpened():
        print("Kamera acilamadi:", kaynak_yazi(k))
        print(ACILMADI_IPUCU)
        return
    kayip = 0
    while cap.isOpened():
        ok, kare = cap.read()
        if not ok or kare is None:
            kayip += 1
            if kayip > 50:
                print("Goruntu kesildi:", kaynak_yazi(k))
                break
            time.sleep(0.1)
            continue
        kayip = 0
        mm, y_su, maske = su_seviyesi_olc(kare, k)
        cv2.imshow("olcum", isaretle(kare, k, mm, y_su))
        if maske is not None:
            cv2.imshow("mavi maske (beyaz = su)", cv2.resize(maske, None, fx=3, fy=1, interpolation=cv2.INTER_NEAREST))
        if cv2.waitKey(30) & 0xFF == ord("q"):
            break
    cap.release()
    cv2.destroyAllWindows()


def dene(k, sure=5.0):
    """Kameradan birkac saniye goruntu al; cozunurluk ve kare hizini yaz, kamera_deneme.jpg kaydet."""
    print("Baglaniliyor:", kaynak_yazi(k))
    cap = kamera_ac(k)
    if not cap.isOpened():
        print("Kamera acilamadi.")
        print(ACILMADI_IPUCU)
        return False
    t0, n, son = time.time(), 0, None
    while time.time() - t0 < sure:
        ok, kare = cap.read()
        if ok and kare is not None:
            n, son = n + 1, kare
        else:
            time.sleep(0.05)
    cap.release()
    if son is None:
        print("Baglandi ama goruntu gelmedi.")
        print(ACILMADI_IPUCU)
        return False
    yol = os.path.join(BURA, "kamera_deneme.jpg")
    cv2.imwrite(yol, son)
    print("TAMAM: %dx%d piksel, ~%.0f kare/s. Ornek kare: %s" % (son.shape[1], son.shape[0], n / sure, yol))
    x1, y0 = int(k.get("roi_x1", 0)), int(k.get("y_0mm", 0))
    if x1 > son.shape[1] or y0 >= son.shape[0]:
        print("Kalibrasyon bu cozunurluge uymuyor: python kamera.py --kalibre calistirin.")
    return True


def adres_kaydet(adres):
    """--adres: once dener, goruntu gelirse ayarlar.json'a yazar ve kamerayi etkinlestirir."""
    a = ayar_oku()
    k = dict(a["kamera"])
    adres = adres_tamamla(adres)
    if adres.isdigit():
        k.update(adres="", indeks=int(adres))
    else:
        k["adres"] = adres
    if not dene(k):
        print("ayarlar.json DEGISTIRILMEDI.")
        return
    a["kamera"].update(adres=k["adres"], indeks=k.get("indeks", 0), etkin=True)
    with open(AYAR_DOSYASI, "w", encoding="utf-8") as f:
        json.dump(a, f, ensure_ascii=False, indent=2)
    print("ayarlar.json guncellendi: kamera ->", kaynak_yazi(a["kamera"]), "(etkin)")
    print("Sirada: python kamera.py --kalibre")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--adres", help="telefon IP'si (DroidCam), tam adres ya da kamera indeksi; dener ve kaydeder")
    p.add_argument("--dene", action="store_true")
    p.add_argument("--oztest", action="store_true")
    p.add_argument("--kalibre", action="store_true")
    p.add_argument("--canli", action="store_true")
    p.add_argument("--resim")
    a = p.parse_args()
    if a.adres:
        adres_kaydet(a.adres)
    elif a.dene:
        dene(ayar_oku()["kamera"])
    elif a.kalibre:
        kalibre()
    elif a.canli:
        canli()
    elif a.resim:
        k = ayar_oku()["kamera"]
        kare = cv2.imread(a.resim)
        mm, y, _ = su_seviyesi_olc(kare, k)
        print("olculen:", mm, "mm")
        cv2.imwrite(os.path.splitext(a.resim)[0] + "_olcum.jpg", isaretle(kare, k, mm, y))
    else:
        oztest()
