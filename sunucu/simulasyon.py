# -*- coding: utf-8 -*-
"""
Sanal ESP32 dugumu + yercekimli su maketi: firmware/su_baskini_dugum.ino ile AYNI karar mantigi ve AYNI JSON.
Donanim gelmeden sunucuyu, paneli ve analiz betigini gelistirmek / sunumda yedek demo icin.

Fizik (KOMPAKT pompasiz maket, 30 x 19 x 12 cm kutu, 0,5 L sise):
  yagis   : 0,5 L Mariotte sisesi sabit basinc verir; debi = en fazla 0,22 L/dk x musluk acikligi (%).
            Hafif %14 (~0,03 L/dk), orta %64 (~0,14 L/dk), siddetli %100 (~0,22 L/dk). Gercek makette musluk elle
            acilir; simulasyonda "YAGIS 0..100" komutu musluk acikligidir (yalniz simulasyon). Sise ~0,44 L sabit
            akis verir, bitince yagis durur. Durmus yagis yeniden baslatilinca sise dolu kabul edilir (ekip doldurdu).
  tahliye : tabandaki 4 mm ek + tahliye muslugu; debi yercekimiyle, derinlikle biraz artar, toplama kabinda birikir.
            Yagis surerken musluk kisik (~0,03 L/dk), yagis bitince sonuna kadar acik (~0,15 L/dk) kabul edilir.
            Gercek makette muslugu ekip acar; kisik birakilirsa suyun cekilmesi ve yolun acilmasi dakikalar surer.
  Su yalniz 100 mm genisligindeki hendekte birikir; yukseldikce rampalar yuzeyi buyutur:
  15 mm = 0,11 L, 30 mm = 0,29 L.

    python simulasyon.py            -> 400 s'lik siddetli yagis deneyi, sonucu ekrana yazar (oz test)
"""
import json
import math
import random
import threading
import time

UYARI, KRITIK, HIST = 15.0, 30.0, 4.0
ETA_KAPAT, HIZ_IZLEME, INDIRME = 20.0, 0.5, 10.0
HIZ_DURGUN = 0.05            # mm/s: bunun ustu yukselis sayilir; su yukselirken kapali yol yeniden acilmaz
YAGIS_MAKS_MM3_S = 3667.0    # musluk tam acikken yagis debisi: 0,22 L/dk (kalibrasyonda olculur)
TAHLIYE_MM3_S = 500.0        # yagis surerken tahliye ~0,03 L/dk (tahliye muslugu kisik)
TAHLIYE_ACIK_MM3_S = 2500.0  # yagis bitince tahliye ~0,15 L/dk (tahliye muslugu acik)
TAHLIYE_DUSU_MM = 40.0       # alt gecit yolundan toplama kabina hortum dusu
SISE_ML, SISE_KULLANILIR_ML = 500.0, 440.0   # 0,5 L sise; hava borusu ucunun altindaki ~60 mL sabit akis vermez


def su_yuzeyi_mm2(d):
    """Hendekte d mm derinlikte su yuzeyi alani: 100 mm genislik x (50 mm duz taban + iki rampada 1,5d'ser)."""
    return 100.0 * (50.0 + 3.0 * d)


class SanalDugum:
    def __init__(self, sanal_kamera=True, tohum=None):
        self.r = random.Random(tohum)
        self.su = 0.0                    # gercek su derinligi (mm) - yalniz simulasyonda bilinir
        self.yagis = 0                   # yagis muslugu acikligi % (yalniz simulasyon)
        self.sise = SISE_ML              # sisedeki su (mL)
        self.kap = 0.0                   # toplama kabindaki su (mL)
        self.islaklik = 0.0              # yagmur sensoru plakasinin islakligi 0..1
        self.ariza = 0                   # 0 yok, 1 donmus, 2 kayma, 3 kopuk
        self.manuel = False
        self.manuel_bariyer = False
        self.kamera_mm = None
        self.kamera_t = -1e9
        self.sanal_kamera = sanal_kamera
        self.durum = "NORMAL"
        self.gecmis = []
        self.iyilesme = None
        self.son_us = 0.0
        self.donmus_us = 0.0
        self.t = 0.0
        self.bariyer = False
        self.son = {}
        self._kilit = threading.Lock()

    # ------------------------------------------------------------ komutlar (firmware ile ayni)
    def komut(self, satir):
        with self._kilit:
            p = satir.strip().split(None, 1)
            if not p:
                return
            k, a = p[0].upper(), (p[1].strip() if len(p) > 1 else "")
            try:
                if k == "KAM":
                    self.kamera_mm, self.kamera_t = float(a), self.t
                elif k == "ARIZA":
                    self.ariza = max(0, min(3, int(a)))
                    self.donmus_us = self.son_us
                elif k == "YAGIS":
                    duruyordu = self.yagis <= 0 or self.sise < SISE_ML - SISE_KULLANILIR_ML + 5
                    self.yagis = max(-1, min(100, int(a)))
                    if self.yagis > 0 and duruyordu:
                        self.sise, self.kap = SISE_ML, 0.0      # ekip siseyi kaptaki suyla yeniden doldurdu
                elif k == "MOD":
                    self.manuel = a.upper() == "MANUEL"
                elif k == "BARIYER":
                    self.manuel_bariyer = int(a) == 1
            except ValueError:
                pass

    # ------------------------------------------------------------ fizik + karar
    @staticmethod
    def _egim(g):
        if len(g) < 6:
            return 0.0
        mt = sum(t for t, _ in g) / len(g)
        md = sum(d for _, d in g) / len(g)
        stt = sum((t - mt) ** 2 for t, _ in g)
        sdd = sum((t - mt) * (d - md) for t, d in g)
        return sdd / stt if stt > 0 else 0.0

    def adim(self, dt=0.5):
        """dt saniye ilerlet, firmware'in 0,5 s'lik dongusunu bir kez calistir."""
        with self._kilit:
            self.t += dt
            yagis = max(0, self.yagis)
            bos = self.sise <= SISE_ML - SISE_KULLANILIR_ML
            q_giris = 0.0 if bos else YAGIS_MAKS_MM3_S * yagis / 100.0
            tahliye = TAHLIYE_MM3_S if q_giris > 0 else TAHLIYE_ACIK_MM3_S
            q_cikis = tahliye * math.sqrt((self.su + TAHLIYE_DUSU_MM) / TAHLIYE_DUSU_MM) if self.su > 0.05 else 0.0
            self.sise = max(0.0, self.sise - q_giris * dt / 1000.0)
            self.kap += q_cikis * dt / 1000.0
            hedef_islak = min(1.0, q_giris / 900.0)
            tau = 3.0 if hedef_islak > self.islaklik else 45.0
            self.islaklik += (hedef_islak - self.islaklik) * min(1.0, dt / tau)
            dh = (q_giris - q_cikis) * dt / su_yuzeyi_mm2(self.su)
            self.su = min(60.0, max(0.0, self.su + dh + self.r.gauss(0, 0.02)))

            # olcumler
            us = None if self.r.random() < 0.01 else self.su + self.r.gauss(0, 0.4)
            if us is not None:
                self.son_us = us
            if self.ariza == 1:
                us = self.donmus_us
            elif self.ariza == 2 and us is not None:
                us = max(0.0, us - 20.0)
            elif self.ariza == 3:
                us = None
            # firmware ile ayni: tek tuk kayip olcumde son gecerli deger, 3 ardisik kayipta supheli
            if us is None:
                self.us_kayip = getattr(self, "us_kayip", 0) + 1
                if self.us_kayip < 3:
                    us = getattr(self, "us_son_gecerli", None)
            else:
                self.us_kayip, self.us_son_gecerli = 0, us
            fs1, fs2 = self.su >= UYARI, self.su >= KRITIK
            if self.sanal_kamera:
                self.kamera_mm, self.kamera_t = max(0.0, self.su + self.r.gauss(0, 0.8)), self.t
            kamera_taze = self.kamera_mm is not None and self.t - self.kamera_t < 3

            sup = us is None
            if not sup and fs2 and us < KRITIK - 8:
                sup = True
            if not sup and fs1 and us < UYARI - 8:
                sup = True
            if not sup and not fs1 and us > UYARI + 12:
                sup = True
            if not sup and kamera_taze and abs(us - self.kamera_mm) > 12:
                sup = True

            d = KRITIK if fs2 else (UYARI if fs1 else 0.0)
            if not sup:
                d = max(d, us)
            if kamera_taze:
                d = max(d, self.kamera_mm)
            self.gecmis.append((self.t, d))
            self.gecmis = self.gecmis[-20:]
            hiz = self._egim(self.gecmis)
            eta = (KRITIK - d) / hiz if (hiz > 0.05 and d < KRITIK) else None

            sira = {"NORMAL": 0, "IZLEME": 1, "YUKSEK": 2}
            hedef = "NORMAL"
            if d >= KRITIK or fs2 or (eta is not None and eta < ETA_KAPAT and d >= UYARI):
                hedef = "YUKSEK"
            elif d >= UYARI or fs1 or hiz > HIZ_IZLEME or sup:
                hedef = "IZLEME"
            if sira[hedef] > sira[self.durum]:
                self.durum, self.iyilesme = hedef, None
            elif sira[hedef] < sira[self.durum]:
                esik = KRITIK - HIST if self.durum == "YUKSEK" else UYARI - HIST
                if d < esik and hiz <= HIZ_DURGUN:
                    if self.iyilesme is None:
                        self.iyilesme = self.t
                    if self.t - self.iyilesme > INDIRME:
                        self.durum = "IZLEME" if self.durum == "YUKSEK" else "NORMAL"
                        self.iyilesme = None
                else:
                    self.iyilesme = None
            else:
                self.iyilesme = None

            self.bariyer = self.manuel_bariyer if self.manuel else self.durum == "YUKSEK"

            r1 = lambda v, n=1: None if v is None else round(v, n)
            self.son = {
                "id": "altgecit1", "t": int(self.t * 1000), "derinlik_mm": r1(d), "us_mm": r1(us),
                "kamera_mm": r1(self.kamera_mm) if kamera_taze else None, "fs1": int(fs1), "fs2": int(fs2),
                "hiz_mm_s": round(hiz, 2), "eta_s": None if eta is None else round(eta), "durum": self.durum,
                "bariyer_kapali": int(self.bariyer),
                "yagmur_adc": int(4095 - 2700 * self.islaklik + self.r.gauss(0, 15)),
                "ariza": ["YOK", "US_DONMUS", "US_KAYMA", "US_KOPUK"][self.ariza], "us_supheli": int(sup),
                "mod": "MANUEL" if self.manuel else "OTO", "sim_gercek_mm": round(self.su, 1), "sim_vana": yagis,
                "sim_debi_lpm": round(q_giris * 60 / 1e6, 3), "sim_tahliye_lpm": round(q_cikis * 60 / 1e6, 3),
                "sim_sise_ml": round(self.sise), "sim_kap_ml": round(self.kap),
            }
            return self.son

    def json_satir(self):
        return json.dumps(self.son, ensure_ascii=False)


def deney(vana, sure=600.0, tohum=1):
    """Tek deney: vana %'si ile yagis; (izleme_t, kapanis_t, kritik_t, maks_mm, harcanan_ml) dondurur."""
    d = SanalDugum(tohum=tohum)
    d.komut("YAGIS %d" % vana)
    izl = kap = krt = None
    maks = 0.0
    for _ in range(int(sure / 0.5)):
        s = d.adim(0.5)
        if s["durum"] != "NORMAL" and izl is None:
            izl = d.t
        if s["bariyer_kapali"] and kap is None:
            kap = d.t
        if d.su >= KRITIK and krt is None:
            krt = d.t
        maks = max(maks, d.su)
    return izl, kap, krt, maks, SISE_ML - d.sise


def _oztest():
    for ad, v in (("hafif", 14), ("orta", 64), ("siddetli", 100)):
        izl, kap, krt, maks, ml = deney(v)
        f = lambda x: "-" if x is None else "%.0f s" % x
        onc = "-" if (kap is None or krt is None) else "%.0f s" % (krt - kap)
        print("%-8s vana %%%3d  IZLEME %6s  yol kapandi %6s  30 mm %6s  erken uyari %6s  en yuksek %4.1f mm  sise %3.0f mL"
              % (ad, v, f(izl), f(kap), f(krt), onc, maks, ml))
    izl, kap, krt, maks, ml = deney(100)
    assert kap is not None and krt is not None and krt - kap > 5
    assert deney(14)[1] is None


if __name__ == "__main__":
    _oztest()
