/*
 * Araç ve yaya modelleri. Gövde, köşeleri yuvarlatılmış bir kutunun yandan görünüş eğrisine göre
 * bükülmesiyle elde edilir; camlar, farlar ve tampon aynı yüzeyin parçalarıdır.
 * Yerel eksen: araç -z yönüne bakar, orta noktası (0, 0, 0), zemin y = 0.
 */
import * as T from './three-secki.min.js';

const kis = (v, a, b) => Math.max(a, Math.min(b, v));
const ara = (a, b, t) => a + (b - a) * t;
function egri(n, s) { for (let i = 1; i < n.length; i++) if (s <= n[i][0]) { let t = (s - n[i - 1][0]) / (n[i][0] - n[i - 1][0]); t = t * t * (3 - 2 * t); return ara(n[i - 1][1], n[i][1], t); } return n[n.length - 1][1]; }

/** us, vs, ss: ızgara düğümleri (u -1..1 genişlik, v 0..1 yükseklik, s 0..1 arkadan öne) */
function kabuk(us, vs, ss, konum, sinif) {
  const P = [], ad = new Map(), yuz = [];
  const nok = (i, j, k) => { const a = i * 10000 + j * 100 + k; let n = ad.get(a); if (n === undefined) { n = P.length / 3; ad.set(a, n); P.push(...konum(us[i], vs[j], ss[k])); } return n; };
  const I = us.length - 1, J = vs.length - 1, K = ss.length - 1, o = (d, i) => (d[i] + d[i + 1]) / 2;
  const dort = (a, b, c, d, ...m) => yuz.push([a, b, c, a, c, d, sinif(...m)]);
  for (let i = 0; i < I; i++) for (let j = 0; j < J; j++) {
    dort(nok(i, j, 0), nok(i + 1, j, 0), nok(i + 1, j + 1, 0), nok(i, j + 1, 0), 'arka', o(us, i), o(vs, j), 0);
    dort(nok(i + 1, j, K), nok(i, j, K), nok(i, j + 1, K), nok(i + 1, j + 1, K), 'on', o(us, i), o(vs, j), 1);
  }
  for (let k = 0; k < K; k++) for (let j = 0; j < J; j++) {
    dort(nok(I, j, k), nok(I, j, k + 1), nok(I, j + 1, k + 1), nok(I, j + 1, k), 'yan', 1, o(vs, j), o(ss, k));
    dort(nok(0, j, k + 1), nok(0, j, k), nok(0, j + 1, k), nok(0, j + 1, k + 1), 'yan', -1, o(vs, j), o(ss, k));
  }
  for (let k = 0; k < K; k++) for (let i = 0; i < I; i++) dort(nok(i, J, k), nok(i + 1, J, k), nok(i + 1, J, k + 1), nok(i, J, k + 1), 'ust', o(us, i), 1, o(ss, k));
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(new Float32Array(P), 3)); g.setIndex(yuz.flatMap((y) => y.slice(0, 6))); g.computeVertexNormals();
  const N = g.attributes.normal.array, cikti = {};
  for (const y of yuz) {
    const c = cikti[y[6]] ??= { p: [], n: [] };
    for (let q = 0; q < 6; q++) { const a = y[q] * 3; c.p.push(P[a], P[a + 1], P[a + 2]); c.n.push(N[a], N[a + 1], N[a + 2]); }
  }
  return cikti;
}
const BOYA = { boya: [1, 1, 1], cam: [0.014, 0.018, 0.022], far: [0.2, 0.21, 0.22], plastik: [0.02, 0.02, 0.022] };
function geometri(p, n, renk) {
  const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(new Float32Array(p), 3)); g.setAttribute('normal', new T.BufferAttribute(new Float32Array(n), 3));
  g.setAttribute('color', new T.BufferAttribute(new Float32Array(p.length).map((_, i) => renk[i % 3]), 3)); return g;
}
function yuvarla(u, v, s, W, H, L, r) {                 // kutu yüzeyindeki noktayı köşelerde yuvarlatır
  const p = [u * W / 2, (v - 0.5) * H, (s - 0.5) * L], y = [W / 2 - r, H / 2 - r, L / 2 - r], q = p.map((a, i) => kis(a, -y[i], y[i])), d = p.map((a, i) => a - q[i]), m = Math.hypot(...d);
  return m > 1e-6 ? q.map((a, i) => a + d[i] / m * r) : p;
}

const TIPLER = {
  sedan: { L: 4.55, W: 1.8, ust: [[0, 0.96], [0.05, 1.04], [0.2, 1.05], [0.62, 1.0], [0.76, 0.96], [0.93, 0.84], [1, 0.7]], kab: { r0: 0.13, r1: 0.31, f0: 0.7, f1: 0.52, y: 1.44 } },
  hatch: { L: 4.0, W: 1.74, ust: [[0, 1.02], [0.08, 1.06], [0.62, 1.02], [0.78, 0.97], [0.94, 0.86], [1, 0.72]], kab: { r0: 0.02, r1: 0.13, f0: 0.72, f1: 0.52, y: 1.5 } },
  suv: { L: 4.45, W: 1.86, ust: [[0, 1.14], [0.08, 1.18], [0.62, 1.16], [0.8, 1.1], [0.95, 1.0], [1, 0.84]], kab: { r0: 0.015, r1: 0.09, f0: 0.72, f1: 0.56, y: 1.7 } },
  panelvan: { L: 4.9, W: 1.9, ust: [[0, 1.16], [0.3, 1.18], [0.78, 1.14], [0.9, 1.02], [1, 0.82]], kab: { r0: 0.006, r1: 0.02, f0: 0.86, f1: 0.7, y: 1.98 } },
};
function silindir(r, w, x, y, z, renk, n = 22) { const g = new T.CylinderGeometry(r, r, w, n).toNonIndexed(); g.rotateZ(Math.PI / 2); g.translate(x, y, z); g.deleteAttribute('uv'); g.setAttribute('color', new T.BufferAttribute(new Float32Array(g.attributes.position.count * 3).map((_, i) => renk[i % 3]), 3)); return g; }
function kutu(w, h, l, x, y, z, renk) { const g = new T.BoxGeometry(w, h, l).toNonIndexed(); g.translate(x, y, z); g.deleteAttribute('uv'); g.setAttribute('color', new T.BufferAttribute(new Float32Array(g.attributes.position.count * 3).map((_, i) => renk[i % 3]), 3)); return g; }

function model({ L, W, ust, kab }) {
  const ALT = 0.2, H = 0.86, X = (z) => 1 - 0.09 * Math.abs(2 * z - 1) ** 5;
  const us = [-1, -0.985, -0.95, -0.9, -0.8, -0.58, -0.32, 0, 0.32, 0.58, 0.8, 0.9, 0.95, 0.985, 1], vs = [0, 0.03, 0.1, 0.18, 0.3, 0.44, 0.56, 0.68, 0.8, 0.88, 0.94, 0.98, 1];
  const ss = [0, 0.006, 0.018, 0.035, 0.06, 0.1, 0.16, 0.23, 0.31, 0.383, 0.387, 0.5, 0.598, 0.602, 0.68, 0.75, 0.82, 0.88, 0.93, 0.965, 0.985, 1];
  const govde = kabuk(us, vs, ss, (u, v, s) => {
    let [x, y, z] = yuvarla(u, v, s, W, H, L, 0.13); const t = z / L + 0.5, q = y / H + 0.5;
    y = ALT + q * (egri(ust, t) - ALT); x *= X(t) * (1 - 0.1 * Math.max(0, q - 0.62) ** 1.3 - 0.05 * Math.max(0, 0.3 - q));
    z += (t > 0.8 ? -0.16 * Math.max(0, q - 0.4) * (t - 0.8) * 5 : 0) + (t < 0.15 ? 0.09 * Math.max(0, q - 0.5) * (0.15 - t) / 0.15 : 0) - 0.12 * (x / W * 2) ** 2 * (t - 0.5) * Math.abs(2 * t - 1) ** 3;
    return [x, y, -z];
  }, (f, u, v, s) => {
    const a = Math.abs(u);
    if (v < 0.17 || (f === 'yan' && v < 0.1)) return 'plastik';
    if (f === 'arka') return a > 0.56 && v > 0.56 && v < 0.81 ? 'stop' : a < 0.33 && v > 0.29 && v < 0.45 ? 'plastik' : 'boya';
    if (f === 'yan' && s < 0.035 && v > 0.56 && v < 0.81) return 'stop';
    if (f === 'yan' && v > 0.17 && ((s > 0.383 && s < 0.387) || (s > 0.598 && s < 0.602))) return 'plastik';   // kapı aralıkları
    if (f === 'on') return a > 0.56 && v > 0.55 && v < 0.81 ? 'far' : a < 0.58 && v > 0.17 && v < 0.45 ? 'plastik' : 'boya';
    if (f === 'yan' && s > 0.965 && v > 0.55 && v < 0.81) return 'far';
    return 'boya';
  });
  const { r0, r1, f0, f1, y: YU } = kab, KH = YU - egri(ust, 0.4) + 0.05;
  const kus = [-1, -0.97, -0.91, -0.84, -0.5, 0, 0.5, 0.84, 0.91, 0.97, 1], kvs = [0, 0.14, 0.4, 0.66, 0.82, 0.92, 0.975, 1], kss = [0, 0.012, 0.035, 0.07, 0.22, 0.4, 0.485, 0.525, 0.7, 0.85, 0.93, 0.965, 0.988, 1];
  const kabin = kabuk(kus, kvs, kss, (u, v, s) => {
    const [x, y, z] = yuvarla(u, v, s, 1, 1, 1, 0.07), q = y + 0.5, t = z + 0.5, a = ara(r0, r1, q), b = ara(f0, f1, q);
    return [x * W * 0.9 * (1 - 0.23 * q) * (1 - 0.05 * Math.abs(2 * t - 1) ** 3), egri(ust, 0.4) - 0.05 + q * KH - 0.05 * (2 * t - 1) ** 2 * q - 0.03 * (2 * x) ** 2 * q, -((ara(a, b, t) - 0.5) * L)];
  }, (f, u, v, s) => {
    const c = v > 0.14 && v < 0.82;
    if (f === 'arka' || f === 'on') return c && Math.abs(u) < 0.84 ? 'cam' : 'boya';
    if (f === 'yan') return c && s > 0.07 && s < 0.93 && !(s > 0.485 && s < 0.525) ? 'cam' : 'boya';
    return 'boya';
  });
  const p = [], c = [], ekle = (k) => { for (const ad of ['boya', 'cam', 'plastik', 'far']) if (k[ad]) (ad === 'cam' || ad === 'far' ? c : p).push(geometri(k[ad].p, k[ad].n, BOYA[ad])); }; ekle(govde); ekle(kabin);
  const zt = [-L * 0.5 + 0.82, L * 0.5 - 0.8], kara = [0.012, 0.012, 0.013], jant = [0.42, 0.43, 0.45];
  for (const z of zt) for (const s of [-1, 1]) {
    p.push(silindir(0.37, 0.04, s * (W / 2 - 0.018), 0.35, z, kara), silindir(0.32, 0.21, s * (W / 2 - 0.09), 0.32, z, [0.02, 0.02, 0.021]), silindir(0.2, 0.215, s * (W / 2 - 0.09), 0.32, z, jant, 14), silindir(0.07, 0.225, s * (W / 2 - 0.09), 0.32, z, kara, 10));
  }
  p.push(kutu(W * 0.86, 0.16, L * 0.86, 0, 0.2, 0, kara), kutu(0.5, 0.11, 0.02, 0, 0.5 + (YU > 1.6 ? 0.08 : 0), L / 2 + 0.012, [0.62, 0.62, 0.6]), kutu(0.035, 0.11, 0.022, -0.235, 0.5 + (YU > 1.6 ? 0.08 : 0), L / 2 + 0.013, [0.02, 0.06, 0.4]));
  for (const s of [-1, 1]) p.push(kutu(0.26, 0.13, 0.09, s * (W / 2 - 0.05), egri(ust, 0.6) + 0.03, -L * (f0 - 0.56), [0.8, 0.8, 0.8]));
  p.push(kutu(W * 0.72, 0.006, 0.008, 0, egri(ust, 0.03) - 0.02, L / 2 - 0.02, kara));
  const stop = [], far = [];
  if (govde.stop) stop.push(geometri(govde.stop.p, govde.stop.n, [1, 1, 1]));
  for (const s of [-1, 1]) for (const [x, r] of [[0.79, 0.075], [0.63, 0.06]]) { const g = new T.CircleGeometry(r, 16).toNonIndexed(); g.rotateY(Math.PI); g.translate(s * x * W / 2, ALT + 0.68 * (egri(ust, 1) - ALT) + 0.02, -L / 2 + 0.045 + 0.05 * x * x); g.deleteAttribute('uv'); g.setAttribute('color', new T.BufferAttribute(new Float32Array(g.attributes.position.count * 3).fill(1), 3)); far.push(g); }
  stop.push(kutu(0.5, 0.03, 0.02, 0, YU - 0.1, L * (0.5 - (r1 + (r0 - r1) * 0.16)) + 0.02, [1, 1, 1]));
  return { L, W, YU, govde: T.mergeGeometries(p), cam: T.mergeGeometries(c), stop: T.mergeGeometries(stop), far: T.mergeGeometries(far) };
}

const modeller = {}, boyalar = {};
export const boyaM = (renk) => new T.MeshStandardMaterial({ color: renk, vertexColors: true, roughness: 0.26, metalness: 0.3, envMapIntensity: 1.7 });
export const camM = new T.MeshStandardMaterial({ vertexColors: true, roughness: 0.06, metalness: 0, envMapIntensity: 3.2 });
/** Duran araç: sahnenin sabit geometrisine katılacak parçalar */
export function duranArac(tip, renk, yer) {
  const m = modeller[tip] ??= model(TIPLER[tip]), c = new T.Color(renk), b = T.mergeGeometries([m.govde, m.stop.clone()]).applyMatrix4(yer), a = b.attributes.color, n0 = m.govde.attributes.position.count;
  for (let i = 0; i < a.count; i++) { if (i >= n0) a.setXYZ(i, 0.12, 0.004, 0.004); else if (a.getX(i) > 0.7) a.setXYZ(i, c.r, c.g, c.b); }
  return { govde: b, cam: m.cam.clone().applyMatrix4(yer), L: m.L, W: m.W };
}
export const RENKLER = [0x7d8287, 0x0c0d0f, 0x4a0a0d, 0xa9acad, 0x10203c, 0x33373b, 0x1a2622, 0x5d6266];
export function arac(tip, renk, { taksi = false } = {}) {
  const m = modeller[tip] ??= model(TIPLER[tip]), g = new T.Group();
  const boya = boyalar[renk] ??= boyaM(renk);
  const stop = new T.MeshStandardMaterial({ color: 0x3a0505, vertexColors: true, roughness: 0.2, emissive: 0xff1408, emissiveIntensity: 0 }), far = new T.MeshStandardMaterial({ color: 0x9aa0a6, vertexColors: true, roughness: 0.12, emissive: 0xfff0dc, emissiveIntensity: 0 });
  g.add(new T.Mesh(m.govde, boya), new T.Mesh(m.cam, camM), new T.Mesh(m.stop, stop), new T.Mesh(m.far, far));
  if (taksi) { const k = new T.Mesh(kutu(0.5, 0.15, 0.18, 0, 0, 0, [1, 1, 1]), new T.MeshStandardMaterial({ color: 0xffb000, vertexColors: true, emissive: 0xff9a14, emissiveIntensity: 1.6 })); k.position.set(0, m.YU + 0.07, 0); g.add(k); }
  g.userData = { L: m.L, W: m.W, stop, far, fren(f) { stop.emissiveIntensity = 1.3 + 8 * f; } };
  far.emissiveIntensity = 46; g.userData.fren(0);
  return g;
}

/** Şemsiyeli yaya: uzaktan görünen sade siluet */
const yayaM = new T.MeshLambertMaterial({ vertexColors: true });
export function yaya(renk, semsiyeRenk) {
  const g = new T.Group(), c = new T.Color(renk), s = new T.Color(semsiyeRenk), kumas = [c.r, c.g, c.b], koyu = [0.008, 0.008, 0.01];
  const boya = (geo, r) => { const a = geo.index ? geo.toNonIndexed() : geo; a.deleteAttribute('uv'); a.setAttribute('color', new T.BufferAttribute(new Float32Array(a.attributes.position.count * 3).map((_, i) => r[i % 3]), 3)); return a; };
  const mesh = (...p) => new T.Mesh(T.mergeGeometries(p), yayaM);
  g.add(mesh(boya(new T.CylinderGeometry(0.17, 0.26, 0.86, 12).scale(1, 1, 0.68).translate(0, 1.06, 0), kumas), boya(new T.SphereGeometry(0.19, 12, 8).scale(1.12, 0.5, 0.72).translate(0, 1.46, 0), kumas), boya(new T.SphereGeometry(0.11, 12, 10).translate(0, 1.66, 0), [0.03, 0.02, 0.016]), boya(new T.CylinderGeometry(0.05, 0.045, 0.5, 8).rotateX(1).translate(0.2, 1.3, -0.12), kumas)));
  const bacak = [-1, 1].map((y) => { const b = mesh(boya(new T.CylinderGeometry(0.075, 0.055, 0.78, 8).translate(0, -0.39, 0), koyu)); b.position.set(y * 0.09, 0.78, 0); g.add(b); return b; });
  const sem = mesh(boya(new T.SphereGeometry(0.66, 18, 6, 0, Math.PI * 2, 0, 0.86).scale(1, 0.82, 1).translate(0.12, 1.5, 0), [s.r, s.g, s.b]), boya(new T.CylinderGeometry(0.012, 0.012, 0.95, 6).translate(0.12, 1.62, 0), koyu)); g.add(sem);
  g.userData = { yuru(f) { bacak[0].rotation.x = Math.sin(f) * 0.5; bacak[1].rotation.x = -Math.sin(f) * 0.5; g.position.y = 0.16 + Math.abs(Math.cos(f)) * 0.025; }, semsiye(a) { sem.visible = a; } };
  return g;
}
