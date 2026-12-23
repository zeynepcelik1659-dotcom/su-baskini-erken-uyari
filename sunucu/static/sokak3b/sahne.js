/*
 * Yağmurlu sokak görünümü (3B, WebGL).
 *
 * Alt geçide bakan bir yol kamerasının göreceği sahne. Yağmurun şiddeti, su seviyesi, bariyerler, trafik ışığı,
 * siren lambası ve mesaj panosu canlı telemetriden gelir; bina, araç ve yayalar canlandırmadır.
 *
 *   import { kur } from './sokak3b/sahne.js';
 *   const s = kur(canvas, { bozulunca });   // WebGL2 yoksa hata fırlatır; panel o zaman sokak.js'e döner
 *   s.guncelle(hedef);                      // hedef: Sokak.oku(telemetri)
 *
 * Ölçüler metredir. Kamera -z yönüne bakar; "d" kameradan ileri uzaklıktır (z = -d).
 */
import * as T from './three-secki.min.js';
import * as D from './dokular.js';
import { arac, duranArac, yaya, boyaM, camM, RENKLER } from './araclar.js';
import * as G from './golgelendirici.js';

const KAM_Y = 6.6, TEPE = 19, DIP = 37, DIP2 = 53, TEPE2 = 71, DERIN = 4.8, YOL = 6, KOP1 = 40, KOP2 = 50, DUR = 17, DUR2 = 74, OLCEK = 0.087, UZAK = 200;
const kis = (v, a, b) => Math.max(a, Math.min(b, v)), ara = (a, b, t) => a + (b - a) * t;
const yolY = (d) => (d <= TEPE || d >= TEPE2 ? 0 : d < DIP ? -DERIN * (d - TEPE) / (DIP - TEPE) : d <= DIP2 ? -DERIN : -DERIN * (TEPE2 - d) / (TEPE2 - DIP2));
const LAMBALAR = [14, 33, 57, 78, 100, 124, 150, 178];

export function kur(cv, { bozulunca = () => {} } = {}) {
  const gl = cv.getContext('webgl2', { antialias: false, alpha: false, depth: false, stencil: false, powerPreference: 'high-performance' });
  if (!gl) throw new Error('WebGL2 yok');
  const bilgi = gl.getExtension('WEBGL_debug_renderer_info'), kart = bilgi ? String(gl.getParameter(bilgi.UNMASKED_RENDERER_WEBGL)) : '';
  if (/swiftshader|basic render|llvmpipe/i.test(kart)) throw new Error('Ekran kartı hızlandırması yok');
  if (!gl.getExtension('EXT_color_buffer_float') && !gl.getExtension('EXT_color_buffer_half_float')) throw new Error('HDR doku desteği yok');
  const cizer = new T.WebGLRenderer({ canvas: cv, context: gl });
  cizer.debug.checkShaderErrors = false; cizer.toneMapping = T.NoToneMapping; cizer.autoClear = true; cizer.setPixelRatio(1); cizer.info.autoReset = false;
  const azHareket = matchMedia('(prefers-reduced-motion: reduce)').matches;

  const hedef = { yagis: 0, su: 0, kapali: false, durum: 'NORMAL' }, an = { yagis: 0, su: 0, kol: 0, islak: 0.55, t: 0 };
  const sahne = new T.Scene(), kam = new T.PerspectiveCamera(40, 1, 0.5, 420); kam.layers.enable(1);
  sahne.fog = new T.FogExp2(0x000000, 0.007); sahne.fog.color.setRGB(0.050, 0.060, 0.076);
  const rast = D.tohumlu(4242), hale = D.isikHalesi();
  const V = (x, y, d) => new T.Vector3(x, y, -d);

  // ---------------------------------------------------------------- ortam yansıması (araç boyası ve camlar için)
  {
    const o = new T.Scene(), kure = new T.Mesh(new T.SphereGeometry(50, 32, 16), new T.ShaderMaterial({ side: T.BackSide, vertexShader: 'varying vec3 v; void main(){ v=normalize(position); gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.); }', fragmentShader: 'varying vec3 v; void main(){ float h=normalize(v).y; vec3 c=h>0.?mix(vec3(.11,.12,.15),vec3(.03,.042,.07),smoothstep(0.,.5,h)):vec3(.02,.021,.024); gl_FragColor=vec4(c,1.); }' }));
    o.add(kure);
    for (let i = -4; i <= 4; i++) for (const s of [-1, 1]) { const m = new T.Mesh(new T.BoxGeometry(1.4, 0.4, 2.4), new T.MeshBasicMaterial({ color: new T.Color(9, 6.6, 4.2) })); m.position.set(s * 11, 11, i * 11); o.add(m); const v = new T.Mesh(new T.BoxGeometry(0.5, 3, 5), new T.MeshBasicMaterial({ color: new T.Color(0.9, 0.7, 0.45) })); v.position.set(s * 17, 1.6, i * 10 + 3); o.add(v); }
    const p = new T.PMREMGenerator(cizer); sahne.environment = p.fromScene(o, 0.03).texture; sahne.environmentIntensity = 0.55; p.dispose();
  }

  // ---------------------------------------------------------------- malzemeler ve birleştirilen geometri
  const betonD = D.beton(), beyaz = D.levha(4, 4, (g) => { g.fillStyle = '#fff'; g.fillRect(0, 0, 4, 4); }), kova = {};
  const std = (o) => new T.MeshLambertMaterial({ vertexColors: true, map: beyaz, ...o });   // aynı özellikler = tek gölgelendirici, hızlı açılış
  const M = {
    beton: std({ map: betonD }), metal: std({}), boyali: std({}), govde: std({}),
    yan: std({ map: D.yanDuvar() }), isikli: new T.MeshBasicMaterial({ vertexColors: true, fog: true }), arac: boyaM(0xffffff), aracCam: camM,
  };
  function renkle(g, r) { const c = new T.Color(...(Array.isArray(r) ? r : [r])), n = g.attributes.position.count, a = new Float32Array(n * 3); for (let i = 0; i < n; i++) a.set([c.r, c.g, c.b], i * 3); g.setAttribute('color', new T.BufferAttribute(a, 3)); return g; }
  function dunyaUv(g, o) { const p = g.attributes.position, n = g.attributes.normal, u = g.attributes.uv; for (let i = 0; i < p.count; i++) { const X = Math.abs(n.getX(i)), Y = Math.abs(n.getY(i)); if (Y > 0.6) u.setXY(i, p.getX(i) * o, p.getZ(i) * o); else if (X > 0.6) u.setXY(i, p.getZ(i) * o, p.getY(i) * o); else u.setXY(i, p.getX(i) * o, p.getY(i) * o); } return g; }
  function koy(ad, g, r = 0xffffff, uv = 0.25) { if (uv) dunyaUv(g, uv); (kova[ad] ??= []).push(renkle(g.index ? g.toNonIndexed() : g, r)); return g; }
  const kutu = (ad, w, h, l, x, y, d, r, uv) => koy(ad, new T.BoxGeometry(w, h, l).translate(x, y, -d), r, uv);
  function boru(ad, r0, r1, a, b, r, n = 8) { const yon = b.clone().sub(a), g = new T.CylinderGeometry(r1, r0, yon.length(), n, 1); g.applyMatrix4(new T.Matrix4().makeRotationFromQuaternion(new T.Quaternion().setFromUnitVectors(new T.Vector3(0, 1, 0), yon.normalize()))); const o = a.clone().add(b).multiplyScalar(0.5); g.translate(o.x, o.y, o.z); return koy(ad, g, r, 0); }

  // ---------------------------------------------------------------- zemin
  const aynaDoku = (w, h) => new T.WebGLRenderTarget(w, h, { type: T.HalfFloatType, generateMipmaps: true, minFilter: T.LinearMipmapLinearFilter, magFilter: T.LinearFilter });
  const yanRT = aynaDoku(512, 384), suRT = aynaDoku(384, 288), yanYM = new T.Matrix4(), suYM = new T.Matrix4();
  const ortak = { uT: { value: 0 }, uYagis: { value: 0 }, uIslak: { value: 0.5 } };
  const ZU = { uAsf: { value: D.asfalt() }, uYan: { value: yanRT.texture }, uYM: { value: yanYM }, ...ortak, uArac: { value: Array.from({ length: 14 }, () => new T.Vector4(0, 500, 1, 1)) }, uDuk: { value: Array.from({ length: 24 }, () => new T.Vector3()) }, uLamba: { value: Array.from({ length: 10 }, () => new T.Vector4()) } };
  const zemM = [0, 1, 2].map((t) => G.zeminYap(new T.MeshLambertMaterial(), ZU, t));
  function yatay(x0, x1, d0, d1, y = 0) { const g = new T.PlaneGeometry(x1 - x0, d1 - d0); g.rotateX(-Math.PI / 2); g.translate((x0 + x1) / 2, y, -(d0 + d1) / 2); return g; }
  const zeminEkle = (g, tip) => { const m = new T.Mesh(g, zemM[tip]); m.layers.set(1); sahne.add(m); };
  zeminEkle(T.mergeGeometries([yatay(-6.6, 6.6, -8, TEPE), yatay(-6.6, 6.6, TEPE2, 300), yatay(-90, -6.6, -8, 300), yatay(6.6, 90, -8, 300), yatay(-6.6, 6.6, KOP1, KOP2)]), 0);
  {
    const g = new T.PlaneGeometry(2 * YOL, TEPE2 - TEPE, 4, 104); g.rotateX(-Math.PI / 2); g.translate(0, 0, -(TEPE + TEPE2) / 2);
    const p = g.attributes.position; for (let i = 0; i < p.count; i++) p.setY(i, yolY(-p.getZ(i))); g.computeVertexNormals(); zeminEkle(g, 2);
    const kal = []; for (const s of [-1, 1]) for (const [a, b] of [[-6, 38.4], [51.6, 220]]) { const k = new T.BoxGeometry(4.2, 0.16, b - a); k.translate(s * 14.3, 0.08, -(a + b) / 2); kal.push(k); } zeminEkle(T.mergeGeometries(kal), 1);
  }
  // ---------------------------------------------------------------- alt geçit
  for (const s of [-1, 1]) {
    const p = [], u = [], n = []; const adim = 2;
    for (let d = TEPE; d < TEPE2; d += adim) { const a = [d, yolY(d) - 0.3], b = [d + adim, yolY(d + adim) - 0.3], k = [[a[0], a[1]], [b[0], b[1]], [b[0], 0], [a[0], a[1]], [b[0], 0], [a[0], 0]]; if (s > 0) k.reverse(); for (const [dd, y] of k) { p.push(s * YOL, y, -dd); u.push(dd * 0.25, y * 0.25); n.push(-s, 0, 0); } }
    const g = new T.BufferGeometry(); g.setAttribute('position', new T.BufferAttribute(new Float32Array(p), 3)); g.setAttribute('normal', new T.BufferAttribute(new Float32Array(n), 3)); g.setAttribute('uv', new T.BufferAttribute(new Float32Array(u), 2)); koy('beton', g, 0xb9b6ae, 0);
    for (const [a, b] of [[TEPE, KOP1], [KOP2, TEPE2]]) {
      kutu('beton', 0.36, 0.82, b - a, s * 6.18, 0.41, (a + b) / 2, 0xc9c6be); kutu('beton', 0.44, 0.08, b - a, s * 6.18, 0.86, (a + b) / 2, 0xdedbd2);
      for (let d = a + 0.8; d < b; d += 2.4) boru('metal', 0.032, 0.032, V(s * 6.18, 0.9, d), V(s * 6.18, 1.42, d), 0x8f959a, 6); boru('metal', 0.04, 0.04, V(s * 6.18, 1.42, a), V(s * 6.18, 1.42, b), 0xa3a9ae); boru('metal', 0.028, 0.028, V(s * 6.18, 1.16, a), V(s * 6.18, 1.16, b), 0xa3a9ae, 6);
      kutu('beton', 0.86, 0.18, b - a + 10, s * 6.78, 0.09, (a + b) / 2 + (a === TEPE ? -5 : 5), 0xa9a69f);
    }
    kutu('metal', 0.09, 0.09, KOP2 - KOP1, s * 5.86, -2.6, 45, 0x5a5f63);
    for (let d = 41.2; d < 49.6; d += 2) { kutu('metal', 0.34, 0.1, 1.5, s * 4.4, -0.7, d, 0x777777); koy('isikli', new T.BoxGeometry(0.24, 0.04, 1.4).translate(s * 4.4, -0.77, -d), [9, 8.2, 6.6], 0); }
  }
  kutu('beton', 13.2, 0.62, KOP2 - KOP1, 0, -0.34, 45, 0x9d9a93);
  for (const d of [KOP1 - 0.12, KOP2 + 0.12]) { kutu('beton', 13.2, 1.15, 0.3, 0, -0.08, d, 0xc4c1b8); for (let x = -6.4; x <= 6.5; x += 1.6) boru('metal', 0.03, 0.03, V(x, 0.5, d), V(x, 1.35, d), 0x8f959a, 6); for (const y of [0.78, 1.06, 1.35]) boru('metal', 0.032, 0.032, V(-6.5, y, d), V(6.5, y, d), 0xa3a9ae, 6); }
  const duzlem = (w, h, x, y, d, mat, kat = 0) => { const m = new T.Mesh(new T.PlaneGeometry(w, h), mat); m.position.copy(V(x, y, d)); m.layers.set(kat); sahne.add(m); return m; };
  const serit = D.levha(512, 32, (g, w, h) => { g.fillStyle = '#d8a51c'; g.fillRect(0, 0, w, h); g.fillStyle = '#15161a'; for (let x = -32; x < w; x += 40) { g.beginPath(); g.moveTo(x, h); g.lineTo(x + 20, h); g.lineTo(x + 52, 0); g.lineTo(x + 32, 0); g.fill(); } g.fillStyle = 'rgba(40,34,26,.25)'; for (let i = 0; i < 40; i++) g.fillRect(rast() * w, 0, 2 + rast() * 14, h); }); serit.wrapS = T.RepeatWrapping; serit.repeat.x = 2;
  duzlem(12.4, 0.26, 0, -0.5, KOP1 - 0.28, new T.MeshLambertMaterial({ map: serit, emissive: 0xffffff, emissiveMap: serit, emissiveIntensity: 0.02 }));
  const ad = D.levha(1024, 160, (g, w, h) => { g.fillStyle = '#e9edf0'; g.fillRect(0, 0, w, h); g.fillStyle = '#0b4a86'; g.fillRect(8, 8, w - 16, h - 16); g.fillStyle = '#f3f6f8'; g.font = '700 88px "Segoe UI", Arial, sans-serif'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText('ALT GEÇİT 1', w * 0.5, h * 0.53); });
  duzlem(3.9, 0.61, 0, 0.86, KOP1 - 0.34, new T.MeshLambertMaterial({ map: ad, emissive: 0xffffff, emissiveMap: ad, emissiveIntensity: 0.16 }));
  const yuk = D.levha(256, 256, (g) => { g.beginPath(); g.arc(128, 128, 126, 0, 7); g.fillStyle = '#c4161c'; g.fill(); g.beginPath(); g.arc(128, 128, 98, 0, 7); g.fillStyle = '#f2f2ee'; g.fill(); g.fillStyle = '#111'; g.font = '700 78px Arial'; g.textAlign = 'center'; g.textBaseline = 'middle'; g.fillText('4,2m', 128, 134); });
  for (const x of [-3.7, 3.7]) { const m = new T.Mesh(new T.CircleGeometry(0.46, 28), new T.MeshLambertMaterial({ map: yuk, emissive: 0xffffff, emissiveMap: yuk, emissiveIntensity: 0.16 })); m.position.copy(V(x, 0.84, KOP1 - 0.35)); sahne.add(m); }
  const cet = D.levha(96, 1024, (g, w, h) => { g.fillStyle = '#eeeee8'; g.fillRect(0, 0, w, h); const m = h / 4.2; for (let i = 0; i < 42; i++) { const y = h - (i + 1) * m / 10; g.fillStyle = i >= 26 ? '#c9211b' : i >= 13 ? '#d88a0c' : '#17202b'; if (i % 2 === 0) g.fillRect(0, y, i % 10 === 0 ? w * 0.62 : w * 0.36, m / 10); } g.fillStyle = '#111'; g.font = '700 46px Arial'; for (let i = 1; i <= 4; i++) g.fillText(i, w * 0.66, h - i * m + 18); });
  duzlem(0.42, 4.2, 5.74, -DERIN + 2.1, 36.6, new T.MeshLambertMaterial({ map: cet, emissive: 0xffffff, emissiveMap: cet, emissiveIntensity: 0.1 })); kutu('metal', 0.46, 4.3, 0.05, 5.74, -DERIN + 2.12, 36.66, 0x777b7f);
  for (const s of [-1, 1]) { const m = duzlem(0.42, 0.82, s * 6.18, 0.41, TEPE - 0.02, new T.MeshLambertMaterial({ map: serit, emissive: 0xffffff, emissiveMap: serit, emissiveIntensity: 0.02 })); m.geometry.attributes.uv.array.forEach((_, i, a) => { if (i % 2 === 0) a[i] *= 0.08; }); }

  // ---------------------------------------------------------------- binalar
  const cepheD = D.CEPHELER.map((c, i) => D.cephe(c, 131 + i * 17)), cepheG = D.CEPHELER.map(() => []), duk = D.dukkanlar(), dukG = [];
  const A = D.ACIKLIK; let dk = 0;
  function bina(s, d0, ac, kat, tip, x0 = 16.2) {
    const w = ac * A, h = kat * A, dm = d0 + w / 2, b0 = (rast() * 5) | 0, k0 = (rast() * 5) | 0, c = D.CEPHELER[tip], tint = 0.86 + rast() * 0.28;
    const g = new T.PlaneGeometry(w, h); for (let i = 0; i < 4; i++) g.attributes.uv.setXY(i, (b0 + g.attributes.uv.getX(i) * ac) / 5, (k0 + g.attributes.uv.getY(i) * kat) / 5); g.rotateY(-s * Math.PI / 2); g.translate(s * x0, 4 + h / 2, -dm); cepheG[tip].push(renkle(g, [tint, tint, tint]));
    const kr = new T.Color(...c.renk.map((v) => (v / 255) ** 2.2 * tint));
    const on = new T.PlaneGeometry(16, h + 4); on.translate(s * (x0 + 8), (h + 4) / 2, -d0); if (d0 === 52.4) { for (let i = 0; i < 4; i++) on.attributes.uv.setXY(i, on.attributes.uv.getX(i), (k0 + (on.attributes.uv.getY(i) * (h + 4) - 4) / A) / 5); cepheG[tip].push(renkle(on, [tint, tint, tint])); } else koy('yan', on, [tint, tint, tint], 0.09);
    kutu('govde', 0.5, 0.45, w + 0.3, s * (x0 + 0.08), 4 + h + 0.2, dm, [kr.r * 0.8, kr.g * 0.8, kr.b * 0.8], 0); kutu('govde', 0.7, 0.3, w, s * (x0 - 0.1), 4.0, dm, [kr.r * 0.65, kr.g * 0.65, kr.b * 0.65], 0);
    // yüzün yerel x ekseni sağda kameraya, solda ileriye bakar
    const acD = (i) => (s > 0 ? d0 + w - (i + 0.5) * A : d0 + (i + 0.5) * A);
    for (let i = 0; i < ac; i++) for (let k = 0; k < kat; k++) {
      const y = 4 + k * A, balkon = c.balkon.includes((b0 + i) % 5), dd = acD(i);
      if (balkon && dm < 130) {
        kutu('govde', 1.15, 0.14, 2.85, s * (x0 - 0.57), y + 0.16, dd, [kr.r * 0.75, kr.g * 0.75, kr.b * 0.75], 0);
        if ((tip + k) % 3 === 0 && dm < 60) { boru('metal', 0.025, 0.025, V(s * (x0 - 1.12), y + 1.12, dd - 1.4), V(s * (x0 - 1.12), y + 1.12, dd + 1.4), 0x24282c, 5); for (let q = -1.4; q <= 1.41; q += 0.2) boru('metal', 0.011, 0.011, V(s * (x0 - 1.12), y + 0.2, dd + q), V(s * (x0 - 1.12), y + 1.12, dd + q), 0x24282c, 4); }
        else { kutu('govde', 0.09, 0.86, 2.85, s * (x0 - 1.1), y + 0.62, dd, [kr.r * 0.95, kr.g * 0.95, kr.b * 0.95], 0); boru('metal', 0.022, 0.022, V(s * (x0 - 1.1), y + 1.15, dd - 1.4), V(s * (x0 - 1.1), y + 1.15, dd + 1.4), 0x50565b, 5); }
        for (const q of [-1.4, 1.4]) kutu('govde', 1.1, 0.8, 0.07, s * (x0 - 0.55), y + 0.6, dd + q, [kr.r * 0.85, kr.g * 0.85, kr.b * 0.85], 0);
      } else if (!balkon && dm < 90) kutu('govde', 0.2, 0.08, 2.1, s * (x0 - 0.1), y + 1.1, dd, 0x8a867d, 0);
    }
    for (let i = 0; i < ac / 2; i++) {                 // zemin kat dükkânları
      const no = (dk++ * 5 + (s > 0 ? 2 : 0)) % 8, dd = d0 + (i * 2 + 1) * A, gg = new T.PlaneGeometry(2 * A, 4); const u = gg.attributes.uv;
      for (let q = 0; q < 4; q++) u.setXY(q, (no % 4 + u.getX(q)) / 4, (no < 4 ? 0.5 : 0) + u.getY(q) / 2); gg.rotateY(-s * Math.PI / 2); gg.translate(s * (x0 - 0.02), 2, -dd); dukG.push(renkle(gg, 0xffffff));
      const di = Math.floor(dd / 8); if (di >= 0 && di < 12) { const v = ZU.uDuk.value[(s > 0 ? 12 : 0) + di]; v.fromArray(D.DUKKAN_ISIK[no]).multiplyScalar(0.55); }
      if (no % 3 !== 0 && dm < 110) { const t = new T.BoxGeometry(1.5, 0.05, 2 * A - 0.5); t.rotateZ(s * 0.3); t.translate(s * (x0 - 0.75), 3.02, -dd); koy('boyali', t, [0x5b1f1e, 0x27433a, 0x6b5a3a, 0x2b3550][no % 4], 0); kutu('boyali', 0.03, 0.24, 2 * A - 0.5, s * (x0 - 1.46), 2.72, dd, [0x5b1f1e, 0x27433a, 0x6b5a3a, 0x2b3550][no % 4], 0); }
    }
    if (dm > 50) { kutu('govde', 0.9, 1.5, 0.9, s * (x0 + 3), 4 + h + 1, dm + 2, 0x55504a, 0); boru('metal', 0.03, 0.02, V(s * (x0 + 2), 4 + h, dm - 3), V(s * (x0 + 2), 4 + h + 3.4, dm - 3), 0x3a3d40, 5); kutu('metal', 1.3, 0.04, 0.04, s * (x0 + 2), 4 + h + 3.1, dm - 3, 0x3a3d40, 0); }
  }
  for (const s of [-1, 1]) {
    let d = s > 0 ? 37.6 : 37.6, t = s > 0 ? 0 : 2; while (d > -4) { const ac = 4 + 2 * ((rast() * 2) | 0); d -= ac * A; bina(s, d, ac, 5 + ((rast() * 3) | 0), t++ % 5); }
    d = 52.4; while (d < UZAK) { const ac = 4 + 2 * ((rast() * 2) | 0); bina(s, d, ac, 4 + ((rast() * 4) | 0), t++ % 5, 16.2 + (rast() < 0.3 ? 0.5 : 0)); d += ac * A + (rast() < 0.2 ? 5 : 0.02); }
  }
  cepheG.forEach((g, i) => { if (g.length) sahne.add(new T.Mesh(T.mergeGeometries(g), new T.MeshLambertMaterial({ map: cepheD[i].renk, emissiveMap: cepheD[i].isik, emissive: 0xffffff, emissiveIntensity: 0.85, vertexColors: true }))); });
  sahne.add(new T.Mesh(T.mergeGeometries(dukG), new T.MeshLambertMaterial({ map: duk.renk, emissiveMap: duk.isik, emissive: 0xffffff, emissiveIntensity: 1.05, vertexColors: true })));
  { // ufuktaki yüksek binalar
    const m = new T.MeshLambertMaterial({ color: 0x23262b, map: beyaz, emissive: 0xffffff, emissiveMap: D.uzakBina(), emissiveIntensity: 0.9 });
    for (const [x, w, h, d] of [[-34, 22, 46, 236], [-10, 15, 34, 262], [9, 13, 52, 280], [27, 20, 38, 242], [-58, 26, 30, 230], [54, 24, 44, 246], [2, 60, 13, 226]]) { const b = new T.Mesh(new T.BoxGeometry(w, h, 12), m); b.position.copy(V(x, h / 2, d)); sahne.add(b); }
  }

  // ---------------------------------------------------------------- sokak lambaları
  const lambaKonum = [], haleler = [];
  for (const d of LAMBALAR) for (const s of [-1, 1]) {
    const bas = V(s * 10.3, 8.55, d);
    boru('metal', 0.11, 0.065, V(s * 12.75, 0.1, d), V(s * 12.75, 8.3, d), 0x4c5258); boru('metal', 0.06, 0.045, V(s * 12.75, 8.25, d), V(s * 10.6, 8.66, d), 0x4c5258); kutu('metal', 0.95, 0.1, 0.34, s * 10.3, 8.64, d, 0x5a6066, 0); kutu('beton', 0.5, 0.5, 0.5, s * 12.75, 0.3, d, 0x8d8a84);
    koy('isikli', new T.BoxGeometry(0.74, 0.03, 0.25).translate(bas.x, bas.y + 0.02, bas.z), [34, 24, 14.5], 0); lambaKonum.push(bas);
    const p = new T.Mesh(new T.PlaneGeometry(1, 1), new T.MeshBasicMaterial({ map: hale, blending: T.AdditiveBlending, transparent: true, depthWrite: false, fog: false })); p.position.copy(bas); p.scale.setScalar(6); p.userData.d = d; p.layers.set(1); sahne.add(p); haleler.push(p);
  }
  const lambaR = new T.Color(1, 0.79, 0.55);
  for (const d of LAMBALAR.slice(0, 3)) for (const s of [-1, 1]) { const l = new T.SpotLight(lambaR, 950, 46, 1.22, 0.9, 2); l.position.copy(V(s * 10.3, 8.5, d)); l.target.position.copy(V(s * 7.2, 0, d + 0.5)); sahne.add(l, l.target); }
  for (const d of [84, 122, 168]) { const l = new T.PointLight(lambaR, 1500, 60, 2); l.position.copy(V(0, 11, d)); sahne.add(l); }
  { const l = new T.PointLight(new T.Color(1, 0.9, 0.72), 60, 20, 2); l.position.copy(V(0, -1.3, 44)); sahne.add(l); }
  sahne.add(new T.HemisphereLight(new T.Color(0.34, 0.48, 0.78), new T.Color(0.16, 0.14, 0.13), 0.62));
  const sirenI = [-1, 1].map((s) => { const l = new T.PointLight(0xff2a18, 0, 22, 2); l.position.copy(V(s * 5.7, 2.3, KOP1 - 0.8)); sahne.add(l); return l; });
  const isikI = new T.PointLight(0xffffff, 6, 11, 2); isikI.position.copy(V(6.4, 3.1, 18.2)); sahne.add(isikI);

  // ---------------------------------------------------------------- ağaçlar (kışın yapraksız)
  {
    const r = D.tohumlu(808), agacG = () => {
      const g = [], dal = (a, yon, boy, kal, n) => {
        const b = a.clone().addScaledVector(yon, boy), c = new T.CylinderGeometry(kal * 0.68, kal, boy, n > 3 ? 7 : 4, 1, true); c.applyMatrix4(new T.Matrix4().makeRotationFromQuaternion(new T.Quaternion().setFromUnitVectors(new T.Vector3(0, 1, 0), yon))); const o = a.clone().add(b).multiplyScalar(0.5); c.translate(o.x, o.y, o.z); g.push(c);
        if (n > 0) for (let i = 0, m = n > 3 ? 3 : 2 + (r() < 0.55 ? 1 : 0); i < m; i++) { const y = yon.clone().add(new T.Vector3((r() - 0.5) * 1.5, (r() - 0.18) * 0.7, (r() - 0.5) * 1.5)).normalize(); dal(b, y, boy * (0.62 + r() * 0.22), kal * 0.62, n - 1); }
      }; dal(new T.Vector3(0, 0, 0), new T.Vector3(0.03, 1, 0.02).normalize(), 2.3, 0.13, 5); return T.mergeGeometries(g);
    };
    const m = new T.MeshLambertMaterial({ color: 0x3a312a }), yer = [23.5, 45.4 + 20.5, 88, 112, 137, 164];
    for (let v = 0; v < 2; v++) { const im = new T.InstancedMesh(agacG(), m, yer.length); im.frustumCulled = false; let n = 0; const o = new T.Object3D(); for (const s of [-1, 1]) yer.forEach((d, i) => { if ((i + (s > 0 ? 1 : 0)) % 2 === v) { o.position.copy(V(s * 13.1, 0.15, d)); o.rotation.y = r() * 6.3; o.scale.setScalar(0.92 + r() * 0.3); o.updateMatrix(); im.setMatrixAt(n++, o.matrix); kutu('beton', 1.1, 0.12, 1.1, s * 13.1, 0.2, d, 0x77736b); } }); im.count = n; sahne.add(im); }
    for (const s of [-1, 1]) for (let d = 8; d < 96; d += 2.6) if ((d < 35 || d > 55) && !LAMBALAR.some((q) => Math.abs(q - d) < 0.8)) { boru('metal', 0.055, 0.055, V(s * 12.42, 0.14, d), V(s * 12.42, 0.95, d), 0x2a2e32, 7); boru('metal', 0.058, 0.058, V(s * 12.42, 0.8, d), V(s * 12.42, 0.88, d), 0xb9bcbe, 7); }
  }

  // ---------------------------------------------------------------- trafik ışığı, bariyer, pano, siren
  const isikR = { YUKSEK: [0xff1e10, 0.25, 0.02, 0.01], IZLEME: [0xffa414, 0.2, 0.12, 0.01], NORMAL: [0x1cff78, 0.01, 0.16, 0.06] }, lens = [];
  for (const [x, d] of [[-6.85, 20.4], [6.85, 20.4]]) {
    boru('metal', 0.075, 0.06, V(x, 0.1, d), V(x, 4.5, d), 0x33383d); kutu('boyali', 0.5, 1.36, 0.24, x, 3.95, d - 0.12, 0x0c0e10, 0); kutu('boyali', 0.66, 1.52, 0.03, x, 3.95, d + 0.02, 0x15181b, 0);
    ['YUKSEK', 'IZLEME', 'NORMAL'].forEach((ad2, i) => { const y = 4.38 - i * 0.43, m = new T.MeshBasicMaterial({ fog: true }), c = new T.Mesh(new T.CircleGeometry(0.155, 20), m); c.position.copy(V(x, y, d - 0.25)); sahne.add(c); const sip = new T.CylinderGeometry(0.18, 0.18, 0.26, 16, 1, true, -Math.PI * 0.62, Math.PI * 1.24); sip.rotateX(Math.PI / 2); sip.rotateZ(Math.PI); sip.translate(x, y, -(d - 0.36)); koy('boyali', sip, 0x0a0b0d, 0); lens.push([ad2, m]); });
  }
  M.boyali.side = T.DoubleSide;
  const kollar = [], ledM = new T.MeshBasicMaterial({ color: 0x000000 });
  for (const s of [-1, 1]) {
    kutu('boyali', 0.42, 1.08, 0.46, s * 6.86, 0.66, 18.3, 0xc98a08, 0); kutu('boyali', 0.46, 0.06, 0.5, s * 6.86, 1.22, 18.3, 0x2b2d30, 0); kutu('boyali', 0.3, 0.2, 0.01, s * 6.86, 0.86, 18.06, 0x14161a, 0);
    const k = new T.Group(), p = [], w = 5.95; for (let i = 0; i < 12; i++) p.push(renkle(new T.BoxGeometry(w / 12, 0.13 - i * 0.003, 0.045).translate(-s * (w / 24 + i * w / 12), 0, 0), i % 2 ? 0xc4120d : 0xe9e9e4)); p.push(renkle(new T.BoxGeometry(0.62, 0.24, 0.16).translate(s * 0.34, 0, 0), 0x2a2c2f));
    k.add(new T.Mesh(T.mergeGeometries(p), new T.MeshLambertMaterial({ vertexColors: true, map: beyaz })));
    const led = []; for (const t of [0.22, 0.48, 0.74, 0.98]) led.push(new T.SphereGeometry(0.05, 10, 8).translate(-s * w * t, 0.105, 0.02)); k.add(new T.Mesh(T.mergeGeometries(led), ledM));
    k.position.copy(V(s * 6.6, 1.04, 18.02)); k.userData.s = s; sahne.add(k); kollar.push(k);
  }
  const pan = D.pano(), panM = new T.MeshBasicMaterial({ map: pan.d, color: new T.Color(3.4, 3.4, 3.4) });
  {                                                    // yolu boydan boya geçen taşıyıcı ve üzerindeki pano
    const d = 36.4, y0 = 7.5, y1 = 8.5; for (const x of [-12.75, 12.75]) { boru('metal', 0.2, 0.17, V(x, 0, d), V(x, y1 + 0.2, d), 0x596067, 10); kutu('beton', 0.8, 0.5, 0.8, x, 0.3, d, 0x8d8a84); }
    for (const y of [y0, y1]) for (const z of [0, 0.7]) boru('metal', 0.055, 0.055, V(-12.75, y, d + z), V(12.75, y, d + z), 0x6b7278, 6);
    for (let x = -12, k = 0; x < 12; x += 1.5, k++) boru('metal', 0.03, 0.03, V(x, k % 2 ? y0 : y1, d), V(x + 1.5, k % 2 ? y1 : y0, d), 0x6b7278, 5);
    kutu('metal', 9.3, 3.3, 0.4, 0, 9.0, d - 0.3, 0x131518, 0); duzlem(8.9, 2.95, 0, 9.0, d - 0.52, panM);
  }
  const M3 = { NORMAL: ['ALT GEÇİT AÇIK', 'İYİ YOLCULUKLAR', '#38ff74'], IZLEME: ['DİKKAT', 'SU BİRİKİYOR', '#ffb01e'], YUKSEK: ['ALT GEÇİT KAPALI', 'DİĞER YOLU KULLANIN', '#ff5a1e'] };
  function panoYaz(du) {
    const { c, g, d } = pan, [a, b, r] = M3[du] || M3.NORMAL; g.fillStyle = '#020203'; g.fillRect(0, 0, c.width, c.height); g.fillStyle = r; g.textAlign = 'center'; g.textBaseline = 'middle';
    const yaz = (s, y, p) => { g.font = `700 ${p}px "Arial Narrow", "Segoe UI", Arial, sans-serif`; const o = Math.min(1, c.width * 0.94 / g.measureText(s).width); g.font = `700 ${p * o}px "Arial Narrow", "Segoe UI", Arial, sans-serif`; g.fillText(s, c.width / 2, y); }; yaz(a, 66, 84); yaz(b, 152, 62);
    g.fillStyle = 'rgba(0,0,0,.42)'; for (let x = 0; x < c.width; x += 4) g.fillRect(x, 0, 1, c.height); for (let y = 0; y < c.height; y += 4) g.fillRect(0, y, c.width, 1); d.needsUpdate = true;
  }
  const sirM = [-1, 1].map((s) => { const m = new T.MeshBasicMaterial({ color: 0x300403 }), k = new T.Mesh(new T.SphereGeometry(0.17, 14, 10), m); k.position.copy(V(s * 6.35, 1.72, KOP1 - 0.12)); sahne.add(k); boru('metal', 0.05, 0.05, V(s * 6.35, 1.3, KOP1 - 0.12), V(s * 6.35, 1.6, KOP1 - 0.12), 0x30343a); return m; });
  kutu('metal', 0.3, 0.16, 0.22, 0, -0.74, KOP1 - 0.05, 0xc9ccce, 0);       // ultrasonik sensör kutusu


  // ---------------------------------------------------------------- gökyüzü, su, yağmur
  const gokM = new T.ShaderMaterial({ ...G.GOK, side: T.BackSide, depthWrite: false, uniforms: { ...ortak, fogColor: { value: sahne.fog.color } } }), gok = new T.Mesh(new T.SphereGeometry(300, 32, 20), gokM); gok.frustumCulled = false; gok.renderOrder = -10; sahne.add(gok);
  const suM = new T.ShaderMaterial({ ...G.SU, transparent: true, depthWrite: false, uniforms: { ...ortak, uYan: { value: suRT.texture }, uYM: { value: suYM }, uAcik: { value: 0.1 }, uUyari: { value: new T.Vector3() }, fogColor: { value: sahne.fog.color }, fogDensity: { value: 0 } } });
  const su = new T.Mesh(yatay(-YOL, YOL, TEPE, TEPE2), suM); su.layers.set(1); su.frustumCulled = false; sahne.add(su);
  const lambaU = ZU.uLamba.value; lambaU.forEach((v, i) => { const p = lambaKonum[i]; v.set(p.x, p.y, p.z, 950); });
  function ornekli(n, taban, tanim, ekU) {
    const g = new T.InstancedBufferGeometry(); g.setAttribute('position', new T.BufferAttribute(new Float32Array(taban), 3)); g.setIndex([0, 1, 2, 0, 2, 3]); g.setAttribute('rast', new T.InstancedBufferAttribute(Float32Array.from({ length: n * 4 }, () => Math.random()), 4)); g.instanceCount = n;
    const m = new T.Mesh(g, new T.ShaderMaterial({ ...tanim, transparent: true, depthWrite: false, blending: T.AdditiveBlending, side: T.DoubleSide, uniforms: { ...ortak, uLamba: { value: lambaU }, ...ekU } })); m.frustumCulled = false; m.layers.set(1); m.renderOrder = 5; sahne.add(m); return m;
  }
  const yagmur = ornekli(8000, [-1, 0, 0, 1, 0, 0, 1, 1, 0, -1, 1, 0], G.YAGMUR, { uPx: { value: 0.001 } }), sicrama = ornekli(800, [-1, 0, 0, 1, 0, 0, 1, 1, 0, -1, 1, 0], G.SICRAMA, { uSu: { value: -9 } });

  // ---------------------------------------------------------------- trafik
  const farD = D.farIzi(), farIzM = new T.MeshBasicMaterial({ map: farD, color: new T.Color(0.2, 0.19, 0.165), blending: T.AdditiveBlending, transparent: true, depthWrite: false }), stopIzM = new T.MeshBasicMaterial({ map: hale, color: new T.Color(0.16, 0.012, 0.008), blending: T.AdditiveBlending, transparent: true, depthWrite: false });
  const gecilir = () => !hedef.kapali && an.su * OLCEK < 0.3, cevrim = () => an.t % 26;
  const kavsak = () => cevrim() > 13 && cevrim() < 23.5, yanYol = () => cevrim() < 10.5;
  const SERIT = [
    { x: 1.65, yon: 1, dur: [[DUR - 0.7, gecilir]], n: 2 }, { x: 4.65, yon: 1, dur: [[DUR - 0.7, gecilir]], n: 2 }, { x: -1.65, yon: -1, dur: [[UZAK - DUR2 - 0.6, gecilir]], n: 2 }, { x: -4.65, yon: -1, dur: [[UZAK - DUR2 - 0.6, gecilir]], n: 2 },
    { x: 8.75, yon: 1, dur: [[34.6, yanYol]], n: 1 }, { x: -8.75, yon: -1, dur: [[UZAK - 55.8, yanYol]], n: 2 }, { d: 43.2, yon: 1, dur: [[31, kavsak]], n: 1, boy: 90 }, { d: 47.2, yon: -1, dur: [[31, kavsak]], n: 1, boy: 90 },
  ];
  const TIP = ['sedan', 'suv', 'hatch', 'sedan', 'panelvan', 'hatch'], araclar = []; let sira = 0;
  function siradaki() { const t = sira % 7 === 3, tip = t ? 'sedan' : TIP[sira % TIP.length], r = t ? 0xe0a400 : tip === 'panelvan' ? 0xb4b6b7 : RENKLER[(sira * 3 + 1) % RENKLER.length]; sira++; return [tip, r, { taksi: t }]; }
  const yeniArac = () => arac(...siradaki());
  for (const se of SERIT) { se.boy ??= UZAK; se.liste = []; for (let i = 0; i < se.n; i++) {
    const g = yeniArac(), a = { g, se, s: se.d ? 8 + rast() * 10 : 12 + (i + rast() * 0.5) * se.boy / se.n * 0.72, hiz: 9, v0: 10 + rast() * 3, fren: 0, L: g.userData.L };
    const f = new T.Mesh(new T.PlaneGeometry(5, 13), farIzM), q = new T.Mesh(new T.PlaneGeometry(3.6, 3.2), stopIzM); for (const m of [f, q]) { m.rotation.x = -Math.PI / 2; m.layers.set(1); m.renderOrder = 2; g.add(m); } f.position.set(0, 0.035, -a.L / 2 - 6.4); q.position.set(0, 0.03, a.L / 2 + 0.9); a.far = f; a.stop = q;
    sahne.add(g); se.liste.push(a); araclar.push(a); } }
  const parkli = []; for (const [s, d] of [[1, 14.5], [1, 20.4], [1, 29], [-1, 12.6], [-1, 24.6], [-1, 30.4], [1, 60.5], [1, 66.6], [-1, 63], [-1, 74], [1, 82]]) { const [tip, r] = siradaki(), o = new T.Object3D(); o.position.copy(V(s * 11.12, 0, d)); o.rotation.y = (s < 0 ? Math.PI : 0) + (rast() - 0.5) * 0.03; o.updateMatrix(); const p = duranArac(tip, r, o.matrix); (kova.arac ??= []).push(p.govde); (kova.aracCam ??= []).push(p.cam); parkli.push({ position: o.position, rotation: o.rotation, userData: p }); }
  function trafik(dt) {
    for (const a of araclar) {
      const { se } = a; let bos = 1e9;
      for (const b of se.liste) if (b !== a) { const m = b.s - a.s; if (m > 0) bos = Math.min(bos, m - (a.L + b.L) / 2 - 1.6); }
      for (const [s, acik] of se.dur) { const m = s - (a.s + a.L / 2); if (!acik() && m > -1.2) bos = Math.min(bos, m); }
      const iste = Math.min(a.v0 * (1 - 0.25 * an.yagis) * (hedef.durum === 'IZLEME' ? 0.65 : 1), Math.sqrt(Math.max(0, bos) * 5));
      a.fren = ara(a.fren, iste < a.hiz - 0.3 || iste < 0.3 ? 1 : 0, Math.min(1, dt * 7)); a.hiz += kis(iste - a.hiz, -7 * dt, 2.4 * dt); if (a.hiz < 0.03) a.hiz = 0; a.s += a.hiz * dt;
      if (a.s > se.boy) { const bas = se.d ? 0 : -9; if (!se.liste.some((b) => b !== a && b.s < bas + 9)) a.s = bas; else a.s = se.boy + 0.1; }
      const g = a.g; if (se.d) { g.position.copy(V(se.yon * (a.s - se.boy / 2), 0, se.d)); g.rotation.set(0, -se.yon * Math.PI / 2, 0); }
      else { const d = se.yon > 0 ? a.s : se.boy - a.s, ana = Math.abs(se.x) < YOL, on = ana ? yolY(d + se.yon * 1.3) : 0, ark = ana ? yolY(d - se.yon * 1.3) : 0; g.position.copy(V(se.x, (on + ark) / 2, d)); g.rotation.set(0, se.yon > 0 ? 0 : Math.PI, 0); g.rotateX(Math.atan2(on - ark, 2.6)); }
      g.userData.fren(a.fren); a.stop.scale.setScalar(0.75 + 0.45 * a.fren);
    }
    const yak = [...araclar.map((a) => a.g), ...parkli].filter((g) => g.position.z < 4).sort((a, b) => b.position.z - a.position.z), u = ZU.uArac.value;
    for (let i = 0; i < 14; i++) { const g = yak[i]; if (!g) { u[i].set(0, 500, 1, 1); continue; } const en = Math.abs(Math.sin(g.rotation.y)) > 0.7; u[i].set(g.position.x, g.position.z, (en ? g.userData.L : g.userData.W) / 2, (en ? g.userData.W : g.userData.L) / 2); }
  }
  const yayalar = [[14.6, 30, -1, 0x2b3038, 0x14161a], [13.9, 62, 1, 0x4a2f28, 0x5b1518], [-14.5, 26, 1, 0x33363c, 0x1b2a3f], [-13.8, 58, -1, 0x5b5348, 0x17181b], [-15, 84, 1, 0x20252c, 0x5a4a1c], [14.9, 92, -1, 0x3a3f46, 0x16181b]].map(([x, d, yon, r, s], i) => { const g = yaya(r, s); g.rotation.y = yon > 0 ? 0 : Math.PI; sahne.add(g); return { g, x, d, yon, v: 1.15 + i * 0.07, f: i }; });

  for (const [k, g] of Object.entries(kova)) sahne.add(new T.Mesh(T.mergeGeometries(g), M[k]));

  // ---------------------------------------------------------------- ayna görüntüsü
  const ayKam = new T.PerspectiveCamera(), duz = new T.Plane(), kesit = new T.Vector4(), q4 = new T.Vector4(), don = new T.Matrix4();
  function ayna(y, rt, YM) {
    const n = new T.Vector3(0, 1, 0), p = new T.Vector3(0, y, 0); don.extractRotation(kam.matrixWorld); const bak = new T.Vector3(0, 0, -1).applyMatrix4(don).add(kam.position);
    ayKam.position.set(kam.position.x, 2 * y - kam.position.y, kam.position.z); ayKam.up.set(0, 1, 0).applyMatrix4(don).reflect(n); ayKam.lookAt(bak.x, 2 * y - bak.y, bak.z); ayKam.far = kam.far; ayKam.updateMatrixWorld(); ayKam.projectionMatrix.copy(kam.projectionMatrix);
    YM.set(0.5, 0, 0, 0.5, 0, 0.5, 0, 0.5, 0, 0, 0.5, 0.5, 0, 0, 0, 1).multiply(ayKam.projectionMatrix).multiply(ayKam.matrixWorldInverse);
    duz.setFromNormalAndCoplanarPoint(n, p).applyMatrix4(ayKam.matrixWorldInverse); kesit.set(duz.normal.x, duz.normal.y, duz.normal.z, duz.constant); const e = ayKam.projectionMatrix.elements;   // eğik yakın düzlem (Lengyel)
    q4.set((Math.sign(kesit.x) + e[8]) / e[0], (Math.sign(kesit.y) + e[9]) / e[5], -1, (1 + e[10]) / e[14]); kesit.multiplyScalar(2 / kesit.dot(q4)); e[2] = kesit.x; e[6] = kesit.y; e[10] = kesit.z + 1 - 0.003; e[14] = kesit.w; ayKam.projectionMatrixInverse.copy(ayKam.projectionMatrix).invert();
    cizer.setRenderTarget(rt); cizer.render(sahne, ayKam);
  }

  // ---------------------------------------------------------------- ışık taşması ve kamera efekti
  const eKam = new T.OrthographicCamera(-1, 1, 1, -1, 0, 1), eGeo = new T.BufferGeometry(); eGeo.setAttribute('position', new T.BufferAttribute(new Float32Array([-1, -1, 0, 3, -1, 0, -1, 3, 0]), 3));
  const eM = (f, u, ek = {}) => new T.ShaderMaterial({ vertexShader: G.EKRAN_V, fragmentShader: f, uniforms: u, depthTest: false, depthWrite: false, ...ek });
  const kucM = eM(G.KUCULT, { tS: { value: null }, px: { value: new T.Vector2() }, ilk: { value: 0 } }), buyM = eM(G.BUYUT, { tS: { value: null }, px: { value: new T.Vector2() }, guc: { value: 1 } }, { blending: T.AdditiveBlending, transparent: true }), sonM = eM(G.SON, { tS: { value: null }, tB: { value: null }, tC: { value: null }, en: { value: 1 }, uPoz: { value: 1.55 }, uT: ortak.uT, uYagis: ortak.uYagis });
  const eMesh = new T.Mesh(eGeo, sonM), eSahne = new T.Scene(); eMesh.frustumCulled = false; eSahne.add(eMesh);
  const ekran = (m, rt) => { eMesh.material = m; cizer.setRenderTarget(rt); cizer.render(eSahne, eKam); };
  let anaRT = null, piramit = [], bulanik = null, olcek = 1, W = 0, H = 0;
  function boyut() {
    const r = cv.getBoundingClientRect(); if (!r.width || !r.height) return false; const k = Math.min(devicePixelRatio || 1, 1.5) * olcek, w = Math.max(2, Math.round(r.width * k)), h = Math.max(2, Math.round(r.height * k)); if (w === W && h === H) return true;
    W = w; H = h; cizer.setSize(w, h, false); anaRT?.dispose(); piramit.forEach((p) => p.dispose()); bulanik?.dispose();
    anaRT = new T.WebGLRenderTarget(w, h, { type: T.HalfFloatType, samples: 4 }); piramit = []; for (let i = 1; i <= 6; i++) piramit.push(new T.WebGLRenderTarget(Math.max(2, w >> i), Math.max(2, h >> i), { type: T.HalfFloatType, depthBuffer: false })); bulanik = new T.WebGLRenderTarget(Math.max(2, w >> 2), Math.max(2, h >> 2), { type: T.HalfFloatType, depthBuffer: false });
    const en = w / h, yatayA = 27.4 * Math.PI / 180, t = Math.min(Math.tan(yatayA) / Math.min(en, 1.75), 0.86); kam.aspect = en; kam.fov = 2 * Math.atan(t) * 180 / Math.PI; kam.updateProjectionMatrix();
    kam.position.set(0.35, KAM_Y, 0); kam.rotation.set(-Math.atan(0.50 * t), -0.012, 0, 'YXZ'); kam.updateMatrixWorld(); yagmur.material.uniforms.uPx.value = 2 * t / h; return true;
  }

  // ---------------------------------------------------------------- zaman ve çizim
  let yazilan = '';
  function ilerle(dt) {
    an.t += dt; const y = 1 - Math.exp(-dt * 1.6); an.yagis = ara(an.yagis, hedef.yagis, y); an.su = ara(an.su, hedef.su, y); an.kol += kis((hedef.kapali ? 1 : 0) - an.kol, -dt * 0.7, dt * 0.7); an.islak = ara(an.islak, hedef.yagis > 0.02 ? 1 : 0.5, 1 - Math.exp(-dt * 0.35)); trafik(Math.min(dt, 0.1));
    for (const p of yayalar) { p.d += p.yon * p.v * dt; if (p.d > 120) p.d = 54; if (p.yon > 0 && p.d > 37 && p.d < 53) p.d = 8; if (p.yon < 0 && p.d < 54 && p.d > 38) p.d = 118; if (p.d < 4) p.d = 36; p.f += dt * p.v * 4.4; p.g.position.set(p.x, 0.16, -p.d); p.g.userData.yuru(p.f); p.g.userData.semsiye(an.yagis > 0.03); }
  }
  function ciz() {
    const du = isikR[hedef.durum] ? hedef.durum : 'NORMAL', t = an.t, yan = du !== 'YUKSEK' || t % 1 < 0.6, der = an.su * OLCEK;
    if (du !== yazilan) { yazilan = du; panoYaz(du); } ortak.uT.value = t % 3600; ortak.uYagis.value = an.yagis; ortak.uIslak.value = an.islak;
    sahne.fog.density = 0.0058 + 0.0052 * an.yagis; suM.uniforms.fogDensity.value = sahne.fog.density;
    for (const [a, m] of lens) { const c = m.color.set(isikR[a][0]); if (a === du && yan) c.multiplyScalar(11); else c.multiplyScalar(0.035); } isikI.color.set(isikR[du][0]); isikI.intensity = yan ? 7 : 0; suM.uniforms.uUyari.value.set(...isikI.color.toArray()).multiplyScalar(yan ? 1 : 0.2);
    const aci = (1 - an.kol) * 1.46; for (const k of kollar) k.rotation.z = -k.userData.s * aci; if (an.kol > 0.05 && t % 0.84 < 0.44) ledM.color.setRGB(16, 0.5, 0.3); else ledM.color.setRGB(0.07, 0.012, 0.01);
    sirM.forEach((m, i) => { const g = du === 'YUKSEK' ? Math.max(0, Math.sin(t * 7.5 + i * Math.PI)) ** 3 : 0; m.color.setRGB(0.12 + 30 * g, 0.01 + 1.3 * g, 0.01 + 0.7 * g); sirenI[i].intensity = 95 * g; });
    for (const h of haleler) { h.quaternion.copy(kam.quaternion); h.material.color.setRGB(1, 0.74, 0.46).multiplyScalar((0.11 + 0.3 * an.yagis) * Math.exp(-((sahne.fog.density * h.userData.d) ** 2)) * (h.userData.d > 60 ? 0.6 : 1)); }
    const isl = kis((an.islak - 0.4) / 0.6, 0, 1); M.beton.color.setScalar(1 - 0.42 * isl); M.govde.color.setScalar(1 - 0.25 * isl);
    su.visible = der > 0.015; su.position.y = -DERIN + der; sicrama.material.uniforms.uSu.value = der > 0.015 ? -DERIN + der : -9; yagmur.visible = sicrama.visible = an.yagis > 0.01;
    cizer.info.reset(); ayna(0, yanRT, yanYM); if (su.visible) ayna(-DERIN + der, suRT, suYM);
    cizer.setRenderTarget(anaRT); cizer.render(sahne, kam);
    kucM.uniforms.tS.value = anaRT.texture; kucM.uniforms.px.value.set(1.6 / W, 1.6 / H); kucM.uniforms.ilk.value = 0; ekran(kucM, bulanik);
    piramit.forEach((p, i) => { const k = i ? piramit[i - 1] : anaRT; kucM.uniforms.tS.value = k.texture; kucM.uniforms.px.value.set(1 / k.width, 1 / k.height); kucM.uniforms.ilk.value = i ? 0 : 1; ekran(kucM, p); });
    cizer.autoClear = false; for (let i = piramit.length - 1; i > 0; i--) { const k = piramit[i]; buyM.uniforms.tS.value = k.texture; buyM.uniforms.px.value.set(1.2 / k.width, 1.2 / k.height); buyM.uniforms.guc.value = 0.9; ekran(buyM, piramit[i - 1]); } cizer.autoClear = true;
    sonM.uniforms.tS.value = anaRT.texture; sonM.uniforms.tB.value = piramit[0].texture; sonM.uniforms.tC.value = bulanik.texture; sonM.uniforms.en.value = W / H; ekran(sonM, null);
  }

  let onceki = 0, gorunur = true, bitti = false, sure = 0, sayi = -60;
  if ('IntersectionObserver' in window) new IntersectionObserver((e) => { gorunur = e[e.length - 1].isIntersecting; }).observe(cv);
  function kapat(neden) { if (bitti) return; bitti = true; cizer.dispose(); bozulunca(neden); }
  cv.addEventListener('webglcontextlost', (e) => { e.preventDefault(); kapat('bağlam kayboldu'); });
  function dongu(t) {
    if (bitti) return; requestAnimationFrame(dongu);
    const dt = (t - onceki) / 1000; if (dt < (azHareket ? 1 : 0.0305) || !gorunur || document.hidden) return; onceki = t; if (!boyut()) return;
    try { ilerle(Math.min(dt, azHareket ? 1 : 0.1)); ciz(); } catch (h) { console.error(h); kapat(String(h)); return; }
    // yavaş bilgisayarda çözünürlüğü düşür; yine yetmezse düz çizime dön
    if (!azHareket && dt < 1) { sure += dt; if (++sayi === 45) { const o = sure / sayi; if (o > 0.05 && olcek > 0.55) olcek *= 0.8; else if (o > 0.14) kapat('yavaş ekran kartı'); sure = sayi = 0; } }
  }
  // gölgelendiriciler arka planda derlenir; bu sırada sayfa donmaz
  boyut(); cizer.setRenderTarget(anaRT); su.visible = yagmur.visible = sicrama.visible = true;
  const hazir = cizer.compileAsync(sahne, kam).then(() => { ilerle(0.05); if (boyut()) ciz(); requestAnimationFrame(dongu); });
  return {
    hazir,
    guncelle(h) { Object.assign(hedef, h); },
    ilerlet(sn) { for (let k = 0; k < sn; k += 0.05) ilerle(0.05); if (boyut()) ciz(); },   // ekran görüntüsü ve deneme için
    bilgi: () => ({ kart, W, H, olcek, cizim: cizer.info.render.calls, ucgen: cizer.info.render.triangles, su: an.su, kol: an.kol }),
  };
}
