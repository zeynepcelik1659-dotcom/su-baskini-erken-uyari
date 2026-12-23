# -*- coding: utf-8 -*-
"""
Kapali yolun ne zaman acilacagini tahmin eder (yalniz bilgilendirme; bariyere karar veren karttir).

Kart, su KRITIK - HIST (26 mm) altina inip INDIRME (10 s) boyunca yukselmeyince yolu acar. Burada suyun
son bir dakikadaki en yuksek noktasindan beri cekilme hizina bakilir ve o ana ne kadar kaldigi hesaplanir.
"""
from collections import deque

from simulasyon import HIST, INDIRME, KRITIK

ACILMA_MM = KRITIK - HIST


class AcilmaTahmini:
    def __init__(self, pencere=60.0):
        self.pencere = pencere
        self.gecmis = deque()

    def ekle(self, t, derinlik):
        """Yeni olcumu ekler; acilmaya kalan saniyeyi, su cekilmiyorsa None dondurur."""
        if derinlik is None:
            return None
        self.gecmis.append((t, derinlik))
        while self.gecmis[0][0] < t - self.pencere:
            self.gecmis.popleft()
        tepe = max(range(len(self.gecmis)), key=lambda i: self.gecmis[i][1])
        g = list(self.gecmis)[tepe:]
        if len(g) < 6 or t - g[0][0] < 8:
            return None
        mt = sum(a for a, _ in g) / len(g)
        md = sum(b for _, b in g) / len(g)
        egim = sum((a - mt) * (b - md) for a, b in g) / sum((a - mt) ** 2 for a, _ in g)
        if egim > -0.02:
            return None
        simdi = md + egim * (t - mt)
        return round(max(0.0, simdi - ACILMA_MM) / -egim + INDIRME)
