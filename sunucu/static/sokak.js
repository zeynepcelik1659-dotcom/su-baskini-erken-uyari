/*
 * Yağmurlu sokak görünümü, düz (2B) çizim.
 *
 * Panel önce sokak3b/ klasöründeki 3B sahneyi açar. Tarayıcıda WebGL2 yoksa, ekran kartı yetmezse ya da adres
 * ?sokak=duz ile bitiyorsa bu çizim kullanılır.
 *
 * Alt geçide bakan bir yol kamerasının göreceği sahneyi canlı telemetriye göre çizer: yağmurun şiddeti, su seviyesi,
 * bariyerler, trafik ışığı, siren lambası, mesaj panosu ve araçlar gerçek veriden gelir. Bina ve araçlar canlandırmadır.
 * Kütüphane kullanmaz; dünya metre cinsindendir (x sağa, y yukarı, z ileri) ve tek kaçışlı perspektifle çizilir.
 *
 *   const s = Sokak.kur(canvas);
 *   s.guncelle(telemetri);
 */
(function () {
  'use strict';

  // ---------------------------------------------------------------- dünya ölçüleri (m)
  const KAM_Y = 6.5;                                   // kamera direği yüksekliği
  const TEPE = 19, DIP = 37, DIP2 = 53, TEPE2 = 71;    // rampa başı, dip başı, dip sonu, karşı rampa sonu
  const DERIN = 4.8, YOL = 6;                          // alt geçit derinliği, yol yarı genişliği
  const KOP1 = 40, KOP2 = 50;                          // üst geçidin ön ve arka yüzü
  const DUR = 17.2, DUR2 = 74;                         // dur çizgileri
  const UZAK = 190;
  const OLCEK = 0.087;                                 // maketteki 1 mm = sahnede 8,7 cm (oyuncak araçlarla aynı ölçek, 1:87)

  const kis = (v, a, b) => Math.max(a, Math.min(b, v));
  const ara = (a, b, t) => a + (b - a) * t;
  function tohumlu(t) { return () => { t = (t * 16807) % 2147483647; return (t - 1) / 2147483646; }; }
  function yolY(z) {
    if (z <= TEPE || z >= TEPE2) return 0;
    if (z < DIP) return -DERIN * (z - TEPE) / (DIP - TEPE);
    if (z <= DIP2) return -DERIN;
    return -DERIN * (TEPE2 - z) / (TEPE2 - DIP2);
  }
  const renk = (r, g, b, a = 1) => `rgba(${r | 0},${g | 0},${b | 0},${a})`;
  const SIS = [58, 72, 90];
  function sisli(c, z, guc = 1) {                      // uzaktaki renkler sise karışır
    const t = kis((z - 14) / 165, 0, 1) ** 0.75 * 0.92 * guc;
    return renk(ara(c[0], SIS[0], t), ara(c[1], SIS[1], t), ara(c[2], SIS[2], t));
  }

  /** Telemetriyi sahnenin anladığı hale çevirir: yağış 0-1, su mm, yol kapalı mı, durum */
  function oku(d) {
    const yagis = d.sim_vana !== undefined ? ((d.sim_debi_lpm || 0) > 0.001 ? d.sim_vana / 100 : 0) : (d.yagmur_adc !== undefined && d.yagmur_adc < 3000 ? kis((3400 - d.yagmur_adc) / 2400, 0.25, 1) : 0);
    return { yagis, su: kis(d.derinlik_mm || 0, 0, 80), kapali: !!d.bariyer_kapali, durum: d.durum || 'NORMAL' };
  }

  function kur(cv) {
    const c = cv.getContext('2d');
    const azHareket = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
    let W = 0, H = 0, F = 1, CX = 0, UFUK = 0, arka = null, kopru = null, islak = null;
    const hedef = { yagis: 0, su: 0, kapali: false, durum: 'NORMAL', mm: null };
    const an = { yagis: 0, su: 0, kol: 0, islak: 0.35, t: 0 };

    const px = (x, z) => CX + F * x / z;
    const py = (y, z) => UFUK + F * (KAM_Y - y) / z;
    function cokgen(g, dolgu, ...n) {                  // n: [x, y, z] köşeleri
      g.fillStyle = dolgu; g.beginPath();
      n.forEach((p, i) => (i ? g.lineTo(px(p[0], p[2]), py(p[1], p[2])) : g.moveTo(px(p[0], p[2]), py(p[1], p[2]))));
      g.closePath(); g.fill();
    }
    function isik(g, x, y, r, rgb, a) {                // yumuşak ışık halesi
      const k = g.createRadialGradient(x, y, 0, x, y, r);
      k.addColorStop(0, renk(...rgb, a)); k.addColorStop(0.25, renk(...rgb, a * 0.42)); k.addColorStop(1, renk(...rgb, 0));
      g.fillStyle = k; g.fillRect(x - r, y - r, 2 * r, 2 * r);
    }
    function yansima(g, x, z, yer, gen, boy, rgb, a) { // ıslak zeminde aşağı uzayan, kenarları yumuşak ışık izi
      const sx = px(x, z), sy = py(yer, z), w = gen * 1.15 * F / z, h = boy * 1.25 * F / z;
      g.save(); g.translate(sx, sy); g.scale(w, h);
      const k = g.createRadialGradient(0, 0, 0, 0, 0, 1); k.addColorStop(0, renk(...rgb, a)); k.addColorStop(0.35, renk(...rgb, a * 0.5)); k.addColorStop(1, renk(...rgb, 0));
      g.fillStyle = k; g.fillRect(-1, 0, 2, 1); g.restore();
    }

    // ---------------------------------------------------------------- değişmeyen katmanlar (boyut değişince bir kez)
    function binalar(g, yan) {
      const r = tohumlu(yan < 0 ? 4211 : 9173), liste = [];
      for (let z = 15; z < UZAK;) { const en = 11 + r() * 9; liste.push([z, z + en, 11 + r() * 15, r(), r(), r()]); z += en + (r() < 0.18 ? 5 : 0.4); }
      const TON = [[74, 66, 64], [88, 80, 72], [62, 68, 78], [96, 84, 70], [70, 74, 72], [82, 70, 66]];
      const x = yan * 13.5;
      for (const [z0, z1, yuk, a, b] of liste.reverse()) {
        const ton = TON[(a * TON.length) | 0], uz = yan * 30;
        cokgen(g, sisli(ton.map((v) => v * 0.62), z0), [x, 0, z0], [uz, 0, z0], [uz, yuk, z0], [x, yuk, z0]);   // ön yan yüz
        cokgen(g, sisli(ton, (z0 + z1) / 2), [x, 0, z0], [x, 0, z1], [x, yuk, z1], [x, yuk, z0]);              // cadde yüzü
        cokgen(g, sisli(ton.map((v) => v * 1.25), z0), [x - yan * 0.35, yuk, z0], [x - yan * 0.35, yuk, z1], [x - yan * 0.35, yuk + 0.4, z1], [x - yan * 0.35, yuk + 0.4, z0]);
        const kat = Math.floor((yuk - 4.4) / 3), sut = Math.max(2, Math.round((z1 - z0) / 2.6)), adim = (z1 - z0) / sut;
        for (let k = 0; k < kat; k++) for (let s = 0; s < sut; s++) {
          const za = z0 + s * adim + adim * 0.24, zb = za + adim * 0.52, ya = 4.7 + k * 3, yb = ya + 1.65, isikli = r() < 0.4;
          const sicak = r();
          const pen = isikli ? (sicak < 0.75 ? [255, 206, 128] : [196, 220, 255]) : [30, 38, 50];
          const kis1 = isikli ? 0.62 + r() * 0.38 : 1;
          cokgen(g, sisli(pen.map((v) => v * kis1), za, isikli ? 0.72 : 1), [x, ya, za], [x, ya, zb], [x, yb, zb], [x, yb, za]);
          if (isikli && r() < 0.55) cokgen(g, 'rgba(70,45,30,.35)', [x, ya, za], [x, ya, za + (zb - za) * 0.35], [x, yb, za + (zb - za) * 0.35], [x, yb, za]);
          if (k % 2 === (b > 0.5 ? 0 : 1)) cokgen(g, sisli(ton.map((v) => v * 0.8), za), [x - yan * 0.7, ya - 0.5, za - 0.3], [x - yan * 0.7, ya - 0.5, zb + 0.3], [x - yan * 0.7, ya + 0.35, zb + 0.3], [x - yan * 0.7, ya + 0.35, za - 0.3]);
        }
        // zemin kat: ışıklı vitrin, tabela ve tente
        const VIT = [[255, 214, 150], [255, 236, 205], [190, 226, 255], [255, 190, 130]][(b * 4) | 0], TAB = [[196, 52, 46], [32, 104, 170], [36, 130, 92], [206, 138, 30], [120, 66, 150]][(a * 5) | 0];
        const m = (z0 + z1) / 2;
        for (const [s0, s1] of [[z0 + 0.7, m - 0.35], [m + 0.35, z1 - 0.7]]) {
          cokgen(g, sisli(VIT, s0, 0.6), [x, 0.5, s0], [x, 0.5, s1], [x, 2.7, s1], [x, 2.7, s0]);
          for (let q = 0; q < 3; q++) { const zq = ara(s0, s1, 0.15 + q * 0.3); cokgen(g, 'rgba(60,40,30,.38)', [x, 0.5, zq], [x, 0.5, zq + 0.5], [x, 1.2 + r() * 0.9, zq + 0.5], [x, 1.2 + r() * 0.9, zq]); }
          cokgen(g, sisli(TAB, s0, 0.8), [x - yan * 0.15, 2.9, s0], [x - yan * 0.15, 2.9, s1], [x - yan * 0.15, 3.6, s1], [x - yan * 0.15, 3.6, s0]);
          if (b > 0.35) cokgen(g, sisli(TAB.map((v) => v * 0.7), s0), [x, 2.9, s0], [x, 2.9, s1], [x - yan * 1.3, 2.35, s1], [x - yan * 1.3, 2.35, s0]);
        }
        g.globalCompositeOperation = 'lighter';
        isik(g, px(x - yan * 0.4, m), py(1.8, m), 5.2 * F / m, VIT, 0.13);
        yansima(g, x - yan * 1.7, m, 0, 5, 5.5, VIT, 0.15);
        g.globalCompositeOperation = 'source-over';
      }
    }
    function direk(g, x, z) {                          // sokak lambası
      const yan = Math.sign(x), k = F / z;
      g.strokeStyle = sisli([34, 40, 48], z); g.lineWidth = Math.max(1, 0.16 * k); g.lineCap = 'round'; g.beginPath();
      g.moveTo(px(x, z), py(0, z)); g.lineTo(px(x, z), py(7.6, z)); g.quadraticCurveTo(px(x, z), py(8.5, z), px(x - yan * 1.9, z), py(8.5, z)); g.stroke();
      const lx = px(x - yan * 1.9, z), ly = py(8.4, z);
      g.globalCompositeOperation = 'lighter';
      const kon = g.createLinearGradient(0, ly, 0, py(0, z)); kon.addColorStop(0, 'rgba(255,206,140,.17)'); kon.addColorStop(1, 'rgba(255,206,140,0)');
      g.fillStyle = kon; g.beginPath(); g.moveTo(lx - 0.2 * k, ly); g.lineTo(lx + 0.2 * k, ly); g.lineTo(px(x - yan * 1.9 + 3.4, z), py(0, z)); g.lineTo(px(x - yan * 1.9 - 3.4, z), py(0, z)); g.closePath(); g.fill();
      isik(g, lx, ly, 2.6 * k, [255, 210, 150], 0.85); isik(g, lx, ly, 0.6 * k, [255, 246, 226], 1);
      yansima(g, x - yan * 1.9, z, 0, 0.8, 7, [255, 200, 130], 0.3);
      g.globalCompositeOperation = 'source-over';
    }
    function agac(g, x, z, r) {
      const k = F / z; g.strokeStyle = sisli([36, 30, 27], z); g.lineCap = 'round';
      const dal = (ax, ay, ac, boy, kal) => {
        const bx = ax + Math.cos(ac) * boy * k, by = ay - Math.sin(ac) * boy * k; g.lineWidth = Math.max(0.6, kal * k);
        g.beginPath(); g.moveTo(ax, ay); g.lineTo(bx, by); g.stroke();
        if (boy > 0.42) { dal(bx, by, ac + 0.3 + r() * 0.35, boy * (0.66 + r() * 0.12), kal * 0.62); dal(bx, by, ac - 0.3 - r() * 0.35, boy * (0.66 + r() * 0.12), kal * 0.62); }
      };
      dal(px(x, z), py(0, z), Math.PI / 2 + (r() - 0.5) * 0.12, 1.9, 0.2);
    }

    function katmanlar() {
      arka = document.createElement('canvas'); arka.width = cv.width; arka.height = cv.height;
      const g = arka.getContext('2d'); g.setTransform(c.getTransform());
      const r = tohumlu(77);
      // gökyüzü ve bulutlar
      let k = g.createLinearGradient(0, 0, 0, UFUK + 30);
      k.addColorStop(0, '#1b2534'); k.addColorStop(0.55, '#34445a'); k.addColorStop(1, '#6c7d90');
      g.fillStyle = k; g.fillRect(0, 0, W, H);
      for (let i = 0; i < 70; i++) {
        const x = r() * W, y = r() * UFUK * 0.95, b = (60 + r() * 190) * W / 1600;
        g.save(); g.translate(x, y); g.scale(1, 0.26); isik(g, 0, 0, b, r() < 0.6 ? [22, 30, 42] : [116, 130, 148], 0.2); g.restore();
      }
      // uzak şehir silüeti
      for (let i = 0; i < 60; i++) {
        const x = (i / 60 - 0.5) * 150 + r() * 2, h = 6 + r() * 16, en = 2 + r() * 3.4;
        cokgen(g, renk(66 + r() * 14, 80 + r() * 12, 98 + r() * 10), [x, 0, UZAK], [x + en, 0, UZAK], [x + en, h, UZAK], [x, h, UZAK]);
        for (let p = 0; p < 5; p++) if (r() < 0.7) { g.fillStyle = 'rgba(255,214,150,.5)'; g.fillRect(px(x + r() * en, UZAK), py(1 + r() * (h - 1), UZAK), 1.6, 1.6); }
      }
      // zemin
      k = g.createLinearGradient(0, UFUK, 0, H); k.addColorStop(0, '#5a6a7c'); k.addColorStop(0.2, '#3a4554'); k.addColorStop(1, '#262d37');
      g.fillStyle = k; g.fillRect(0, py(0, UZAK), W, H);
      binalar(g, -1); binalar(g, 1);
      // kaldırımlar ve yan yollar
      for (const y of [-1, 1]) {
        for (let z = 150; z > 10; z -= 2.5) {
          const z0 = Math.max(9, z - 2.5), t = (Math.round(z / 2.5) % 2) * 5;
          cokgen(g, sisli([86 + t, 88 + t, 92 + t], z), [y * 10.4, 0, z], [y * 13.5, 0, z], [y * 13.5, 0, z0], [y * 10.4, 0, z0]);
        }
        cokgen(g, 'rgba(190,196,204,.5)', [y * 10.25, 0, 9], [y * 10.45, 0, 9], [y * 10.45, 0, 150], [y * 10.25, 0, 150]);
        cokgen(g, 'rgba(30,36,44,.55)', [y * YOL, 0, 9], [y * 10.25, 0, 9], [y * 10.25, 0, 150], [y * YOL, 0, 150]);
      }
      // ana yol (yer seviyesi)
      const asfalt = (z) => sisli([47, 52, 60], z);
      for (let z = UZAK; z > TEPE2; z -= 6) cokgen(g, asfalt(z), [-YOL, 0, z], [YOL, 0, z], [YOL, 0, Math.max(TEPE2, z - 6)], [-YOL, 0, Math.max(TEPE2, z - 6)]);
      cokgen(g, asfalt(12), [-YOL, 0, TEPE], [YOL, 0, TEPE], [YOL, 0, 9], [-YOL, 0, 9]);
      // çukur: karşı rampa, dip, yakın rampa ve istinat duvarları (uzaktan yakına)
      for (let z = TEPE2; z > TEPE; z -= 1) {
        const z0 = z - 1, y1 = yolY(z), y0 = yolY(z0), ic = z0 >= KOP1 && z <= KOP2;
        const kar = ic ? 0.42 : 1 - 0.32 * (-(y0 + y1) / 2 / DERIN);
        cokgen(g, sisli([50 * kar, 55 * kar, 63 * kar], z), [-YOL, y1, z], [YOL, y1, z], [YOL, y0, z0], [-YOL, y0, z0]);
        for (const y of [-1, 1]) {
          const t = (z % 4 === 0 ? 0.86 : 1) * kar * (y < 0 ? 1.05 : 0.95);
          cokgen(g, sisli([126 * t, 128 * t, 130 * t], z), [y * YOL, y1, z], [y * YOL, 0.15, z], [y * YOL, 0.15, z0], [y * YOL, y0, z0]);
          cokgen(g, sisli([84 * t, 84 * t, 82 * t], z), [y * YOL, y1, z], [y * YOL, y1 + 0.9, z], [y * YOL, y0 + 0.9, z0], [y * YOL, y0, z0]);
          if (!ic) {
            cokgen(g, sisli([158, 162, 166], z), [y * YOL, 0.15, z], [y * YOL, 0.95, z], [y * YOL, 0.95, z0], [y * YOL, 0.15, z0]);
            cokgen(g, sisli([182, 186, 190], z), [y * YOL, 0.95, z], [y * (YOL + 0.35), 0.95, z], [y * (YOL + 0.35), 0.95, z0], [y * YOL, 0.95, z0]);
          }
        }
        if (ic) cokgen(g, sisli([34, 38, 45], z), [-YOL, -0.45, z], [YOL, -0.45, z], [YOL, -0.45, z0], [-YOL, -0.45, z0]);
      }
      // tünel lambaları
      g.globalCompositeOperation = 'lighter';
      for (const z of [49, 46, 43, 40.6]) for (const y of [-1, 1]) { isik(g, px(y * 5.6, z), py(-1.0, z), 1.7 * F / z, [255, 224, 160], 0.75); yansima(g, y * 5.2, z, -DERIN, 0.5, 1.6, [255, 214, 150], 0.4); }
      g.globalCompositeOperation = 'source-over';
      // yol çizgileri
      for (let z = 150; z > 11; z -= 4) { const z0 = z - 2, y1 = yolY(z), y0 = yolY(z0); if (z < KOP2 + 1 && z0 > KOP1 - 1) continue; cokgen(g, renk(226, 226, 214, kis(1.05 - z / 170, 0.12, 0.72)), [-0.09, y1, z], [0.09, y1, z], [0.09, y0, z0], [-0.09, y0, z0]); }
      cokgen(g, 'rgba(235,235,228,.75)', [0.4, 0, DUR + 0.45], [YOL - 0.4, 0, DUR + 0.45], [YOL - 0.4, 0, DUR], [0.4, 0, DUR]);
      const rr = tohumlu(31);
      for (const z of [96, 74, 55, 36, 25]) { agac(g, -11.7, z + 3, rr); agac(g, 11.7, z + 6, rr); }
      for (const z of [130, 100, 76, 56, 33]) { direk(g, -10.9, z); direk(g, 10.9, z); }

      // ıslak yol katmanı: su birikintileri ve vitrinlerin uzun yansımaları; yağmur başlayınca belirir
      islak = document.createElement('canvas'); islak.width = cv.width; islak.height = cv.height;
      const w = islak.getContext('2d'); w.setTransform(c.getTransform()); const ri = tohumlu(515);
      w.beginPath(); w.moveTo(px(-13.4, 150), py(0, 150)); w.lineTo(px(13.4, 150), py(0, 150)); w.lineTo(px(13.4, 8), py(0, 8)); w.lineTo(px(-13.4, 8), py(0, 8)); w.closePath();
      w.moveTo(px(-YOL, TEPE), py(0, TEPE)); w.lineTo(px(YOL, TEPE), py(0, TEPE)); w.lineTo(px(YOL, KOP1), py(0.3, KOP1)); w.lineTo(px(-YOL, KOP1), py(0.3, KOP1)); w.closePath();
      w.clip('evenodd');
      k = w.createLinearGradient(0, UFUK, 0, H); k.addColorStop(0, 'rgba(150,170,192,.34)'); k.addColorStop(0.3, 'rgba(120,142,166,.2)'); k.addColorStop(1, 'rgba(96,120,146,.1)');
      w.fillStyle = k; w.fillRect(0, 0, W, H);
      for (let i = 0; i < 46; i++) {                   // birikintiler gökyüzünü yansıtır
        const z = 10.5 + ri() * ri() * 70, x = (ri() * 2 - 1) * 12.6, b = (0.5 + ri() * 1.7) * F / z, sx = px(x, z), sy = py(0, z);
        w.save(); w.translate(sx, sy); w.scale(b, b * (0.16 + ri() * 0.08)); const q = w.createRadialGradient(0, 0, 0.1, 0, 0, 1);
        q.addColorStop(0, 'rgba(150,172,196,.32)'); q.addColorStop(0.72, 'rgba(126,148,172,.22)'); q.addColorStop(1, 'rgba(126,148,172,0)'); w.fillStyle = q; w.beginPath(); w.arc(0, 0, 1, 0, 7); w.fill(); w.restore();
      }
      w.globalCompositeOperation = 'lighter';
      const ISIK = [[255, 190, 110], [255, 214, 160], [255, 120, 90], [120, 190, 255], [255, 170, 90]];
      for (const yan of [-1, 1]) for (let i = 0; i < 15; i++) { const z = 13 + i * 5.2 + ri() * 3; yansima(w, yan * (7.4 + ri() * 4.4), z, 0, 0.5 + ri() * 1.1, 4 + ri() * 6, ISIK[(ri() * 5) | 0], 0.2 + ri() * 0.16); }
      for (const z of [130, 100, 76, 56, 33]) for (const x of [-9, 9]) yansima(w, x, z, 0, 0.7, 10, [255, 206, 140], 0.36);
      // ince yüzey pürüzü
      for (let i = 0; i < 420; i++) { const z = 9.5 + ri() * ri() * 60, x = (ri() * 2 - 1) * 13; w.fillStyle = `rgba(190,208,226,${0.03 + ri() * 0.07})`; w.fillRect(px(x, z), py(0, z), (0.2 + ri() * 0.7) * F / z, 1); }

      // üst geçit ayrı katman: altından geçen araç ve suyun önüne gelir
      kopru = document.createElement('canvas'); kopru.width = cv.width; kopru.height = cv.height;
      const q = kopru.getContext('2d'); q.setTransform(c.getTransform());
      cokgen(q, sisli([70, 76, 85], KOP1), [-YOL - 0.4, 0, KOP2], [YOL + 0.4, 0, KOP2], [YOL + 0.4, 0, KOP1], [-YOL - 0.4, 0, KOP1]);
      cokgen(q, 'rgba(230,230,220,.4)', [-YOL, 0, 45.1], [YOL, 0, 45.1], [YOL, 0, 44.9], [-YOL, 0, 44.9]);
    }
    function kopruOnu(g) {
      const z = KOP1, k = F / z;
      cokgen(g, '#878d94', [-YOL - 0.5, -0.5, z], [YOL + 0.5, -0.5, z], [YOL + 0.5, 0.35, z], [-YOL - 0.5, 0.35, z]);
      cokgen(g, '#aab0b6', [-YOL - 0.5, 0.35, z], [YOL + 0.5, 0.35, z], [YOL + 0.5, 0.5, z], [-YOL - 0.5, 0.5, z]);
      cokgen(g, 'rgba(12,16,22,.45)', [-YOL, -0.5, z], [YOL, -0.5, z], [YOL, -0.8, z], [-YOL, -0.8, z]);
      g.strokeStyle = '#59636e'; g.lineWidth = Math.max(1, 0.07 * k); g.beginPath();
      for (let x = -YOL - 0.4; x <= YOL + 0.41; x += 0.8) { g.moveTo(px(x, z), py(0.5, z)); g.lineTo(px(x, z), py(1.5, z)); }
      for (const y of [1.0, 1.5]) { g.moveTo(px(-YOL - 0.4, z), py(y, z)); g.lineTo(px(YOL + 0.4, z), py(y, z)); } g.stroke();
      // yükseklik levhası ve ultrasonik sensör
      const bx = px(0, z), by = py(-0.08, z), bw = 4.6 * k, bh = 0.62 * k;
      g.fillStyle = '#0d4f8f'; g.fillRect(bx - bw / 2, by - bh / 2, bw, bh); g.strokeStyle = '#e8eef4'; g.lineWidth = 1; g.strokeRect(bx - bw / 2 + 1.5, by - bh / 2 + 1.5, bw - 3, bh - 3);
      g.fillStyle = '#fff'; g.font = `700 ${Math.max(7, bh * 0.62)}px "Segoe UI", system-ui, sans-serif`; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText('ALT GEÇİT 1  ·  4,2 m', bx, by + 0.5);
    }

    // ---------------------------------------------------------------- araçlar
    const RENKLER = [[176, 34, 36], [214, 218, 222], [36, 74, 132], [48, 52, 58], [150, 154, 160], [198, 148, 36], [30, 92, 80]];
    let sira = 0;
    const arac = (yon, z) => ({ yon, z, x: yon > 0 ? 3 : -3, hiz: 11, v0: 9.5 + Math.random() * 3, renk: RENKLER[sira++ % RENKLER.length], fren: 0 });
    const araclar = [arac(1, 28), arac(1, 60), arac(1, 104), arac(-1, 34), arac(-1, 88), arac(-1, 128)];
    const ustteki = [{ x: -8, yon: 1, renk: RENKLER[2] }, { x: 26, yon: 1, renk: RENKLER[5] }, { x: 10, yon: -1, renk: RENKLER[1] }];

    function aracHareket(dt) {
      const gecilir = !hedef.kapali && an.su * OLCEK < 0.3;
      for (const a of araclar) {
        let enAz = 1e9;                                // öndeki engele kalan yol
        for (const b of araclar) if (b !== a && b.yon === a.yon) { const m = (b.z - a.z) * a.yon; if (m > 0) enAz = Math.min(enAz, m - 6.4); }
        if (!gecilir) {
          const cizgi = a.yon > 0 ? DUR - 4.6 : DUR2 + 0.8, m = (cizgi - a.z) * a.yon;
          if (m > -1.2) enAz = Math.min(enAz, m);
        }
        const iste = Math.min(a.v0 * (an.yagis > 0.5 ? 0.72 : 1) * (hedef.durum === 'IZLEME' ? 0.6 : 1), Math.sqrt(Math.max(0, enAz) * 5.2));
        a.fren = ara(a.fren, iste < a.hiz - 0.25 || iste < 0.3 ? 1 : 0, 0.2);
        a.hiz += kis(iste - a.hiz, -7 * dt, 2.6 * dt); if (a.hiz < 0.03) a.hiz = 0;
        a.z += a.yon * a.hiz * dt;
        const bos = (z) => !araclar.some((b) => b !== a && b.yon === a.yon && Math.abs(b.z - z) < 9);
        if (a.yon > 0 && a.z > 165) { if (bos(3)) { a.z = 3; a.renk = RENKLER[sira++ % RENKLER.length]; } else a.z = 166; }
        if (a.yon < 0 && a.z < 6) { if (bos(165)) { a.z = 165; a.renk = RENKLER[sira++ % RENKLER.length]; } else a.z = 5; }
      }
      for (const u of ustteki) { u.x += u.yon * 7.5 * dt; if (Math.abs(u.x) > 34) u.x = -u.yon * 34; }
    }
    function aracCiz(a) {
      const g = c, z0 = a.z, z1 = a.z + 4.2, x = a.x, w = 0.92;
      if (z0 < 9.5 || z0 > 160) return;
      const y0 = yolY(z0), y1 = yolY(z1), n = (dx, dy, t) => [x + dx * w, ara(y0, y1, t) + dy, ara(z0, z1, t)];
      const R = (m) => sisli(a.renk.map((v) => Math.min(255, v * m)), z0), k = F / z0;
      const gol = g.createRadialGradient(px(x, z0), py(y0, z0), 0, px(x, z0), py(y0, z0), 1.7 * k); gol.addColorStop(0, 'rgba(5,8,12,.65)'); gol.addColorStop(1, 'rgba(5,8,12,0)');
      g.save(); g.translate(0, py(y0, z0)); g.scale(1, 0.32); g.translate(0, -py(y0, z0)); g.fillStyle = gol; g.fillRect(px(x, z0) - 2 * k, py(y0, z0) - 2 * k, 4 * k, 4 * k); g.restore();
      const yan = x > 0 ? -1 : 1;                      // kameraya dönük yan yüz
      cokgen(g, R(0.6), n(yan, 0.28, 0), n(yan, 0.28, 1), n(yan, 0.85, 1), n(yan, 0.88, 0));
      cokgen(g, R(1.02), n(-1, 0.88, 0), n(1, 0.88, 0), n(1, 0.85, 1), n(-1, 0.85, 1));                  // kaput ve bagaj
      const on = a.yon > 0 ? [0.1, 0.24, 0.66, 0.84] : [0.16, 0.34, 0.76, 0.9];
      cokgen(g, 'rgba(24,32,42,.95)', n(yan * 0.94, 0.88, on[0]), n(yan * 0.94, 0.86, on[3]), n(yan * 0.8, 1.42, on[2]), n(yan * 0.8, 1.42, on[1]));
      cokgen(g, R(1.12), n(-0.8, 1.42, on[1]), n(0.8, 1.42, on[1]), n(0.8, 1.42, on[2]), n(-0.8, 1.42, on[2]));      // tavan
      const cam = g.createLinearGradient(0, py(y0 + 1.42, z0), 0, py(y0 + 0.88, z0)); cam.addColorStop(0, '#46586a'); cam.addColorStop(0.5, '#1c2631'); cam.addColorStop(1, '#131a22');
      cokgen(g, cam, n(-0.94, 0.88, on[0]), n(0.94, 0.88, on[0]), n(0.8, 1.42, on[1]), n(-0.8, 1.42, on[1]));       // yakın cam
      cokgen(g, R(0.82), n(-1, 0.28, 0), n(1, 0.28, 0), n(1, 0.88, 0), n(-1, 0.88, 0));                 // yakın yüz
      cokgen(g, R(1.22), n(-1, 0.84, 0), n(1, 0.84, 0), n(1, 0.88, 0), n(-1, 0.88, 0));
      cokgen(g, R(0.62), n(-1, 0.36, 0), n(1, 0.36, 0), n(1, 0.5, 0), n(-1, 0.5, 0));
      cokgen(g, 'rgba(14,18,24,.95)', n(-0.97, 0.16, 0), n(0.97, 0.16, 0), n(1, 0.36, 0), n(-1, 0.36, 0));
      for (const s of [-1, 1]) { cokgen(g, '#090c10', n(s * 0.98, 0, 0), n(s * 0.74, 0, 0), n(s * 0.74, 0.24, 0), n(s * 0.98, 0.24, 0)); cokgen(g, a.yon > 0 ? 'rgb(150,22,18)' : 'rgb(225,232,240)', n(s * 0.96, 0.6, 0), n(s * 0.62, 0.6, 0), n(s * 0.62, 0.77, 0), n(s * 0.96, 0.77, 0)); }
      cokgen(g, 'rgba(226,230,234,.9)', n(-0.28, 0.42, 0), n(0.28, 0.42, 0), n(0.28, 0.55, 0), n(-0.28, 0.55, 0));  // plaka
      g.globalCompositeOperation = 'lighter';
      for (const s of [-1, 1]) {
        const lx = px(x + s * 0.72 * w, z0), ly = py(y0 + 0.68, z0);
        if (a.yon > 0) { const b = 0.45 + 0.55 * a.fren; isik(g, lx, ly, (0.3 + 0.26 * a.fren) * k, [255, 40, 28], b * 0.8); isik(g, lx, ly, 0.13 * k, [255, 120, 96], 0.9); yansima(g, x + s * 0.72 * w, z0, y0, 0.32, 1.9, [255, 44, 30], 0.42 * b * (0.4 + an.islak)); }
        else { isik(g, lx, ly, 1.15 * k, [236, 240, 255], 0.75); isik(g, lx, ly, 0.24 * k, [255, 255, 255], 1); yansima(g, x + s * 0.72 * w, z0, y0, 0.42, 3.4, [232, 238, 255], 0.42 * (0.35 + an.islak)); }
      }
      g.globalCompositeOperation = 'source-over';
    }
    function ustAracCiz(u) {
      const z = u.yon > 0 ? 42.6 : 47.4; if (Math.abs(u.x) > YOL + 6.5) return;
      const g = c, R = (m) => sisli(u.renk.map((v) => v * m), z);
      const d = (dolgu, ...p) => cokgen(g, dolgu, ...p.map(([a, y]) => [u.x + a * u.yon, y, z]));
      d(R(0.9), [-2.1, 0.3], [2.1, 0.3], [2.1, 0.8], [1.2, 0.92], [-2, 0.92]); d('#27323f', [-1.6, 0.9], [1.1, 0.9], [0.5, 1.42], [-1.1, 1.42]); d(R(1.05), [-1.1, 1.38], [0.5, 1.38], [0.5, 1.46], [-1.1, 1.46]);
      for (const t of [-1.25, 1.25]) { g.fillStyle = '#0c1015'; g.beginPath(); g.arc(px(u.x + t, z), py(0.32, z), 0.32 * F / z, 0, 7); g.fill(); }
      g.globalCompositeOperation = 'lighter'; isik(g, px(u.x + 2.1 * u.yon, z), py(0.66, z), 0.9 * F / z, [240, 244, 255], 0.7); isik(g, px(u.x - 2.1 * u.yon, z), py(0.7, z), 0.5 * F / z, [255, 50, 36], 0.7); g.globalCompositeOperation = 'source-over';
    }

    // ---------------------------------------------------------------- su
    const halkalar = Array.from({ length: 70 }, () => ({ u: Math.random(), v: Math.random(), t: Math.random() }));
    function suCiz() {
      const der = an.su * OLCEK; if (der < 0.02) return;
      const y = -DERIN + der, e = der / DERIN, zy = DIP - e * (DIP - TEPE), zu = DIP2 + e * (TEPE2 - DIP2);
      const g = c, yy = py(y, zy), yu = py(y, zu);
      g.save(); g.beginPath(); g.moveTo(px(-YOL, zy), yy);
      for (let i = 0; i <= 24; i++) { const x = ara(-YOL, YOL, i / 24); g.lineTo(px(x, zy), yy + Math.sin(i * 1.7 + an.t * 1.6) * 1.6 + Math.sin(i * 0.8 - an.t) * 1.4); }
      g.lineTo(px(YOL, zu), yu); g.lineTo(px(-YOL, zu), yu); g.closePath(); g.clip();
      const k = g.createLinearGradient(0, yu, 0, yy), sig = kis(der / 0.5, 0.45, 1);
      k.addColorStop(0, renk(96, 108, 116, 0.95 * sig)); k.addColorStop(0.45, renk(62, 70, 74, 0.95 * sig)); k.addColorStop(1, renk(74, 72, 62, 0.82 * sig));
      g.fillStyle = k; g.fillRect(0, yu - 2, W, yy - yu + 8);
      // köprünün ve duvarların yansıması
      cokgen(g, 'rgba(14,18,24,.5)', [-YOL, y, KOP1 + 6], [YOL, y, KOP1 + 6], [YOL, y, KOP1 - 3.4], [-YOL, y, KOP1 - 3.4]);
      for (const s of [-1, 1]) cokgen(g, 'rgba(172,178,184,.16)', [s * YOL, y, zy], [s * YOL, y, zu], [s * (YOL - 1.6), y, zu], [s * (YOL - 1.6), y, zy]);
      g.globalCompositeOperation = 'lighter';
      for (const z of [46, 40.6]) for (const s of [-1, 1]) yansima(g, s * 5.1 + Math.sin(an.t * 2 + z) * 0.08, z, y, 0.5, 2.4, [255, 220, 156], 0.5);
      const uy = hedef.durum === 'YUKSEK' ? [255, 48, 36] : hedef.durum === 'IZLEME' ? [255, 190, 50] : [70, 230, 140];
      for (const s of [-1, 1]) yansima(g, s * 4.6 + Math.sin(an.t * 1.7) * 0.1, Math.max(zy + 0.5, KOP1 - 6), y, 0.7, 2.6, uy, 0.3);
      // ışıltılı dalga çizgileri
      g.lineWidth = 1;
      for (let i = 0; i < 34; i++) {
        const z = ara(zy, Math.min(zu, KOP1 + 4), ((i * 0.6180339) + an.t * 0.012) % 1), x = ((i * 2.399) % (2 * YOL)) - YOL, b = 0.5 + (i % 5) * 0.28;
        g.strokeStyle = renk(206, 218, 228, 0.1 + 0.1 * Math.sin(an.t * 2.1 + i)); g.beginPath(); g.moveTo(px(x - b, z), py(y, z)); g.quadraticCurveTo(px(x, z), py(y, z) - 2, px(x + b, z), py(y, z)); g.stroke();
      }
      // damla halkaları
      if (an.yagis > 0.02) for (let i = 0; i < halkalar.length * an.yagis; i++) {
        const h = halkalar[i], z = ara(zy + 0.3, KOP1 - 0.4, h.v); if (z < zy) continue;
        const x = (h.u * 2 - 1) * (YOL - 0.3), rr = (0.06 + h.t * 0.5) * F / z;
        g.strokeStyle = renk(222, 232, 240, (1 - h.t) * 0.6); g.beginPath(); g.ellipse(px(x, z), py(y, z), rr, rr * 0.26, 0, 0, 7); g.stroke();
      }
      g.globalCompositeOperation = 'source-over'; g.restore();
      // kıyı köpüğü
      g.strokeStyle = 'rgba(214,220,222,.4)'; g.lineWidth = 1.6; g.beginPath();
      for (let i = 0; i <= 24; i++) { const x = ara(-YOL, YOL, i / 24), sy = yy + Math.sin(i * 1.7 + an.t * 1.6) * 1.6 + Math.sin(i * 0.8 - an.t) * 1.4; i ? g.lineTo(px(x, zy), sy) : g.moveTo(px(x, zy), sy); } g.stroke();
    }
    function cetvel() {                                // sağ duvardaki seviye cetveli
      const z = KOP1 - 0.6, x = YOL - 0.05, k = F / z, sx = px(x, z);
      for (let i = 0; i < 8; i++) { c.fillStyle = i % 2 ? '#f2f2ee' : (i >= 6 ? '#d63a32' : i >= 3 ? '#e29a1c' : '#2a3038'); c.fillRect(sx - 0.42 * k, py(-DERIN + (i + 1) * 0.25, z), 0.34 * k, 0.25 * k + 0.5); }
    }

    // ---------------------------------------------------------------- saha donanımı
    function trafikIsigi(x, z) {
      const g = c, k = F / z, sx = px(x, z), b = 0.62 * k, h = 1.75 * k, ust = py(4.3, z);
      g.fillStyle = '#20262e'; g.fillRect(sx - 0.07 * k, ust, 0.14 * k, py(0, z) - ust);
      g.fillStyle = '#0d1217'; g.beginPath(); g.roundRect(sx - b / 2, ust - h * 0.2, b, h, 0.12 * k); g.fill();
      const d = hedef.durum, yan = d !== 'YUKSEK' || Math.floor(an.t * 2) % 2 === 0;
      [['YUKSEK', [255, 52, 38]], ['IZLEME', [255, 190, 40]], ['NORMAL', [60, 236, 130]]].forEach(([ad, rgb], i) => {
        const y = ust + h * (0.02 + i * 0.29), acik = d === ad && yan;
        g.fillStyle = acik ? renk(...rgb) : renk(...rgb.map((v) => v * 0.17)); g.beginPath(); g.arc(sx, y, 0.2 * k, 0, 7); g.fill();
        if (acik) { g.globalCompositeOperation = 'lighter'; isik(g, sx, y, 1.9 * k, rgb, 0.8); yansima(g, x, z, 0, 0.55, 3.4, rgb, 0.5 * (0.35 + an.islak)); g.globalCompositeOperation = 'source-over'; }
      });
    }
    function bariyer(yan) {
      const g = c, z = DUR + 1.1, k = F / z, x0 = yan * (YOL + 0.55), sx = px(x0, z), my = py(1.05, z), boy = 5.9 * k, ac = (1 - an.kol) * Math.PI / 2 * 0.97;
      g.fillStyle = '#d99a12'; g.beginPath(); g.roundRect(sx - 0.24 * k, py(1.25, z), 0.48 * k, py(0, z) - py(1.25, z), 0.06 * k); g.fill();
      g.fillStyle = 'rgba(0,0,0,.28)'; g.fillRect(sx - 0.24 * k, py(0.7, z), 0.48 * k, 0.1 * k);
      g.save(); g.translate(sx, my); g.rotate(yan > 0 ? Math.PI + ac : -ac);
      const e = 0.15 * k;
      for (let i = 0; i < 10; i++) { g.fillStyle = i % 2 ? '#d8302a' : '#f3f4f2'; g.fillRect(i * boy / 10, -e / 2, boy / 10 + 0.5, e); }
      g.fillStyle = 'rgba(0,0,0,.2)'; g.fillRect(0, e * 0.12, boy, e * 0.38);
      if (an.kol > 0.05 && Math.floor(an.t * 2.4) % 2 === 0) { g.globalCompositeOperation = 'lighter'; for (const t of [0.35, 0.66, 0.97]) isik(g, boy * t, 0, 0.62 * k, [255, 46, 34], 0.9); }
      g.restore(); g.globalCompositeOperation = 'source-over';
    }
    function pano() {                                  // değişken mesaj panosu
      const g = c, z = 26, k = F / z, x0 = px(6.95, z), x1 = px(12.6, z), y0 = py(6.15, z), y1 = py(3.85, z), w = x1 - x0, h = y1 - y0;
      g.fillStyle = '#2a323b'; g.fillRect(px(9.8, z) - 0.12 * k, y1, 0.24 * k, py(0, z) - y1);
      g.fillStyle = '#0a0e13'; g.beginPath(); g.roundRect(x0, y0, w, h, 5); g.fill(); g.strokeStyle = '#46525f'; g.lineWidth = 2; g.stroke();
      const M = { NORMAL: ['ALT GEÇİT AÇIK', 'İYİ YOLCULUKLAR', [120, 240, 150]], IZLEME: ['DİKKAT', 'SU BİRİKİYOR', [255, 190, 60]], YUKSEK: ['ALT GEÇİT KAPALI', 'DİĞER YOLU KULLANIN', [255, 92, 66]] }[hedef.durum] || ['—', '', [160, 170, 180]];
      g.save(); g.shadowColor = renk(...M[2], 0.9); g.shadowBlur = 9; g.fillStyle = renk(...M[2]); g.textAlign = 'center'; g.textBaseline = 'middle';
      const yaz = (s, y, b) => { g.font = `700 ${b}px Consolas, "Cascadia Mono", monospace`; const o = Math.min(1, w * 0.92 / g.measureText(s).width); g.font = `700 ${b * o}px Consolas, "Cascadia Mono", monospace`; g.fillText(s, (x0 + x1) / 2, y); };
      yaz(M[0], y0 + h * 0.34, h * 0.27); yaz(M[1], y0 + h * 0.7, h * 0.22); g.restore();
      g.globalCompositeOperation = 'lighter'; yansima(g, 9.8, z, 0, 4.4, 4.2, M[2], 0.1 * (0.4 + an.islak)); g.globalCompositeOperation = 'source-over';
    }
    function siren() {
      if (hedef.durum !== 'YUKSEK') return;
      const z = KOP1, a = 0.5 + 0.5 * Math.sin(an.t * 7);
      c.globalCompositeOperation = 'lighter';
      isik(c, px(-YOL - 0.2, z), py(1.8, z), 3.6 * F / z, [255, 40, 30], 0.85 * a); isik(c, px(YOL + 0.2, z), py(1.8, z), 3.6 * F / z, [255, 40, 30], 0.85 * (1 - a));
      c.globalCompositeOperation = 'source-over';
    }

    // ---------------------------------------------------------------- yağmur
    const damla = Array.from({ length: 620 }, (_, i) => ({ x: Math.random(), y: Math.random(), d: i % 3, h: 0.8 + Math.random() * 0.5 }));
    const sicrama = Array.from({ length: 150 }, () => ({ x: Math.random(), z: Math.random(), t: Math.random() }));
    const cam = Array.from({ length: 34 }, () => ({ x: Math.random(), y: Math.random(), r: 1.6 + Math.random() * 4.4, v: Math.random() < 0.25 ? 0.01 + Math.random() * 0.03 : 0 }));
    function yagmur(dt) {
      const g = c, y = an.yagis; if (y < 0.01) return;
      const n = Math.floor(damla.length * kis(0.16 + y * 0.84, 0, 1)), ol = H / 680;
      for (let kat = 0; kat < 3; kat++) {              // uzak, orta, yakın damlalar
        const boy = [15, 27, 50][kat] * ol * (0.75 + y * 0.45), egim = 0.11 + y * 0.07;
        g.strokeStyle = `rgba(206,220,234,${[0.2, 0.27, 0.32][kat]})`; g.lineWidth = [0.8, 1.15, 1.9][kat]; g.beginPath();
        for (let i = kat; i < n; i += 3) {
          const d = damla[i]; d.y += dt * d.h * [1.25, 1.75, 2.5][kat]; if (d.y > 1.05) { d.y = -0.08; d.x = Math.random() * 1.15; }
          const sx = d.x * W - d.y * H * egim, sy = d.y * H; g.moveTo(sx, sy); g.lineTo(sx - boy * egim, sy + boy);
        }
        g.stroke();
      }
      g.lineWidth = 1;
      for (let i = 0; i < sicrama.length * y; i++) {   // yola çarpan damlalar
        const s = sicrama[i]; s.t += dt * 3.4; if (s.t > 1) { s.t = 0; s.x = Math.random(); s.z = Math.random(); }
        const z = 10 + s.z * s.z * 60, x = (s.x * 2 - 1) * 13; if (Math.abs(x) < YOL && z > TEPE && z < TEPE2) continue;
        const rr = (0.05 + s.t * 0.2) * F / z; g.strokeStyle = renk(216, 228, 238, (1 - s.t) * 0.5); g.beginPath(); g.ellipse(px(x, z), py(0, z), rr, rr * 0.3, 0, 0, 7); g.stroke();
        if (s.t < 0.45) { g.beginPath(); g.moveTo(px(x, z), py(0, z)); g.lineTo(px(x, z) + rr * 0.6, py(0.16, z)); g.moveTo(px(x, z), py(0, z)); g.lineTo(px(x, z) - rr * 0.6, py(0.14, z)); g.stroke(); }
      }
      // sis perdesi
      const k = g.createLinearGradient(0, 0, 0, H); k.addColorStop(0, `rgba(120,138,156,${0.1 * y})`); k.addColorStop(0.35, `rgba(134,150,168,${0.24 * y})`); k.addColorStop(1, 'rgba(120,138,156,0)');
      g.fillStyle = k; g.fillRect(0, 0, W, H);
      // kamera camındaki damlalar
      for (const d of cam) {
        d.y += d.v * dt * (0.5 + y); if (d.y > 1.03) { d.y = -0.03; d.x = Math.random(); }
        const sx = d.x * W, sy = d.y * H, r = d.r * ol, a = kis(y * 1.4, 0, 1);
        const q = g.createRadialGradient(sx - r * 0.3, sy + r * 0.35, r * 0.1, sx, sy, r); q.addColorStop(0, renk(228, 238, 246, 0.42 * a)); q.addColorStop(0.7, renk(120, 138, 156, 0.18 * a)); q.addColorStop(1, renk(12, 18, 26, 0.38 * a));
        g.fillStyle = q; g.beginPath(); g.ellipse(sx, sy, r, r * 1.16, 0, 0, 7); g.fill();
      }
    }

    // ---------------------------------------------------------------- kare
    function ciz(dt) {
      an.t += dt;
      const y = 1 - Math.exp(-dt * 1.6);
      an.yagis = ara(an.yagis, hedef.yagis, y); an.su = ara(an.su, hedef.su, y); an.kol += kis((hedef.kapali ? 1 : 0) - an.kol, -dt * 0.8, dt * 0.8);
      an.islak = ara(an.islak, hedef.yagis > 0.02 ? 1 : 0.35, 1 - Math.exp(-dt * 0.35));
      for (const h of halkalar) { h.t += dt * 1.5; if (h.t > 1) { h.t = 0; h.u = Math.random(); h.v = Math.random(); } }
      aracHareket(Math.min(dt, 0.1));

      c.globalAlpha = 1; c.drawImage(arka, 0, 0, W, H);
      c.globalAlpha = kis((an.islak - 0.3) / 0.7, 0.04, 1); c.drawImage(islak, 0, 0, W, H); c.globalAlpha = 1;
      const s = araclar.slice().sort((a, b) => b.z - a.z);
      for (const a of s) if (a.z >= TEPE2 - 4) aracCiz(a);
      for (const a of s) if (a.z < TEPE2 - 4 && a.z >= KOP1 - 4) aracCiz(a);
      suCiz(); cetvel();
      c.drawImage(kopru, 0, 0, W, H);
      ustAracCiz(ustteki[2]); ustAracCiz(ustteki[0]); ustAracCiz(ustteki[1]);
      kopruOnu(c); siren(); pano();
      for (const a of s) if (a.z < KOP1 - 4 && a.z >= DUR - 1) aracCiz(a);
      trafikIsigi(-YOL - 1.75, DUR + 1.6); trafikIsigi(YOL + 1.75, DUR + 1.6);
      bariyer(-1); bariyer(1);
      for (const a of s) if (a.z < DUR - 1) aracCiz(a);
      yagmur(dt);
      const v = c.createRadialGradient(W / 2, H * 0.52, H * 0.45, W / 2, H * 0.52, W * 0.66); v.addColorStop(0, 'rgba(4,8,14,0)'); v.addColorStop(1, 'rgba(4,8,14,.52)');
      c.fillStyle = v; c.fillRect(0, 0, W, H);
    }

    function boyut() {
      const r = cv.getBoundingClientRect(); if (!r.width || !r.height) return false;
      const dpr = Math.min(window.devicePixelRatio || 1, 1.5);
      if (cv.width === Math.round(r.width * dpr) && cv.height === Math.round(r.height * dpr) && arka) return true;
      W = r.width; H = r.height; cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); c.setTransform(dpr, 0, 0, dpr, 0, 0);
      UFUK = H * 0.21; F = Math.min(H * 1.68, W * 0.95); CX = W * 0.47;
      katmanlar(); return true;
    }
    let onceki = 0, gorunur = true;
    if ('IntersectionObserver' in window) new IntersectionObserver((e) => { gorunur = e[0].isIntersecting; }).observe(cv);
    function dongu(t) {
      const dt = (t - onceki) / 1000, aralik = azHareket ? 1 : 0.03;
      if (dt >= aralik) { onceki = t; if (gorunur && boyut()) ciz(Math.min(dt, azHareket ? 1 : 0.1)); }
      requestAnimationFrame(dongu);
    }
    requestAnimationFrame(dongu);

    return {
      guncelle(d) { Object.assign(hedef, oku(d)); },
    };
  }

  window.Sokak = { kur, oku, OLCEK };
})();
