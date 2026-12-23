/*
 * Sokak sahnesinin dokuları: asfalt, beton, bina cepheleri, dükkânlar, levhalar.
 * Hepsi açılışta tarayıcıda üretilir; dışarıdan resim dosyası kullanılmaz.
 */
import * as T from './three-secki.min.js';

export function tohumlu(t) { return () => { t = (t * 16807) % 2147483647; return (t - 1) / 2147483646; }; }
const kis = (v, a, b) => Math.max(a, Math.min(b, v));
const ara = (a, b, t) => a + (b - a) * t;
function tuval(w, h) { const c = document.createElement('canvas'); c.width = w; c.height = h; return [c, c.getContext('2d', { willReadFrequently: true })]; }

export function doku(c, { veri = false, tekrar = true } = {}) {
  const t = new T.CanvasTexture(c);
  t.colorSpace = veri ? T.NoColorSpace : T.SRGBColorSpace;
  t.wrapS = t.wrapT = tekrar ? T.RepeatWrapping : T.ClampToEdgeWrapping;
  t.anisotropy = 8;
  return t;
}

/** Kenarları birbirine uyan (döşenebilir) yumuşak gürültü. */
function gurultu(n, r) {
  const g = Float32Array.from({ length: n * n }, r);
  return (u, v) => {
    const x = u * n, y = v * n, i = Math.floor(x), j = Math.floor(y);
    let a = x - i, b = y - j; a = a * a * (3 - 2 * a); b = b * b * (3 - 2 * b);
    const i0 = i % n, i1 = (i + 1) % n, j0 = (j % n) * n, j1 = ((j + 1) % n) * n;
    return ara(ara(g[j0 + i0], g[j0 + i1], a), ara(g[j1 + i0], g[j1 + i1], a), b);
  };
}
function pikselle(n, f) {
  const [c, g] = tuval(n, n), im = g.createImageData(n, n);
  for (let j = 0, k = 0; j < n; j++) for (let i = 0; i < n; i++, k += 4) {
    const p = f(i / n, j / n); im.data[k] = p[0]; im.data[k + 1] = p[1]; im.data[k + 2] = p[2]; im.data[k + 3] = 255;
  }
  g.putImageData(im, 0, 0); return [c, g];
}

/** R: renk oynaması, G: yükseklik, B: çatlak ve ek yeri */
export function asfalt() {
  const r = tohumlu(11), a = gurultu(8, r), b = gurultu(32, r), c = gurultu(110, r), d = gurultu(210, r), e = gurultu(14, r), f = gurultu(28, r);
  const [cv] = pikselle(512, (u, v) => {
    const ince = r(), tas = d(u, v);
    const renk = 128 + 60 * (a(u, v) - 0.5) + 46 * (b(u, v) - 0.5) + 70 * (c(u, v) - 0.5) + 70 * (ince - 0.5) * tas;
    const cat = Math.abs(e(u, v) * 0.72 + f(u, v) * 0.28 - 0.5) < 0.008 && a(v, u) > 0.52 ? 255 : 0;
    return [kis(renk, 0, 255), 255 * kis(tas * 0.6 + c(u, v) * 0.4, 0, 1), cat];
  });
  return doku(cv, { veri: true });
}

/** Yağmurla kirlenmiş beton: 4 m × 4 m */
export function beton() {
  const r = tohumlu(29), a = gurultu(5, r), b = gurultu(18, r), c = gurultu(90, r);
  const [cv, g] = pikselle(512, (u, v) => {
    const s = 150 + 34 * (a(u, v) - 0.5) + 30 * (b(u, v) - 0.5) + 22 * (c(u, v) - 0.5) + 10 * (r() - 0.5);
    return [s, s * 0.985, s * 0.95];
  });
  g.fillStyle = 'rgba(40,40,40,.5)'; g.fillRect(0, 0, 512, 3); g.fillRect(0, 0, 3, 512); g.fillStyle = 'rgba(210,210,205,.16)'; g.fillRect(3, 3, 2, 509);
  for (const x of [90, 422]) for (const y of [110, 400]) { g.fillStyle = 'rgba(30,30,30,.5)'; g.beginPath(); g.arc(x, y, 5, 0, 7); g.fill(); }
  for (let i = 0; i < 46; i++) {                        // su izleri
    const x = r() * 512, w = 3 + r() * 20, h = 120 + r() * 380, k = g.createLinearGradient(0, 0, 0, h);
    k.addColorStop(0, `rgba(28,30,28,${0.12 + r() * 0.22})`); k.addColorStop(1, 'rgba(28,30,28,0)'); g.fillStyle = k; g.fillRect(x, 0, w, h);
  }
  return doku(cv);
}

// ------------------------------------------------------------------ bina cephesi
// 1024 px = 16 m; 5 açıklık × 5 kat, her biri 3,2 m. Balkon ve denizlik geometrisi aynı ızgaraya oturur.
export const ACIKLIK = 3.2;
export const CEPHELER = [
  { renk: [168, 156, 136], dogr: '#e6e2d8', balkon: [1, 3], tugla: false },
  { renk: [132, 126, 120], dogr: '#4a3b30', balkon: [0, 4], tugla: false },
  { renk: [124, 78, 60], dogr: '#dcd8cf', balkon: [2], tugla: true },
  { renk: [176, 172, 164], dogr: '#3c4248', balkon: [1, 2, 4], tugla: false },
  { renk: [150, 128, 104], dogr: '#e2ddd2', balkon: [0, 2], tugla: false },
];
const ISIKLAR = [[255, 206, 140], [255, 190, 116], [255, 222, 176], [226, 236, 255], [255, 176, 96]];

export function cephe(tip, tohum) {
  const r = tohumlu(tohum), B = 1024, m = 64, [c, g] = tuval(B, B), [ec, e] = tuval(B, B);
  g.fillStyle = `rgb(${tip.renk})`; g.fillRect(0, 0, B, B); e.fillStyle = '#000'; e.fillRect(0, 0, B, B);
  if (tip.tugla) for (let y = 0; y < B; y += 6) for (let x = (y / 6 % 2) * 7; x < B; x += 14) { const s = r() * 34 - 17; g.fillStyle = `rgb(${tip.renk.map((v) => (v + s) | 0)})`; g.fillRect(x, y, 13, 5); }
  for (let i = 0; i < 260; i++) { const x = r() * B, y = r() * B, q = 30 + r() * 130, k = g.createRadialGradient(x, y, 0, x, y, q), t = r() < 0.55 ? '20,20,22' : '240,236,226'; k.addColorStop(0, `rgba(${t},.05)`); k.addColorStop(1, `rgba(${t},0)`); g.fillStyle = k; g.fillRect(x - q, y - q, 2 * q, 2 * q); }
  const iz = (x, y, w, h, a) => { const k = g.createLinearGradient(0, y, 0, y + h); k.addColorStop(0, `rgba(24,22,20,${a})`); k.addColorStop(1, 'rgba(24,22,20,0)'); g.fillStyle = k; g.fillRect(x, y, w, h); };
  const M = ACIKLIK * m;
  for (let kat = 0; kat < 5; kat++) {
    const y0 = kat * M;
    g.fillStyle = 'rgba(0,0,0,.2)'; g.fillRect(0, y0 + M - 12, B, 3); g.fillStyle = 'rgba(255,255,255,.1)'; g.fillRect(0, y0 + M - 16, B, 4);
    for (let ac = 0; ac < 5; ac++) {
      const balkon = tip.balkon.includes(ac), w = (balkon ? 2.35 : 1.35 + 0.55 * ((ac * 7 + 3) % 3 === 0)) * m, h = (balkon ? 2.15 : 1.45) * m;
      const x = ac * M + (M - w) / 2, y = y0 + M - 16 - (balkon ? 0 : 0.92 * m) - h, dogr = tip.dogr;
      iz(x - 6, y + h + 5, 9, 60 + r() * 90, 0.3); iz(x + w - 3, y + h + 5, 9, 60 + r() * 90, 0.3);
      g.fillStyle = 'rgba(0,0,0,.42)'; g.fillRect(x - 5, y - 6, w + 10, h + 9);       // pencere boşluğunun gölgesi
      g.fillStyle = dogr; g.fillRect(x, y, w, h);
      const bol = balkon ? 3 : w > 100 ? 3 : 2, cw = (w - 5 * (bol + 1)) / bol;
      const acik = r() < 0.4, ton = ISIKLAR[(r() * ISIKLAR.length) | 0], guc = 0.35 + r() * 0.65, perde = r(), stor = r() < 0.3 ? r() * 0.7 : 0, tv = acik && r() < 0.08;
      for (let i = 0; i < bol; i++) {
        const cx = x + 5 + i * (cw + 5), cy = y + 5, ch = h - 10;
        const k = g.createLinearGradient(cx, cy, cx + cw * 0.5, cy + ch); k.addColorStop(0, '#39444f'); k.addColorStop(0.5, '#1b222a'); k.addColorStop(1, '#12171d'); g.fillStyle = k; g.fillRect(cx, cy, cw, ch);
        if (perde > 0.35) { g.fillStyle = 'rgba(200,196,186,.16)'; g.fillRect(cx, cy, cw, ch); }
        if (acik) {
          e.save(); e.beginPath(); e.rect(cx, cy, cw, ch); e.clip();
          const t = tv ? [120, 160, 255] : ton, R = (s) => `rgb(${t.map((v) => (v * s * guc) | 0)})`;
          const q = e.createLinearGradient(0, cy, 0, cy + ch); q.addColorStop(0, R(0.95)); q.addColorStop(0.55, R(0.62)); q.addColorStop(1, R(0.3)); e.fillStyle = q; e.fillRect(cx, cy, cw, ch);
          const lx = x + w * 0.5, ly = y + h * 0.16, l = e.createRadialGradient(lx, ly, 2, lx, ly, w * 0.7); l.addColorStop(0, 'rgba(255,246,226,.95)'); l.addColorStop(0.12, 'rgba(255,236,200,.5)'); l.addColorStop(1, 'rgba(255,220,170,0)'); e.fillStyle = l; e.fillRect(cx, cy, cw, ch);
          e.fillStyle = 'rgba(10,8,6,.62)'; if (perde < 0.4) { e.fillRect(x + w * 0.08, y + h * (0.66 + 0.1 * r()), w * 0.36, h); e.fillRect(x + w * 0.62, y + h * 0.4, w * 0.18, h); }
          if (perde > 0.35) { e.fillStyle = `rgba(${t.map((v) => (v * 0.75) | 0)},.5)`; e.fillRect(cx, cy, cw, ch); for (let s = cx; s < cx + cw; s += 5 + r() * 5) { e.fillStyle = `rgba(0,0,0,${0.08 + r() * 0.2})`; e.fillRect(s, cy, 2 + r() * 2, ch); } }
          if (perde > 0.2) { e.fillStyle = 'rgba(20,10,4,.55)'; if (i === 0) e.fillRect(cx, cy, cw * 0.4, ch); if (i === bol - 1) e.fillRect(cx + cw * 0.6, cy, cw * 0.4, ch); }
          e.restore();
        }
        if (stor) { g.fillStyle = '#b9b5ab'; g.fillRect(cx, cy, cw, ch * stor); e.fillStyle = '#000'; e.fillRect(cx, cy, cw, ch * stor); for (let s = cy; s < cy + ch * stor; s += 4) { g.fillStyle = 'rgba(0,0,0,.2)'; g.fillRect(cx, s, cw, 1); } }
        g.fillStyle = 'rgba(190,210,230,.07)'; g.beginPath(); g.moveTo(cx + cw * 0.2, cy); g.lineTo(cx + cw * 0.6, cy); g.lineTo(cx + cw * 0.2, cy + ch); g.lineTo(cx, cy + ch); g.fill();
      }
      if (!balkon && r() < 0.22) {                     // klima dış ünitesi
        const kx = x + w * 0.1, ky = y + h + 16; g.fillStyle = 'rgba(0,0,0,.35)'; g.fillRect(kx + 3, ky + 4, 52, 36); g.fillStyle = '#c9c8c2'; g.fillRect(kx, ky, 52, 34); g.fillStyle = '#5b5e60'; g.beginPath(); g.arc(kx + 19, ky + 17, 13, 0, 7); g.fill(); iz(kx + 8, ky + 34, 6, 70, 0.4);
      }
    }
  }
  for (const x of [M - 5, 4 * M - 5]) { g.fillStyle = 'rgba(0,0,0,.3)'; g.fillRect(x + 7, 0, 4, B); g.fillStyle = '#8b8881'; g.fillRect(x, 0, 8, B); }   // yağmur olukları
  return { renk: doku(c), isik: doku(ec) };
}

/** Yan cephe: az pencereli, sıvası kirlenmiş duvar */
export function yanDuvar() {
  const r = tohumlu(77), [c, g] = tuval(512, 512);
  g.fillStyle = '#8f8a82'; g.fillRect(0, 0, 512, 512);
  for (let i = 0; i < 160; i++) { const x = r() * 512, y = r() * 512, q = 20 + r() * 90, k = g.createRadialGradient(x, y, 0, x, y, q), t = r() < 0.6 ? '30,30,32' : '230,226,216'; k.addColorStop(0, `rgba(${t},.08)`); k.addColorStop(1, `rgba(${t},0)`); g.fillStyle = k; g.fillRect(0, 0, 512, 512); }
  for (let i = 0; i < 50; i++) { const x = r() * 512, h = 100 + r() * 400, k = g.createLinearGradient(0, 0, 0, h); k.addColorStop(0, 'rgba(20,20,20,.22)'); k.addColorStop(1, 'rgba(20,20,20,0)'); g.fillStyle = k; g.fillRect(x, 0, 3 + r() * 14, h); }
  return doku(c);
}

// ------------------------------------------------------------------ dükkânlar: 4 × 2 göz, her göz 6,4 m × 4 m
const DUKKAN = [
  ['ECZANE', '#0d5b3a', '#f4fff8', [214, 240, 255], 'raf'], ['FIRIN', '#5a2c12', '#ffd9a0', [255, 206, 140], 'raf'],
  ['KAFE', '#1d1714', '#ffcf8a', [255, 180, 104], 'masa'], ['', '#4d5154', '#4d5154', null, 'kepenk'],
  ['KİTABEVİ', '#26355e', '#fff2d6', [255, 222, 170], 'raf'], ['MARKET', '#a01f1c', '#ffffff', [236, 244, 255], 'raf'],
  ['', '#5c574f', '#5c574f', null, 'kepenk'], ['ÇİÇEKÇİ', '#2e4a2c', '#f2ffe2', [255, 232, 196], 'cicek'],
];
export const DUKKAN_ISIK = DUKKAN.map((d) => (d[3] ? d[3].map((v) => (v / 255) ** 2.2) : [0, 0, 0]));

export function dukkanlar() {
  const r = tohumlu(5), W = 512, H = 320, [c, g] = tuval(W * 4, H * 2), [ec, e] = tuval(W * 4, H * 2);
  e.fillStyle = '#000'; e.fillRect(0, 0, W * 4, H * 2);
  DUKKAN.forEach(([ad, tabela, yazi, isik, tur], i) => {
    const X = (i % 4) * W, Y = i < 4 ? 0 : H;
    g.fillStyle = '#35373a'; g.fillRect(X, Y, W, H); g.fillStyle = tabela; g.fillRect(X + 6, Y + 10, W - 12, 58); g.fillStyle = 'rgba(0,0,0,.4)'; g.fillRect(X, Y + 68, W, 8);
    const vx = X + 14, vy = Y + 82, vw = W - 28, vh = H - 82 - 26;
    if (tur === 'kepenk') {
      for (let y = vy; y < vy + vh; y += 9) { g.fillStyle = '#7d8082'; g.fillRect(vx, y, vw, 6); g.fillStyle = '#4b4e51'; g.fillRect(vx, y + 6, vw, 3); }
      for (let k = 0; k < 30; k++) { g.fillStyle = `rgba(30,26,20,${r() * 0.22})`; g.fillRect(vx + r() * vw, vy, 6 + r() * 30, vh * r()); }
      return;
    }
    const R = (s) => `rgb(${isik.map((v) => (v * s) | 0)})`;
    e.save(); e.beginPath(); e.rect(vx, vy, vw, vh); e.clip();
    const k = e.createLinearGradient(0, vy, 0, vy + vh); k.addColorStop(0, R(0.95)); k.addColorStop(0.5, R(0.68)); k.addColorStop(1, R(0.36)); e.fillStyle = k; e.fillRect(vx, vy, vw, vh);
    for (let s = 0; s < 5; s++) { const lx = vx + vw * (0.1 + 0.2 * s), q = e.createRadialGradient(lx, vy + 12, 1, lx, vy + 12, 60); q.addColorStop(0, '#fff'); q.addColorStop(0.15, 'rgba(255,250,235,.6)'); q.addColorStop(1, 'rgba(255,240,210,0)'); e.fillStyle = q; e.fillRect(vx, vy, vw, vh); }
    e.filter = tur === 'masa' ? 'blur(4px)' : 'blur(1.8px)';
    if (tur === 'raf' || tur === 'cicek') {
      for (let raf = 0; raf < 4; raf++) {
        const ry = vy + 52 + raf * 40; e.fillStyle = 'rgba(40,28,18,.65)'; e.fillRect(vx, ry + 27, vw, 5);
        for (let x = vx + 4; x < vx + vw; x += 7 + r() * 9) { const t = r() * 360, h = 10 + r() * 17; e.fillStyle = tur === 'cicek' ? `hsla(${[340, 20, 52, 110, 130][(r() * 5) | 0]},62%,${26 + r() * 30}%,.95)` : `hsla(${t},38%,${18 + r() * 42}%,.9)`; e.fillRect(x, ry + 27 - h, 5 + r() * 7, h); }
      }
    } else {
      for (let m = 0; m < 5; m++) { const x = vx + 30 + m * vw / 5; e.fillStyle = 'rgba(34,20,12,.62)'; e.fillRect(x, vy + vh - 62, 52, 7); e.fillRect(x + 23, vy + vh - 60, 6, 60); if (r() < 0.75) { e.beginPath(); e.arc(x + 8, vy + vh - 96, 9, 0, 7); e.fill(); e.fillRect(x - 3, vy + vh - 88, 24, 60); } }
      for (let m = 0; m < 6; m++) { const x = vx + 40 + m * vw / 6, q = e.createRadialGradient(x, vy + 50, 1, x, vy + 50, 26); q.addColorStop(0, '#fff6da'); q.addColorStop(0.3, 'rgba(255,196,110,.8)'); q.addColorStop(1, 'rgba(255,170,80,0)'); e.fillStyle = q; e.fillRect(x - 30, vy + 20, 60, 60); }
    }
    e.filter = 'none'; e.restore();
    g.fillStyle = '#0e1114'; g.fillRect(vx, vy, vw, vh);
    for (const x of [0, 0.31, 0.62, 0.78, 1]) for (const q of [g, e]) { q.fillStyle = q === g ? '#1d2023' : '#000'; q.fillRect(vx + vw * x - 3, vy, 6, vh); }
    e.fillStyle = 'rgba(0,0,0,.35)'; e.fillRect(vx + vw * 0.62, vy, vw * 0.16, vh);
    for (const [q, golge] of [[g, 0], [e, 16]]) { q.save(); q.fillStyle = yazi; q.font = '700 44px "Segoe UI", Arial, sans-serif'; q.textAlign = 'center'; q.textBaseline = 'middle'; q.shadowColor = yazi; q.shadowBlur = golge; q.fillText(ad, X + W * 0.45, Y + 41); q.restore(); }
    if (ad === 'ECZANE') { e.fillStyle = '#ff2b22'; e.font = '900 50px Arial'; e.textAlign = 'center'; e.textBaseline = 'middle'; e.shadowColor = '#ff2b22'; e.shadowBlur = 14; e.fillText('E', X + W * 0.88, Y + 41); e.shadowBlur = 0; }
  });
  return { renk: doku(c, { tekrar: false }), isik: doku(ec, { tekrar: false }) };
}

/** Uzaktaki yüksek binalar: küçük ışıklı pencereler */
export function uzakBina() {
  const r = tohumlu(91), [c, g] = tuval(256, 512);
  g.fillStyle = '#000'; g.fillRect(0, 0, 256, 512);
  for (let y = 6; y < 512; y += 12) for (let x = 6; x < 256; x += 14) if (r() < 0.3) { const t = ISIKLAR[(r() * 5) | 0], s = 0.3 + r() * 0.7; g.fillStyle = `rgb(${t.map((v) => (v * s) | 0)})`; g.fillRect(x, y, 8, 6); }
  return doku(c);
}

export function levha(w, h, ciz) { const [c, g] = tuval(w, h); ciz(g, w, h); return doku(c, { tekrar: false }); }
export function pano() { const [c, g] = tuval(640, 212); return { c, g, d: doku(c, { tekrar: false }) }; }
export function isikHalesi() {
  const [c, g] = tuval(128, 128), k = g.createRadialGradient(64, 64, 0, 64, 64, 64); k.addColorStop(0, 'rgba(255,255,255,1)'); k.addColorStop(0.2, 'rgba(255,255,255,.42)'); k.addColorStop(0.5, 'rgba(255,255,255,.12)'); k.addColorStop(1, 'rgba(255,255,255,0)');
  g.fillStyle = k; g.fillRect(0, 0, 128, 128); return doku(c, { tekrar: false });
}
/** Farların yola vuran ışığı: arabadan uzaklaştıkça açılıp söner */
export function farIzi() {
  const [c, g] = tuval(128, 256), im = g.createImageData(128, 256);
  for (let j = 0, k = 0; j < 256; j++) for (let i = 0; i < 128; i++, k += 4) {
    const v = 1 - j / 255, u = (i / 127 - 0.5) * 2, gen = 0.32 + 0.6 * v, a = Math.exp(-3.2 * ((Math.abs(u) - 0.18) / gen) ** 2) * Math.min(1, v * 7) * (1 - v) ** 1.4;
    im.data[k] = im.data[k + 1] = im.data[k + 2] = 255; im.data[k + 3] = 255 * kis(a, 0, 1);
  }
  g.putImageData(im, 0, 0); return doku(c, { tekrar: false });
}
