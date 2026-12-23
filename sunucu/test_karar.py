# -*- coding: utf-8 -*-
"""
Karar mantigi testleri (donanim gerekmez):  python test_karar.py
"""
from acilma import AcilmaTahmini
from simulasyon import KRITIK, SanalDugum


def deney(vana, tohum):
    """350 s yagis, ardindan suyun cekilmesi. (yagarken yeniden acildi mi, kapanma - kritik arasi sure, sonda acik mi)"""
    d = SanalDugum(tohum=tohum)
    d.komut("YAGIS %d" % vana)
    onceki = acildi = 0
    kapanma = kritik = None
    for i in range(1200):
        if i == 700:
            d.komut("YAGIS 0")
        kapali = d.adim(0.5)["bariyer_kapali"]
        if onceki and not kapali and i < 700 and d.sise > 65:
            acildi += 1
        if kapali and kapanma is None:
            kapanma = d.t
        if d.su >= KRITIK and kritik is None:
            kritik = d.t
        onceki = kapali
    return acildi, None if None in (kapanma, kritik) else kritik - kapanma, not kapali


def acilma_deneyi(vana, bekle, tohum):
    """Yol kapandiktan 'bekle' s sonra yagis durur. (acilma suresi, 15. saniyedeki tahminin hatasi)"""
    d, a = SanalDugum(tohum=tohum), AcilmaTahmini()
    d.komut("YAGIS %d" % vana)
    kapandi = durdu = tahmin = None
    for i in range(1600):
        s = d.adim(0.5)
        kalan = a.ekle(d.t, s["derinlik_mm"]) if i % 2 else None
        if kapandi is None and s["bariyer_kapali"]:
            kapandi = d.t
        if kapandi and durdu is None and d.t - kapandi >= bekle:
            d.komut("YAGIS 0")
            durdu = d.t
        if durdu and tahmin is None and kalan is not None and d.t - durdu >= 15:
            tahmin = d.t + kalan
        if durdu and not s["bariyer_kapali"]:
            return d.t - durdu, None if tahmin is None else tahmin - d.t
    return None, None


if __name__ == "__main__":
    for vana in (64, 80, 100):
        sonuc = [deney(vana, t) for t in range(60)]
        assert not any(s[0] for s in sonuc), "yağış sürerken yol yeniden açıldı"
        assert min(s[1] for s in sonuc if s[1] is not None) >= 20, "yol kritik seviyeden 20 s önce kapanmadı"
        assert all(s[2] for s in sonuc), "su çekilince yol açılmadı"
        print("musluk %%%d: 60 deney geçti, kritikten en az %.1f s önce kapandı" % (vana, min(s[1] for s in sonuc if s[1] is not None)))
    for vana, bekle in ((64, 10), (64, 60), (100, 10), (100, 60)):
        sonuc = [acilma_deneyi(vana, bekle, t) for t in range(40)]
        assert all(s[0] is not None and s[0] <= 90 for s in sonuc), "yağış durunca yol 90 s içinde açılmadı"
        hata = [abs(s[1]) for s in sonuc if s[1] is not None]
        assert not hata or max(hata) <= 25, "açılma tahmini 25 s'den fazla yanıldı"
        print("musluk %%%d, kapandıktan %d s sonra yağış durdu: en geç %.0f s'de açıldı, tahmin en fazla %.0f s yanıldı"
              % (vana, bekle, max(s[0] for s in sonuc), max(hata or [0])))
    d, kapanma = SanalDugum(tohum=1), 0
    for _ in range(3):                      # arka arkaya deneme: her siddetli yagista yol kapanmali, sonra acilmali
        d.komut("YAGIS 100")
        kapanma += any([d.adim(0.5)["bariyer_kapali"] for _ in range(160)])
        d.komut("YAGIS 0")
        assert not [d.adim(0.5)["bariyer_kapali"] for _ in range(400)][-1], "yol yeniden açılmadı"
    assert kapanma == 3, "tekrarlanan yağışta yol kapanmadı"
    print("KARAR TESTLERI GECTI")
