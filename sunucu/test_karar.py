# -*- coding: utf-8 -*-
"""
Karar mantigi testleri (donanim gerekmez):  python test_karar.py
"""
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


if __name__ == "__main__":
    for vana in (64, 80, 100):
        sonuc = [deney(vana, t) for t in range(60)]
        assert not any(s[0] for s in sonuc), "yağış sürerken yol yeniden açıldı"
        assert min(s[1] for s in sonuc if s[1] is not None) >= 20, "yol kritik seviyeden 20 s önce kapanmadı"
        assert all(s[2] for s in sonuc), "su çekilince yol açılmadı"
        print("musluk %%%d: 60 deney geçti, kritikten en az %.1f s önce kapandı" % (vana, min(s[1] for s in sonuc if s[1] is not None)))
    print("KARAR TESTLERI GECTI")
