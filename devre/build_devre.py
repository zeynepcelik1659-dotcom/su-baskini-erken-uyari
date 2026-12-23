"""
Su Baskini prototipi - kablolama / devre semasi ureticisi.
Cikti: devre_semasi.svg  (tarayicida acilir; renkler CSS degiskenleriyle temalanabilir)
Calistirma: python build_devre.py
"""
import os
from xml.sax.saxutils import escape

OUT = os.path.dirname(os.path.abspath(__file__))
W, H = 1440, 1200
el = []

COL = {"v12": "#c92a2a", "v5": "#e8590c", "v33": "#2b8a3e", "sig": "#1971c2", "sig5": "#7048e8",
       "gnd": "#212529", "load": "#868e96"}


def t(x, y, s, cls="t", anchor="start"):
    el.append(f'<text x="{x}" y="{y}" class="{cls}" text-anchor="{anchor}">{escape(s)}</text>')


def rect(x, y, w, h, cls="box", rx=6):
    el.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="{rx}" class="{cls}"/>')


def wire(pts, c):
    p = " ".join(f"{x},{y}" for x, y in pts)
    el.append(f'<polyline points="{p}" class="w {c}"/>')


def dot(x, y, c):
    el.append(f'<circle cx="{x}" cy="{y}" r="3.6" class="f{c}"/>')


def gnd(x, y):
    el.append(f'<g class="gs"><line x1="{x}" y1="{y}" x2="{x}" y2="{y + 10}"/>'
              f'<line x1="{x - 9}" y1="{y + 10}" x2="{x + 9}" y2="{y + 10}"/>'
              f'<line x1="{x - 6}" y1="{y + 14}" x2="{x + 6}" y2="{y + 14}"/>'
              f'<line x1="{x - 3}" y1="{y + 18}" x2="{x + 3}" y2="{y + 18}"/></g>')


def flag(x, y, s, c, side="right"):
    w = 14 + 7.2 * len(s)
    x0 = x if side == "right" else x - w
    el.append(f'<rect x="{x0}" y="{y - 10}" width="{w}" height="20" rx="10" class="fl {c}"/>')
    el.append(f'<text x="{x0 + w / 2}" y="{y + 4}" class="flt t{c}" text-anchor="middle">{escape(s)}</text>')
    return x0 + w if side == "right" else x0


def res_h(x, y, label=None, c="sig"):          # yatay direnc, x..x+30
    el.append(f'<rect x="{x}" y="{y - 5}" width="30" height="10" class="cmp"/>')
    if label:
        t(x + 15, y - 9, label, "ts", "middle")


def res_v(x, y, label=None):                   # dikey direnc, y..y+30
    el.append(f'<rect x="{x - 5}" y="{y}" width="10" height="30" class="cmp"/>')
    if label:
        t(x - 9, y + 19, label, "ts", "end")


def diode_v(x, y_top, label=None):              # katot ustte, y_top..y_top+20
    el.append(f'<polygon points="{x - 8},{y_top + 20} {x + 8},{y_top + 20} {x},{y_top + 4}" class="cmp"/>'
              f'<line x1="{x - 8}" y1="{y_top + 4}" x2="{x + 8}" y2="{y_top + 4}" class="cmpl"/>')
    if label:
        t(x + 12, y_top + 15, label, "ts")


def diode_h_left(x, y, label=None):             # katot solda, x..x+24
    el.append(f'<polygon points="{x + 22},{y - 8} {x + 22},{y + 8} {x + 4},{y}" class="cmp"/>'
              f'<line x1="{x + 4}" y1="{y - 8}" x2="{x + 4}" y2="{y + 8}" class="cmpl"/>')
    if label:
        t(x + 12, y - 14, label, "ts", "middle")


def motor(x, y, label):
    el.append(f'<circle cx="{x}" cy="{y}" r="16" class="cmp"/>')
    t(x, y + 5, "M", "t tb", "middle")
    t(x - 22, y + 4, label, "ts", "end")


def mosfet(x, y, label):
    """N kanal: dren (x, y-25) ustte, kaynak (x, y+25) altta, kapi solda (x-26, y)."""
    el.append(f'<g class="ms"><line x1="{x - 12}" y1="{y - 14}" x2="{x - 12}" y2="{y + 14}"/>'
              f'<line x1="{x - 6}" y1="{y - 16}" x2="{x - 6}" y2="{y - 8}"/>'
              f'<line x1="{x - 6}" y1="{y - 4}" x2="{x - 6}" y2="{y + 4}"/>'
              f'<line x1="{x - 6}" y1="{y + 8}" x2="{x - 6}" y2="{y + 16}"/>'
              f'<line x1="{x - 6}" y1="{y - 12}" x2="{x}" y2="{y - 12}"/>'
              f'<line x1="{x}" y1="{y - 12}" x2="{x}" y2="{y - 25}"/>'
              f'<line x1="{x - 6}" y1="{y + 12}" x2="{x}" y2="{y + 12}"/>'
              f'<line x1="{x}" y1="{y + 12}" x2="{x}" y2="{y + 25}"/>'
              f'<line x1="{x - 6}" y1="{y}" x2="{x}" y2="{y}"/><line x1="{x}" y1="{y}" x2="{x}" y2="{y + 12}"/>'
              f'<line x1="{x - 26}" y1="{y + 10}" x2="{x - 12}" y2="{y + 10}"/></g>'
              f'<polygon points="{x - 6},{y} {x - 1},{y - 3} {x - 1},{y + 3}" class="fgnd"/>')
    t(x + 10, y + 4, label, "ts")


def card(x, y, w, h, title, lines, pins_right=(), pins_left=()):
    rect(x, y, w, h)
    t(x + 10, y + 17, title, "t tb")
    for i, s in enumerate(lines):
        t(x + 10, y + 33 + 15 * i, s, "ts")
    for py, name in pins_right:
        t(x + w - 6, py + 4, name, "pn", "end")
    for py, name in pins_left:
        t(x + 6, py + 4, name, "pn")


# ------------------------------------------------------------------ 1) GUC KATI (pompasiz: tek 5 V besleme)
rect(20, 20, W - 40, 310, "sec", 10)
t(34, 46, "1 · GÜÇ KATI  (tek 5 V adaptör → 3,3 V kartın üstünde)", "t th")

rect(40, 70, 170, 92)
t(50, 94, "5 V · 3 A adaptör", "t tb")
t(50, 111, "5,5×2,1 mm fiş (15 W)", "ts")
t(50, 126, "dişi DC jak + vidalı klemens", "ts")
t(202, 99, "+", "pn", "end")
t(202, 144, "−", "pn", "end")
wire([(210, 95), (253, 95)], "v5")
el.append('<g class="ms"><circle cx="256" cy="95" r="3"/><circle cx="300" cy="95" r="3"/>'
          '<line x1="258" y1="93" x2="297" y2="79"/></g>')
t(250, 70, "S1 anahtar", "ts")
wire([(303, 95), (345, 95)], "v5")
el.append('<rect x="345" y="89" width="46" height="12" rx="2" class="cmp"/>'
          '<line x1="345" y1="95" x2="391" y2="95" class="cmpl"/>')
t(368, 120, "F1 2,5 A sigorta", "ts", "middle")
wire([(391, 95), (640, 95)], "v5")
dot(520, 95, "v5")
wire([(520, 95), (520, 122)], "v5")
el.append('<line x1="508" y1="122" x2="532" y2="122" class="cmpl"/>'
          '<line x1="508" y1="129" x2="532" y2="129" class="cmpl"/>')
t(535, 119, "+", "ts")
wire([(520, 129), (520, 150)], "gnd")
gnd(520, 150)
t(540, 148, "C1 1000 µF / 16 V (servo darbeleri için)", "ts")
fx = flag(640, 95, "+5 V", "v5")
t(fx + 10, 92, "Tüketiciler: 2 servo, HC-SR04, buzzer, trafik ışıkları,", "ts")
t(fx + 10, 107, "LS1-HV, D1 → ESP32 5V pini, ops. 5 V LED şerit", "ts")
wire([(210, 140), (240, 140)], "gnd")
gnd(240, 140)
t(40, 200, "Neden 12 V yok?", "t tb")
t(40, 218, "Su devresi pompasız (yerçekimli, 0,5 L): suyu Mariotte şişesi ve musluklar yönetir. En büyük", "ts")
t(40, 234, "tüketici servolar olduğu için tek bir 5 V adaptör yeter; XL4015, MOSFET ve pompa", "ts")
t(40, 250, "diyotları gerekmez. 12 V ile su hiçbir yerde yan yana gelmez.", "ts")
t(40, 290, "+3V3: ESP32 kartının kendi regülatöründen → OLED, LS1-LV, R1 (buton), yağmur sensörü (≤ 150 mA)", "ts")
t(40, 306, "Tüm GND'ler ortak; yıldız noktası sürücü kartındaki J1 (−). Güç kabloları 18 AWG, sinyal 22–24 AWG.", "ts")

rect(1090, 56, 314, 224, "box2", 8)
t(1102, 78, "Akım bütçesi (en kötü durum, 5 V)", "t tb")
for i, s_ in enumerate(["2 servo takılma anı: 2 × ≈0,7 A",
                        "ESP32 Wi-Fi tepe akımı: ≈0,3 A",
                        "Sensörler + buzzer + ışıklar: ≈0,15 A",
                        "Ops. 5 V LED şerit (50 cm): ≈0,3 A",
                        "Toplam ≈2,1 A  <  3 A adaptör",
                        "→ yaklaşık %30 güvenlik payı",
                        "Servolar aynı anda takılmaz; normalde",
                        "≈0,6 A. Kamera: dizüstü USB"]):
    t(1102, 100 + 22 * i, s_, "ts")

# ------------------------------------------------------------------ 3) ESP32
EL, ER, Y0, P = 590, 830, 460, 50
left = [("3V3", "v33"), ("GND", "gnd"), ("GPIO25 · TRIG", "sig"), ("GPIO26 · ECHO", "sig"),
        ("GPIO27 · boş", "sig"), ("GPIO4 · FS1", "sig"), ("GPIO13 · FS2", "sig"),
        ("GPIO35 · BTN", "sig"), ("GPIO36 · YAĞMUR", "sig")]
right = [("5V (VIN)", "v5"), ("GND", "gnd"), ("SERVO_L · GPIO32", "sig"), ("SERVO_R · GPIO33", "sig"),
         ("KIRMIZI · GPIO19", "sig"), ("SARI · GPIO18", "sig"), ("YEŞİL · GPIO23", "sig"),
         ("BUZZER · GPIO14", "sig"), ("SDA · GPIO21", "sig"), ("SCL · GPIO22", "sig")]
t((EL + ER) / 2, 384, "3 · DENETLEYİCİ", "t th", "middle")
t((EL + ER) / 2, 406, "ESP32-WROOM-32 DevKit (30/38 pin)", "t tb", "middle")
rect(EL, 420, ER - EL, 520, "mcu", 10)
for i, (n, c) in enumerate(left):
    y = Y0 + P * i
    wire([(EL, y), (EL - 30, y)], c)
    t(EL + 8, y + 4, n, "pn")
for i, (n, c) in enumerate(right):
    y = Y0 + P * i
    wire([(ER, y), (ER + 30, y)], c)
    t(ER - 8, y + 4, n, "pn", "end")
t((EL + ER) / 2, 962, "Genişletme kartına takılı · USB → dizüstü", "ts", "middle")
t((EL + ER) / 2, 978, "(programlama + seri telemetri) · boş: 16, 17, 34", "ts", "middle")

# ------------------------------------------------------------------ 2) GIRISLER
t(30, 384, "2 · GİRİŞLER (sensörler)", "t th")
flag(EL - 30, Y0, "+3V3 çıkışı", "v33", "left")
gnd(EL - 30, Y0 + P)

# seviye donusturucu
LSx0, LSx1 = 290, 470
t(LSx0, 528, "LS1 seviye dönüştürücü", "t tb")
rect(LSx0, 535, LSx1 - LSx0, 145)
for y, a, b in ((560, "HV3", "LV3"), (610, "HV1", "LV1"), (660, "HV2", "LV2")):
    t(LSx0 + 6, y + 4, a, "pn")
    t(LSx1 - 6, y + 4, b, "pn", "end")
t((LSx0 + LSx1) / 2, 578, "BSS138 · 4 kanal", "ts", "middle")
t((LSx0 + LSx1) / 2, 594, "HV = +5 V", "ts", "middle")
t((LSx0 + LSx1) / 2, 628, "LV = +3V3", "ts", "middle")
t((LSx0 + LSx1) / 2, 644, "GND ortak", "ts", "middle")
t((LSx0 + LSx1) / 2, 674, "2. ve 4. kanal boş", "ts", "middle")
for y in (560, 610):
    wire([(LSx1, y), (EL - 30, y)], "sig")

card(30, 530, 180, 105, "HC-SR04", ["ultrasonik mesafe", "VCC → +5 V", "GND → GND", "köprü altında, aşağı"],
     pins_right=[(560, "TRIG"), (610, "ECHO")])
wire([(210, 560), (LSx0, 560)], "sig5")
wire([(210, 610), (LSx0, 610)], "sig5")
t(40, 666, "GPIO27 boş: debi sensörü yok;", "ts")
t(40, 682, "yağış debisi dereceli kap +", "ts")
t(40, 698, "kronometreyle ölçülür.", "ts")

inputs = [
    (710, "SW1 şamandıra 1 · uyarı 15 mm", "NO kontak: bir uç → GPIO4, diğer uç → GND"),
    (760, "SW2 şamandıra 2 · kritik 30 mm", "NO kontak: bir uç → GPIO13, diğer uç → GND"),
    (810, "SW3 buton · arıza senaryosu", "buton → GND; R1 10 kΩ → +3V3 (pull-up şart)"),
    (860, "Yağmur sensörü FC-37 (başlığın altında)", "VCC +3V3, GND, AO → GPIO36 (VP)"),
]
for y, a, b in inputs:
    card(222, y - 20, 290, 40, a, [])
    t(232, y + 15, b, "ts")
    wire([(512, y), (EL - 30, y)], "sig")

# ------------------------------------------------------------------ 4) CIKISLAR
t(ER + 100, 384, "4 · ÇIKIŞLAR (eyleyiciler)", "t th")
wire([(ER + 30, Y0), (ER + 44, Y0)], "v5")
diode_h_left(ER + 44, Y0, "D1 1N5819")
wire([(ER + 68, Y0), (ER + 84, Y0)], "v5")
fx = flag(ER + 84, Y0, "+5 V", "v5")
t(fx + 8, Y0 + 4, "USB takılıyken çakışmayı önler", "ts")
gnd(ER + 30, Y0 + P)

CX0, CX1 = 930, 1200
for y, a, b in ((560, "M1 servo SOL · MG90S/SG90", "kahve GND · kırmızı +5 V · turuncu sinyal"),
                (610, "M2 servo SAĞ · MG90S/SG90", "kahve GND · kırmızı +5 V · turuncu sinyal")):
    card(CX0, y - 20, CX1 - CX0, 40, a, [], pins_left=[])
    t(CX0 + 10, y + 15, b, "ts")
    wire([(ER + 30, y), (CX0, y)], "sig")

rect(CX0, 640, CX1 - CX0, 140)
for y, n in ((660, "R"), (710, "Y"), (760, "G")):
    t(CX0 + 8, y + 4, n, "pn")
    wire([(ER + 30, y), (CX0, y)], "sig")
t(CX0 + 34, 684, "2 × trafik ışığı modülü (R-Y-G)", "t tb")
t(CX0 + 34, 700, "sol ve sağ giriş, paralel bağlı", "ts")
t(CX0 + 34, 730, "GND ortak · dirençler modülün üstünde", "ts")
t(CX0 + 34, 746, "pin başına ≤ 20 mA (iki modül ≈ 10 mA)", "ts")

card(CX0, 790, CX1 - CX0, 40, "BZ1 5 V aktif buzzer + Q3 2N2222", [])
t(CX0 + 10, 825, "GPIO14 → 1 kΩ → baz · buzzer: +5 V ↔ kolektör", "ts")
wire([(ER + 30, 810), (CX0, 810)], "sig")

rect(CX0, 840, CX1 - CX0, 90)
t(CX0 + 8, 864, "SDA", "pn")
t(CX0 + 8, 914, "SCL", "pn")
wire([(ER + 30, 860), (CX0, 860)], "sig")
wire([(ER + 30, 910), (CX0, 910)], "sig")
t(CX0 + 44, 864, "OLED 0,96\" SSD1306 I2C (0x3C)", "t tb")
t(CX0 + 44, 882, "VCC → +3V3 · GND → GND", "ts")
t(CX0 + 44, 898, "DİKKAT: pin sırası modüle göre", "ts")
t(CX0 + 44, 913, "GND-VCC ya da VCC-GND olabilir!", "ts")

# ------------------------------------------------------------------ LEJANT + KURALLAR
rect(30, 940, 530, 240, "box2", 8)
t(44, 964, "Renkler", "t tb")
for i, (c, s_) in enumerate([("v5", "+5 V"), ("v33", "+3,3 V"), ("gnd", "GND"),
                             ("sig", "3,3 V sinyal"), ("sig5", "5 V sinyal (yalnız LS1'in HV tarafı)")]):
    yy = 984 + 19 * i
    wire([(46, yy), (82, yy)], c)
    t(92, yy + 4, s_, "ts")
t(300, 964, "Altın kurallar", "t tb")
for i, s_ in enumerate(["1. Tüm GND'ler ortak olmalı.",
                        "2. Adaptör gerçekten 5 V mu? Bağlamadan",
                        "    multimetreyle ölç (4,9–5,3 V).",
                        "3. 5 V sinyal ESP32'ye doğrudan girmez (LS1).",
                        "4. Servolar ESP32'den değil sürücü",
                        "    kartından beslenir.",
                        "5. Elektronik kutusu sudan yüksekte,",
                        "    kablolarda damla döngüsü.",
                        "6. Gerilim altındayken kablo değiştirme."]):
    t(300, 984 + 19 * i, s_, "ts")

style = """
.bg{fill:var(--sch-bg,#ffffff)}
.box{fill:var(--sch-box,#f6f7f9);stroke:var(--sch-ink,#1f2328);stroke-width:1.3}
.box2{fill:var(--sch-box2,#fbfbfc);stroke:var(--sch-muted,#8c959f);stroke-width:1}
.mcu{fill:var(--sch-mcu,#e7f0fb);stroke:var(--sch-ink,#1f2328);stroke-width:2}
.sec{fill:none;stroke:var(--sch-muted,#8c959f);stroke-width:1;stroke-dasharray:6 5}
.t{fill:var(--sch-ink,#1f2328);font-family:"Segoe UI",Arial,sans-serif;font-size:13px}
.tb{font-weight:700}
.th{font-size:15px;font-weight:700}
.ts{fill:var(--sch-muted2,#4b535c);font-family:"Segoe UI",Arial,sans-serif;font-size:11.5px}
.pn{fill:var(--sch-ink,#1f2328);font-family:Consolas,"Cascadia Mono",monospace;font-size:11.5px;font-weight:600}
.w{fill:none;stroke-width:2.2;stroke-linejoin:round;stroke-linecap:round}
.cmp{fill:var(--sch-bg,#ffffff);stroke:var(--sch-ink,#1f2328);stroke-width:1.6}
.cmpl{stroke:var(--sch-ink,#1f2328);stroke-width:2}
.ms line,.ms circle{stroke:var(--sch-ink,#1f2328);stroke-width:1.8;fill:none}
.gs line{stroke:var(--sch-ink,#1f2328);stroke-width:1.8}
.fl{fill:var(--sch-bg,#ffffff);stroke-width:1.6}
.flt{font-family:Consolas,"Cascadia Mono",monospace;font-size:11.5px;font-weight:700}
"""
for k, v in COL.items():
    var = f"var(--sch-{k},{v})"
    style += f".{k}{{stroke:{var}}} .f{k}{{fill:{var}}} .t{k}{{fill:{var}}}\n"
style += ".gnd{stroke:var(--sch-ink,#212529)} .fgnd{fill:var(--sch-ink,#212529)} .tgnd{fill:var(--sch-ink,#212529)}\n"

svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
       f'role="img" aria-label="Su baskını prototipi devre şeması">\n<style>{style}</style>\n'
       f'<rect class="bg" x="0" y="0" width="{W}" height="{H}"/>\n' + "\n".join(el) + "\n</svg>\n")
with open(os.path.join(OUT, "devre_semasi.svg"), "w", encoding="utf-8") as f:
    f.write(svg)
print("devre_semasi.svg yazildi", len(svg), "bayt")
