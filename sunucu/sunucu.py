# -*- coding: utf-8 -*-
"""
Su Baskini Erken Uyari - sunucu (FastAPI)

ESP32'den telemetri alir (USB seri, MQTT ya da yerlesik simulasyon; pompasiz yercekimli maket), SQLite'a kaydeder, durum degisimlerini
olay gunlugune yazar, YUKSEK durumda alarm uretir, kamera olcumunu karta "KAM x" komutuyla yollar ve
canli paneli (panel.html) WebSocket uzerinden besler.

Calistirma:
    pip install -r requirements.txt
    python sunucu.py                         # ayarlar.json'daki kaynakla
    python sunucu.py --kaynak seri --seri-port COM5
    python sunucu.py --kaynak simulasyon     # donanimsiz deneme / yedek demo
    python sunucu.py --ag                    # paneli ayni Wi-Fi'deki telefona da ac
    python sunucu.py --kamera-adres 192.168.43.1   # telefon kamerasi (DroidCam); IP degistiyse bu calisma icin
Panel: http://localhost:8000  (--ag ile, ayni Wi-Fi'deki telefondan: http://<dizustu-IP>:8000)
"""
import argparse
import sys as _sys
import asyncio
import csv
import io
import json
import os
import re
import sqlite3
import threading
import time
import urllib.parse
import urllib.request
from contextlib import asynccontextmanager
for _a in (_sys.stdout, _sys.stderr):
    try:
        _a.reconfigure(errors="replace")
    except Exception:
        pass

import uvicorn
import shutil

import rota as rota_motoru
from acilma import AcilmaTahmini
from fastapi import Body, FastAPI, HTTPException, Request, WebSocket, WebSocketDisconnect
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

BURA = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(BURA, "ayarlar.json"), encoding="utf-8") as f:
    AYAR = json.load(f)
rota_motoru.SECIM = AYAR.get("harita", "gercek")

KOMUT_RE = re.compile(r"^(KAM \d{1,3}(\.\d)?|ARIZA [0-3]|YAGIS \d{1,3}|MOD (OTO|MANUEL)|BARIYER [01]"
                      r"|H0 \d{2,4}(\.\d)?)$")   # YAGIS = yagis vanasi acikligi, yalniz simulasyonda
DURUM_AD = {"NORMAL": "NORMAL", "IZLEME": "İZLEME", "YUKSEK": "YÜKSEK"}


# ------------------------------------------------------------------ kayit (SQLite)
class Kayit:
    def __init__(self, yol):
        self.db = sqlite3.connect(yol, check_same_thread=False)
        self.kilit = threading.Lock()
        with self.kilit:
            self.db.executescript("""
            CREATE TABLE IF NOT EXISTS olcum (t REAL, derinlik REAL, us REAL, kamera REAL, gercek REAL, fs1 INT,
                fs2 INT, hiz REAL, eta REAL, durum TEXT, bariyer INT, debi REAL, ariza TEXT,
                supheli INT, mod TEXT, risk INT);
            CREATE TABLE IF NOT EXISTS olay (t REAL, tur TEXT, mesaj TEXT);
            CREATE INDEX IF NOT EXISTS olcum_t ON olcum(t);
            """)

    def olcum(self, d):
        with self.kilit:
            self.db.execute("INSERT INTO olcum VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)", (
                d["sunucu_t"], d.get("derinlik_mm"), d.get("us_mm"), d.get("kamera_mm"), d.get("sim_gercek_mm"),
                d.get("fs1"), d.get("fs2"), d.get("hiz_mm_s"), d.get("eta_s"), d.get("durum"),
                d.get("bariyer_kapali"), d.get("debi_lpm", d.get("sim_debi_lpm")), d.get("ariza"),
                d.get("us_supheli"), d.get("mod"), d.get("risk")))
            self.db.commit()

    def olay(self, tur, mesaj):
        t = time.time()
        with self.kilit:
            self.db.execute("INSERT INTO olay VALUES (?,?,?)", (t, tur, mesaj))
            self.db.commit()
        return {"t": t, "tur": tur, "mesaj": mesaj}

    def sorgu(self, sql, arg=()):
        with self.kilit:
            cur = self.db.execute(sql, arg)
            adlar = [c[0] for c in cur.description]
            return [dict(zip(adlar, r)) for r in cur.fetchall()]


# ------------------------------------------------------------------ telemetri kaynaklari
class SeriKaynak(threading.Thread):
    def __init__(self, port, baud, geri):
        super().__init__(daemon=True)
        self.port, self.baud, self.geri = port, baud, geri
        self.ser, self.durum, self.kilit = None, "bağlanıyor", threading.Lock()

    def run(self):
        import serial
        while True:
            try:
                s = serial.Serial()
                s.port, s.baudrate, s.timeout = self.port, self.baud, 1
                s.dtr = False          # portu acarken ESP32'nin yeniden baslamasini onler
                s.rts = False
                s.open()
                self.ser, self.durum = s, "bağlı (%s)" % self.port
                while True:
                    satir = s.readline().decode("utf-8", "replace").strip()
                    if satir.startswith("{"):
                        self.geri(satir)
            except Exception as e:  # port yok, kablo cekildi, Arduino seri monitoru acik...
                self.ser, self.durum = None, "hata: %s" % e
                time.sleep(2)

    def komut(self, k):
        if self.ser is None:
            return False
        with self.kilit:
            self.ser.write((k + "\n").encode())
        return True


class MqttKaynak:
    def __init__(self, a, geri):
        import paho.mqtt.client as mqtt
        self.a, self.geri, self.durum = a, geri, "bağlanıyor"
        self.c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="subaskini-sunucu")
        self.c.on_connect = lambda c, u, f, rc, p=None: (c.subscribe(a["mqtt_telemetri"]),
                                                         setattr(self, "durum", "bağlı (MQTT)"))
        self.c.on_disconnect = lambda *x: setattr(self, "durum", "MQTT koptu")
        self.c.on_message = lambda c, u, m: geri(m.payload.decode("utf-8", "replace"))

    def start(self):
        self.c.connect_async(self.a["mqtt_sunucu"], int(self.a["mqtt_port"]))
        self.c.loop_start()

    def komut(self, k):
        self.c.publish(self.a["mqtt_komut"], k)
        return True


class SimKaynak(threading.Thread):
    def __init__(self, geri, sanal_kamera):
        super().__init__(daemon=True)
        from simulasyon import SanalDugum
        self.d, self.geri, self.durum = SanalDugum(sanal_kamera=sanal_kamera), geri, "simülasyon"

    def run(self):
        i = 0
        while True:
            self.d.adim(0.5)
            i += 1
            if i % 2 == 0:
                self.geri(self.d.json_satir())
            time.sleep(0.5)

    def komut(self, k):
        self.d.komut(k)
        return True


# ------------------------------------------------------------------ uygulama durumu
SON = {}
SON_KILIT = threading.Lock()
ISTEMCILER = set()
DONGU = None
KAYIT = None
KAYNAK = None
KAMERA = None
ACILMA = AcilmaTahmini()


def risk_skoru(d):
    """0-100. Derinlik %70, egilim (kritige kalan sure) %30, sensor tutarsizligi +5."""
    der = d.get("derinlik_mm") or 0.0
    eta = d.get("eta_s")
    taban = 70.0 * min(der / 30.0, 1.0)
    if der >= 30:
        egilim = 30.0
    elif eta is not None:
        egilim = 30.0 * max(0.0, min(1.0, (120.0 - eta) / 100.0))
    else:
        egilim = 0.0
    return int(round(min(100.0, taban + egilim + (5 if d.get("us_supheli") else 0))))


def yayinla(mesaj):
    if DONGU is None:
        return
    veri = json.dumps(mesaj, ensure_ascii=False)

    async def _gonder():
        for ws in list(ISTEMCILER):
            try:
                await ws.send_text(veri)
            except Exception:
                ISTEMCILER.discard(ws)
    asyncio.run_coroutine_threadsafe(_gonder(), DONGU)


def olay(tur, mesaj):
    o = KAYIT.olay(tur, mesaj)
    yayinla({"tur": "olay", "veri": o})
    print(time.strftime("%H:%M:%S"), "[%s]" % tur, mesaj)


def telegram(metin):
    tg = AYAR.get("telegram", {})
    if not tg.get("token") or not tg.get("sohbet_id"):
        return

    def _yolla():
        try:
            url = "https://api.telegram.org/bot%s/sendMessage" % tg["token"]
            veri = urllib.parse.urlencode({"chat_id": tg["sohbet_id"], "text": metin}).encode()
            urllib.request.urlopen(url, veri, timeout=10)
        except Exception as e:
            print("Telegram gonderilemedi:", e)
    threading.Thread(target=_yolla, daemon=True).start()


def isle(satir):
    try:
        d = json.loads(satir)
    except ValueError:
        return
    if "durum" not in d:
        olay("kart", satir[:120])
        return
    d["sunucu_t"] = time.time()
    d["risk"] = risk_skoru(d)
    acilma = ACILMA.ekle(d["sunucu_t"], d.get("derinlik_mm"))
    d["acilma_s"] = acilma if d["durum"] == "YUKSEK" and d.get("mod") != "MANUEL" else None
    with SON_KILIT:
        onceki = dict(SON)
        SON.clear()
        SON.update(d)
    KAYIT.olcum(d)
    if onceki:
        if onceki.get("durum") != d["durum"]:
            olay("durum", "%s → %s (derinlik %s mm)" % (DURUM_AD.get(onceki.get("durum")), DURUM_AD[d["durum"]],
                                                        d.get("derinlik_mm")))
            if d["durum"] == "YUKSEK":
                oneri = rota_ozeti()
                olay("alarm", "Alt geçit 1 trafiğe kapatıldı. Önerilen güzergâh: %s" % oneri)
                telegram("SU BASKINI UYARISI: Alt geçit 1 kapatıldı (derinlik %s mm). Önerilen güzergâh: %s"
                         % (d.get("derinlik_mm"), oneri))
            if onceki.get("durum") == "YUKSEK":
                olay("alarm", "Alt geçit 1 yeniden açıldı.")
        if d.get("us_supheli") and not onceki.get("us_supheli"):
            olay("sensör", "Ultrasonik ölçüm diğer sensörlerle tutarsız; güvenli birleştirme devrede.")
        if not d.get("us_supheli") and onceki.get("us_supheli"):
            olay("sensör", "Sensörler yeniden tutarlı.")
        if d.get("ariza") != onceki.get("ariza"):
            olay("deney", "Arıza senaryosu: %s" % d.get("ariza"))
    yayinla({"tur": "telemetri", "veri": d})


def kamera_gonderici():
    while True:
        time.sleep(1.0)
        if KAMERA is not None and KAMERA.taze():
            KAYNAK.komut("KAM %.1f" % KAMERA.son_mm)


# ------------------------------------------------------------------ FastAPI
@asynccontextmanager
async def omur(app):
    global DONGU, KAYIT, KAYNAK, KAMERA
    DONGU = asyncio.get_running_loop()
    KAYIT = Kayit(os.path.join(BURA, AYAR["veritabani"]))
    kamera_etkin = bool(AYAR["kamera"].get("etkin"))
    if kamera_etkin:
        from kamera import KameraOlcer
        KAMERA = KameraOlcer(AYAR["kamera"])
        KAMERA.start()
        threading.Thread(target=kamera_gonderici, daemon=True).start()
    k = AYAR["kaynak"]
    if k == "seri":
        KAYNAK = SeriKaynak(AYAR["seri_port"], int(AYAR["seri_baud"]), isle)
    elif k == "mqtt":
        KAYNAK = MqttKaynak(AYAR, isle)
    else:
        KAYNAK = SimKaynak(isle, sanal_kamera=not kamera_etkin)
    KAYNAK.start()
    olay("sistem", "Sunucu başladı (kaynak: %s, kamera: %s)" % (k, "açık" if kamera_etkin else "kapalı"))
    yield


app = FastAPI(title="Su Baskını Erken Uyarı", lifespan=omur)
app.mount("/static", StaticFiles(directory=os.path.join(BURA, "static"), check_dir=False), name="static")


@app.get("/")
def panel():
    return FileResponse(os.path.join(BURA, "panel.html"), headers={"Cache-Control": "no-store"})


@app.get("/api/durum")
def api_durum():
    with SON_KILIT:
        d = dict(SON)
    return {"telemetri": d, "kaynak": AYAR["kaynak"], "baglanti": getattr(KAYNAK, "durum", "?"),
            "kamera": None if KAMERA is None else (KAMERA.hata or ("ölçüyor" if KAMERA.taze() else "bekliyor")),
            "sunucu_t": time.time()}


@app.get("/api/gecmis")
def api_gecmis(saniye: int = 600):
    bas = time.time() - max(10, min(saniye, 86400))
    return KAYIT.sorgu("SELECT t, derinlik, us, kamera, gercek, durum, bariyer, debi, risk FROM olcum WHERE t >= ? "
                       "ORDER BY t", (bas,))


@app.get("/api/olaylar")
def api_olaylar(limit: int = 60):
    return KAYIT.sorgu("SELECT t, tur, mesaj FROM olay ORDER BY t DESC LIMIT ?", (max(1, min(limit, 500)),))


@app.post("/api/komut")
def api_komut(govde: dict = Body(...)):
    k = str(govde.get("komut", "")).strip().upper()
    if not KOMUT_RE.match(k):
        raise HTTPException(400, "Geçersiz komut: %s" % k)
    if k.startswith("YAGIS") and AYAR["kaynak"] != "simulasyon":
        raise HTTPException(400, "Gerçek makette yağış, yağış vanası elle açılarak başlatılır")
    if not KAYNAK.komut(k):
        raise HTTPException(503, "Karta bağlı değil")
    olay("komut", k)
    return {"ok": True, "komut": k}


@app.post("/api/etiket")
def api_etiket(govde: dict = Body(...)):
    ad = str(govde.get("ad", "")).strip()[:80]
    if not ad:
        raise HTTPException(400, "Etiket boş")
    olay("etiket", ad)
    return {"ok": True}


@app.get("/api/kamera.jpg")
def api_kamera():
    if KAMERA is None or KAMERA.son_jpeg is None:
        raise HTTPException(404, "Kamera kapalı")
    return Response(KAMERA.son_jpeg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})


@app.get("/api/disa_aktar.csv")
def api_csv(saniye: int = 0):
    sql, arg = "SELECT * FROM olcum ORDER BY t", ()
    if saniye > 0:
        sql, arg = "SELECT * FROM olcum WHERE t >= ? ORDER BY t", (time.time() - saniye,)
    satirlar = KAYIT.sorgu(sql, arg)
    tampon = io.StringIO()
    if satirlar:
        w = csv.DictWriter(tampon, fieldnames=["zaman"] + list(satirlar[0].keys()), delimiter=";")
        w.writeheader()
        for r in satirlar:
            w.writerow(dict(r, zaman=time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(r["t"]))))
    return Response("﻿" + tampon.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="olcumler.csv"'})


# ------------------------------------------------------------------ harita ve rota (PDF: H3 yol grafi, I2 dijital ikiz)
HARITA_KLASOR = rota_motoru.KLASOR
RESIM_TURU = {"image/png": ".png", "image/jpeg": ".jpg", "image/webp": ".webp", "image/svg+xml": ".svg"}
MEDYA = {v: k for k, v in RESIM_TURU.items()}
HARITA_KILIT = threading.Lock()


def maket_haritasi_sart():
    if rota_motoru.gercek_mi():
        raise HTTPException(409, "Gerçek harita kullanılıyor; düzenlemek için ayarlar.json içinde \"harita\": \"maket\" yazın")


def sensor_durumlari():
    with SON_KILIT:
        d = dict(SON)
    return {d["id"]: d["durum"]} if d.get("id") and d.get("durum") else {}


def harita_rota(bas=None, hedef=None):
    with HARITA_KILIT:
        h = rota_motoru.yukle()
    kimlik = {x["id"] for x in h["dugumler"]}
    bas, hedef = bas or h.get("baslangic"), hedef or h.get("hedef")
    if bas not in kimlik or hedef not in kimlik:
        return {"yol": None, "kenarlar": [], "ozet": "Haritada başlangıç ya da hedef seçilmemiş", "kapali": [],
                "kenar_durum": {}, "sure_dk": None, "normal_sure_dk": None}
    return rota_motoru.rota(h, sensor_durumlari(), bas, hedef)


def rota_ozeti():
    try:
        r = harita_rota()
        return r["ozet"] + ("" if r["sure_dk"] is None else " (≈ %s dk)" % str(r["sure_dk"]).replace(".", ","))
    except Exception as e:  # harita bozuksa alarm yine de yazilsin
        return "hesaplanamadı (%s)" % e


def gorsel_boyutu(veri, tur):
    if tur == "image/svg+xml":
        bas = veri[:4096].decode("utf-8", "ignore")
        w = re.search(r'<svg[^>]*\swidth="([\d.]+)', bas)
        h = re.search(r'<svg[^>]*\sheight="([\d.]+)', bas)
        if w and h:
            return float(w.group(1)), float(h.group(1))
        vb = re.search(r'viewBox="[\d.\-]+[ ,]+[\d.\-]+[ ,]+([\d.]+)[ ,]+([\d.]+)"', bas)
        return (float(vb.group(1)), float(vb.group(2))) if vb else (None, None)
    import cv2
    import numpy as np
    g = cv2.imdecode(np.frombuffer(veri, np.uint8), cv2.IMREAD_UNCHANGED)
    return (None, None) if g is None else (float(g.shape[1]), float(g.shape[0]))


@app.get("/harita-duzenle")
def harita_duzenle():
    maket_haritasi_sart()
    return FileResponse(os.path.join(BURA, "harita_duzenle.html"), headers={"Cache-Control": "no-store"})


@app.get("/api/harita")
def api_harita():
    with HARITA_KILIT:
        return rota_motoru.yukle()


@app.post("/api/harita")
def api_harita_kaydet(govde: dict = Body(...)):
    maket_haritasi_sart()
    try:
        h = rota_motoru.dogrula(govde)
    except (ValueError, KeyError, TypeError) as e:
        raise HTTPException(400, str(e))
    with HARITA_KILIT:
        eski = rota_motoru.yukle()
        h["resim"], h["genislik"], h["yukseklik"] = eski["resim"], eski["genislik"], eski["yukseklik"]
        rota_motoru.kaydet(h)
    olay("sistem", "Harita kaydedildi: %d düğüm, %d yol" % (len(h["dugumler"]), len(h["kenarlar"])))
    yayinla({"tur": "harita"})
    return {"ok": True}


@app.post("/api/harita/ornek")
def api_harita_ornek():
    maket_haritasi_sart()
    with HARITA_KILIT:
        shutil.copy(rota_motoru.ORNEK, rota_motoru.DOSYA)
    olay("sistem", "Örnek haritaya dönüldü")
    yayinla({"tur": "harita"})
    return {"ok": True}


@app.post("/api/harita/resim")
async def api_harita_resim(request: Request):
    """Govde: gorselin kendisi (Content-Type: image/png | image/jpeg | image/webp | image/svg+xml).
    ?temizle=1 -> mevcut yol agini sil; yoksa dugumler yeni gorselin boyutuna olceklenir."""
    maket_haritasi_sart()
    tur = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if tur not in RESIM_TURU:
        raise HTTPException(415, "PNG, JPG, WEBP ya da SVG yükleyin")
    veri = await request.body()
    if not veri or len(veri) > 15 * 1024 * 1024:
        raise HTTPException(413, "Görsel boş ya da 15 MB'tan büyük")
    w, h = gorsel_boyutu(veri, tur)
    if not w or not h:
        raise HTTPException(400, "Görselin boyutu okunamadı (SVG'de width/height ya da viewBox olmalı)")
    ad = "yuklenen" + RESIM_TURU[tur]
    with HARITA_KILIT:
        for eski in os.listdir(HARITA_KLASOR):
            if eski.startswith("yuklenen."):
                os.remove(os.path.join(HARITA_KLASOR, eski))
        with open(os.path.join(HARITA_KLASOR, ad), "wb") as f:
            f.write(veri)
        hr = rota_motoru.yukle()
        if request.query_params.get("temizle") == "1":
            hr.update(dugumler=[], kenarlar=[], baslangic=None, hedef=None)
        elif hr.get("genislik") and hr.get("yukseklik"):
            sx, sy = w / hr["genislik"], h / hr["yukseklik"]
            for d in hr["dugumler"]:
                d["x"], d["y"] = d["x"] * sx, d["y"] * sy
            for k in hr["kenarlar"]:
                k["ara"] = [[p[0] * sx, p[1] * sy] for p in k.get("ara", [])]
        hr.update(resim=ad, genislik=w, yukseklik=h)
        rota_motoru.kaydet(hr)
    olay("sistem", "Harita görseli yüklendi (%d × %d)" % (w, h))
    yayinla({"tur": "harita"})
    return {"ok": True, "genislik": w, "yukseklik": h}


@app.get("/harita/resim")
def harita_resim():
    with HARITA_KILIT:
        ad = os.path.basename(rota_motoru.yukle().get("resim") or "")
    yol = os.path.join(HARITA_KLASOR, ad)
    uzanti = os.path.splitext(ad)[1].lower()
    if not ad or uzanti not in MEDYA or not os.path.exists(yol):
        raise HTTPException(404, "Harita görseli yok")
    return FileResponse(yol, media_type=MEDYA[uzanti], headers={
        "Cache-Control": "no-store",
        "Content-Security-Policy": "default-src 'none'; style-src 'unsafe-inline'; img-src data:; sandbox"})


@app.get("/api/rota")
def api_rota(bas: str = None, hedef: str = None):
    r = harita_rota(bas, hedef)
    with SON_KILIT:
        d = dict(SON)
    r["sensorler"] = {d["id"]: {"durum": d.get("durum"), "derinlik_mm": d.get("derinlik_mm")}} if d.get("id") else {}
    return r


@app.websocket("/ws")
async def ws(soket: WebSocket):
    await soket.accept()
    ISTEMCILER.add(soket)
    try:
        with SON_KILIT:
            d = dict(SON)
        if d:
            await soket.send_text(json.dumps({"tur": "telemetri", "veri": d}, ensure_ascii=False))
        while True:
            await soket.receive_text()          # istemciden gelen mesaj beklenmez; baglantiyi canli tutar
    except WebSocketDisconnect:
        pass
    finally:
        ISTEMCILER.discard(soket)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--kaynak", choices=["seri", "mqtt", "simulasyon"])
    p.add_argument("--seri-port")
    p.add_argument("--port", type=int)
    p.add_argument("--kamera", choices=["acik", "kapali"])
    p.add_argument("--kamera-adres", help="DroidCam telefon IP'si ya da tam adres (yalniz bu calisma icin, kamerayi acar)")
    p.add_argument("--ag", action="store_true", help="paneli ayni agdaki cihazlara da ac (parola yoktur; guvendiginiz agda kullanin)")
    p.add_argument("--veritabani", help="kayit dosyasi (ornek: deney_gunu1.sqlite); varsayilan ayarlar.json")
    a = p.parse_args()
    if a.veritabani:
        AYAR["veritabani"] = a.veritabani
    if a.kaynak:
        AYAR["kaynak"] = a.kaynak
    if a.seri_port:
        AYAR["seri_port"] = a.seri_port
    if a.port:
        AYAR["port"] = a.port
    if a.kamera:
        AYAR["kamera"]["etkin"] = a.kamera == "acik"
    if a.kamera_adres:
        AYAR["kamera"]["adres"] = a.kamera_adres
        AYAR["kamera"]["etkin"] = True
    print("Panel: http://localhost:%d" % AYAR["port"])
    uvicorn.run(app, host="0.0.0.0" if a.ag else "127.0.0.1", port=int(AYAR["port"]), log_level="warning")
