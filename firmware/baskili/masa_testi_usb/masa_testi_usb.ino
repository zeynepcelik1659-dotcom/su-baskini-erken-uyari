/*
  MASA TESTI - USB beslemeli, adaptorsuz.
  Su an TAKILI OLMAYANLAR: samandiralar (GPIO4, GPIO13), HC-SR04 + LS1 (GPIO25, GPIO26), ariza butonu (GPIO35), adaptor.
  Bu kod o pinlere HIC dokunmaz; yalnizca takili olanlari dener:
    OLED (21/22), trafik isiklari (19/18/23), siren (14), servolar (32/33), yagmur sensoru (36).

  Guc: dizustunun USB'si -> ESP32 VIN -> a10 -> GECICI KOPRU b10 -> A+ rayi.
  USB'nin akimi sinirli oldugu icin:
    - servolar acilista BAGLANMAZ (acilista iki servo birden donup ESP'yi resetlemesin),
    - servolar TEK TEK ve YAVAS (derece derece) dondurulur, is bitince birakilir (detach).
  ESP yine de yeniden baslarsa acilista "BROWNOUT" yazar: USB yetmiyor demektir.

  Pinler ve acilar ana yazilimla (su_baskini_baskili.ino) birebir aynidir.
  Seri monitor: 115200 baud, satir sonu "Yeni Satir". Menu numarasini yazip Enter'a basin.
  Calisan bir testi durdurmak icin: x yazip Enter.
*/
#include <Arduino.h>
#include <Wire.h>
#include <ESP32Servo.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>
#include <esp_system.h>

const int PIN_RAIN = 36, PIN_SERVO_L = 32, PIN_SERVO_R = 33;
const int PIN_RED = 19, PIN_YEL = 18, PIN_GRN = 23, PIN_BUZ = 14;
const int BARIYER_ACIK_DERECE = 90, SOL_KAPALI_DERECE = 0, SAG_KAPALI_DERECE = 180;   // ana yazilimla ayni
const bool ISIK_AKTIF_HIGH = true;   // trafik modulu ortak ucu GND ise true (yaygin)
const bool BUZ_AKTIF_HIGH = true;    // NPN transistorlu siren devresi: true
const int SERVO_ADIM_MS = 15;        // derece basina bekleme; buyutursen daha yavas ve daha az akim

Servo sL, sR;
int aciL = BARIYER_ACIK_DERECE, aciR = BARIYER_ACIK_DERECE;
Adafruit_SSD1306 ekran(128, 64, &Wire, -1);
bool ekranVar = false;
uint8_t ekranAdres = 0x3C;
bool sirenModu = false;              // true iken siren 500 ms acik / 500 ms kapali (ana koddaki gibi)
const char *DURUM_AD[] = {"NORMAL", "IZLEME", "YUKSEK"};

// ------------------------------------------------------------------ cikislar
void isik(bool kirmizi, bool sari, bool yesil) {
  digitalWrite(PIN_RED, kirmizi == ISIK_AKTIF_HIGH ? HIGH : LOW);
  digitalWrite(PIN_YEL, sari == ISIK_AKTIF_HIGH ? HIGH : LOW);
  digitalWrite(PIN_GRN, yesil == ISIK_AKTIF_HIGH ? HIGH : LOW);
}
void siren(bool acik) { digitalWrite(PIN_BUZ, acik == BUZ_AKTIF_HIGH ? HIGH : LOW); }
void sirenGuncelle() { if (sirenModu) siren((millis() / 500) % 2 == 0); }

// Seri monitore harf yazilirsa (x gibi) testi durdurur. Satir sonu karakterleri yok sayilir.
bool iptalVar() {
  while (Serial.available()) {
    char c = Serial.read();
    if (c != '\n' && c != '\r' && c != ' ') return true;
  }
  return false;
}
// delay() yerine: beklerken sireni gunceller, x gelirse true doner
bool bekle(unsigned long ms) {
  unsigned long t0 = millis();
  while (millis() - t0 < ms) {
    sirenGuncelle();
    if (iptalVar()) { Serial.println("  [durduruldu]"); return true; }
    delay(10);
  }
  return false;
}

// ------------------------------------------------------------------ servo: tek tek, yavas
void servoGit(Servo &s, int pin, int &aci, int hedef) {
  if (!s.attached()) {
    s.setPeriodHertz(50);
    s.attach(pin, 500, 2400);
    s.write(aci);
    delay(300);
  }
  int adim = hedef > aci ? 1 : -1;
  while (aci != hedef) {
    aci += adim;
    s.write(aci);
    sirenGuncelle();
    delay(SERVO_ADIM_MS);
  }
}
void servolariBirak() {
  if (sL.attached()) sL.detach();
  if (sR.attached()) sR.detach();
}

// ------------------------------------------------------------------ OLED
bool i2cVar(uint8_t a) { Wire.beginTransmission(a); return Wire.endTransmission() == 0; }
bool ekranBul() {
  if (i2cVar(0x3C)) ekranAdres = 0x3C;
  else if (i2cVar(0x3D)) ekranAdres = 0x3D;
  else { ekranVar = false; return false; }
  ekranVar = ekran.begin(SSD1306_SWITCHCAPVCC, ekranAdres);
  return ekranVar;
}
void ekranYaz(const char *baslik, const char *s1 = "", const char *s2 = "") {
  if (!ekranVar) return;
  ekran.clearDisplay();
  ekran.setTextColor(SSD1306_WHITE);
  ekran.setTextSize(1); ekran.setCursor(0, 0); ekran.print("MASA TESTI (USB)");
  ekran.drawLine(0, 10, 127, 10, SSD1306_WHITE);
  ekran.setTextSize(2); ekran.setCursor(0, 16); ekran.print(baslik);
  ekran.setTextSize(1);
  ekran.setCursor(0, 42); ekran.print(s1);
  ekran.setCursor(0, 54); ekran.print(s2);
  ekran.display();
}

// ------------------------------------------------------------------ testler
void testOled() {
  Serial.println("  I2C taramasi (SDA=21, SCL=22):");
  int n = 0;
  for (uint8_t a = 1; a < 127; a++) {
    if (i2cVar(a)) { Serial.printf("    cihaz: 0x%02X\n", a); n++; }
  }
  if (!n) {
    ekranVar = false;
    Serial.println("    cihaz yok. OLED kablolari: GND -> D21 G, VCC -> D21 V, SDA -> D21 S, SCL -> D22 S.");
    return;
  }
  if (ekranBul()) {
    ekran.clearDisplay(); ekran.setTextColor(SSD1306_WHITE);
    ekran.setTextSize(2); ekran.setCursor(0, 0); ekran.print("OLED TAMAM");
    ekran.setTextSize(1); ekran.setCursor(0, 20); ekran.print("Su Baskini Prototipi");
    ekran.drawRect(0, 36, 128, 28, SSD1306_WHITE);
    ekran.setCursor(8, 46); ekran.print("cerceve tam mi?");
    ekran.display();
    Serial.printf("  OLED 0x%02X: ekranda 'OLED TAMAM' ve altta dort kenari tam bir cerceve gorunmeli.\n", ekranAdres);
  } else {
    Serial.println("  0x3C / 0x3D yok: bulunan cihaz OLED degil.");
  }
}

bool testIsik() {
  const char *ad[] = {"YESIL (GPIO23)", "SARI (GPIO18)", "KIRMIZI (GPIO19)"};
  for (int i = 0; i < 3; i++) {
    Serial.printf("  %s yaniyor\n", ad[i]);
    ekranYaz("ISIKLAR", ad[i], "iki modulde birden");
    isik(i == 2, i == 1, i == 0);
    if (bekle(1200)) { isik(false, false, false); return true; }
  }
  Serial.println("  ucu birden yaniyor");
  ekranYaz("ISIKLAR", "ucu birden", "");
  isik(true, true, true);
  bool dur = bekle(1200);
  isik(false, false, false);
  if (dur) return true;
  Serial.println("  Iki moduldeki ayni renk BIRLIKTE yanmali.");
  Serial.println("  Bir renk hic yanmiyorsa: o rengin KL2/KL3 vidasi ve K17 jumper'i (j3->D19, j5->D18, j8->D23).");
  Serial.println("  Isiklar hep yanik, istenince sonuyorsa modul ortak anottur: ISIK_AKTIF_HIGH = false (iki dosyada da).");
  return false;
}

bool testSiren() {
  ekranYaz("SIREN", "3 kisa + 1 uzun", "");
  Serial.println("  3 kisa bip, sonra 1 s uzun.");
  bool dur = false;
  for (int i = 0; i < 3 && !dur; i++) {
    siren(true);  dur = bekle(150);
    siren(false); if (!dur) dur = bekle(250);
  }
  if (!dur) { siren(true); dur = bekle(1000); }
  siren(false);
  if (dur) return true;
  Serial.println("  Ses yoksa: R5 b13-b16, Q3 d15/d16/d17 (duz yuz ortaya, E-B-C), a15 -> A-, buzzer + g23 / - g20,");
  Serial.println("  e17 -> j20, j23 -> J+, a13 -> D14 S. Raylarda 5 V var mi (gecici kopru takili mi)?");
  return false;
}

// Buzzer teshisi: aktif (HIGH ile / LOW ile oten) mi, pasif (ton isteyen) mi?
void testBuzzer() {
  Serial.println("  Buzzer teshisi: 4 adim, her biri 3 s. Hangi adimda ses geldigini not edin.");
  bool dur = false;
  Serial.println("  [1/4] GPIO14 = HIGH (3,3 V)   -> 'HIGH ile oten' AKTIF buzzer burada oter");
  ekranYaz("BUZZER 1/4", "pin HIGH (3,3 V)", "aktif-yuksek");
  digitalWrite(PIN_BUZ, HIGH); dur = bekle(3000);
  if (!dur) {
    Serial.println("  [2/4] GPIO14 = LOW (0 V)      -> 'LOW ile oten' AKTIF modul burada oter");
    ekranYaz("BUZZER 2/4", "pin LOW (0 V)", "aktif-dusuk");
    digitalWrite(PIN_BUZ, LOW); dur = bekle(3000);
  }
  if (!dur) {
    Serial.println("  [3/4] GPIO14 = 2000 Hz ton    -> PASIF buzzer burada oter");
    ekranYaz("BUZZER 3/4", "2000 Hz ton", "pasif");
    tone(PIN_BUZ, 2000); dur = bekle(3000);
    noTone(PIN_BUZ); delay(60);
  }
  if (!dur) {
    Serial.println("  [4/4] GPIO14 = 4000 Hz ton    -> PASIF buzzer burada daha tiz oter");
    ekranYaz("BUZZER 4/4", "4000 Hz ton", "pasif");
    tone(PIN_BUZ, 4000); dur = bekle(3000);
    noTone(PIN_BUZ); delay(60);
  }
  pinMode(PIN_BUZ, OUTPUT); siren(false);
  ekranYaz("BUZZER", "teshis bitti", "");
  Serial.println("  Sonuc:  1'de ses -> kod dogru, BUZ_AKTIF_HIGH = true kalir.");
  Serial.println("          2'de ses -> BUZ_AKTIF_HIGH = false yapin.");
  Serial.println("          3 / 4'te ses -> PASIF buzzer: ses icin kodun ton uretmesi gerekir.");
  Serial.println("          hic ses yok -> VCC / GND / I-O pinlerini ve kablolari kontrol edin; VCC'yi 5 V'ta deneyin.");
}

void testServo(bool sol) {
  Servo &s = sol ? sL : sR;
  int pin = sol ? PIN_SERVO_L : PIN_SERVO_R;
  int &aci = sol ? aciL : aciR;
  int kapali = sol ? SOL_KAPALI_DERECE : SAG_KAPALI_DERECE;
  servolariBirak();   // oteki servo akim cekmesin
  Serial.printf("  %s servo (GPIO%d): %d -> %d -> %d derece, yavas\n", sol ? "SOL" : "SAG", pin,
                BARIYER_ACIK_DERECE, kapali, BARIYER_ACIK_DERECE);
  ekranYaz(sol ? "SOL SERVO" : "SAG SERVO", sol ? "90 -> 0 -> 90" : "90 -> 180 -> 90", "yavas donuyor");
  servoGit(s, pin, aci, BARIYER_ACIK_DERECE);
  bekle(400);
  servoGit(s, pin, aci, kapali);
  bekle(700);
  servoGit(s, pin, aci, BARIYER_ACIK_DERECE);
  bekle(300);
  s.detach();
  Serial.println("  Kipirdamadiysa: fis yonu (kahverengi c21 / c26 = GND), a23 -> D32 S, a28 -> D33 S, gecici kopru.");
  Serial.println("  ESP yeniden basladiysa (acilista BROWNOUT yazar): USB yetmiyor. USB 3.0 / USB-C portu ve kisa kablo deneyin.");
}

bool testYagmur(int saniye) {
  Serial.printf("  %d s canli. Plakaya islak parmakla dokunun ya da birkac damla su damlatin.\n", saniye);
  for (int i = 0; i < saniye * 2; i++) {
    int v = analogRead(PIN_RAIN);
    int dolu = map(4095 - v, 0, 4095, 0, 20);
    char cubuk[21];
    for (int k = 0; k < 20; k++) cubuk[k] = k < dolu ? '#' : '.';
    cubuk[20] = 0;
    const char *d = v > 3500 ? "kuru" : (v > 2000 ? "nemli" : "ISLAK");
    Serial.printf("  YAGMUR(GPIO36)=%4d  [%s]  %s\n", v, cubuk, d);
    if (ekranVar) {
      ekran.clearDisplay(); ekran.setTextColor(SSD1306_WHITE);
      ekran.setTextSize(1); ekran.setCursor(0, 0); ekran.print("YAGMUR (GPIO36)");
      ekran.setTextSize(2); ekran.setCursor(0, 14); ekran.printf("%4d", v);
      ekran.drawRect(0, 36, 128, 10, SSD1306_WHITE);
      ekran.fillRect(1, 37, (4095 - v) * 126 / 4095, 8, SSD1306_WHITE);
      ekran.setTextSize(1); ekran.setCursor(0, 54); ekran.print(d);
      ekran.display();
    }
    if (bekle(500)) return true;
  }
  Serial.println("  Kuruyken ~4000 civari, islaninca belirgin dusmeli (degerler yaklasik).");
  Serial.println("  Hic degismiyorsa: AO -> VP S, VCC -> VP V, GND -> VP G; plakanin 2 teli LM393'te.");
  return false;
}

// Sensorsuz gosteri: yapay derinlikle ana koddaki gibi isik / siren / bariyer
void gosteriEkran(float d, int durum, bool kapali) {
  if (!ekranVar) return;
  ekran.clearDisplay(); ekran.setTextColor(SSD1306_WHITE);
  ekran.setTextSize(1); ekran.setCursor(0, 0); ekran.print("ALT GECIT 1  GOSTERI");
  ekran.setTextSize(2); ekran.setCursor(0, 14); ekran.printf("%.0f mm", d);
  ekran.setTextSize(1);
  ekran.setCursor(0, 36); ekran.print("Durum: "); ekran.print(DURUM_AD[durum]);
  ekran.setCursor(0, 46); ekran.print(kapali ? "YOL KAPALI" : "Yol acik");
  ekran.setCursor(0, 56); ekran.print("sensor yok: yapay su");
  ekran.display();
}
void bariyer(bool kapat) {
  if (kapat) {   // USB icin SIRAYLA (ana kodda ikisi birlikte doner)
    Serial.println("  bariyer kapaniyor: once SOL, sonra SAG");
    servoGit(sL, PIN_SERVO_L, aciL, SOL_KAPALI_DERECE);
    servoGit(sR, PIN_SERVO_R, aciR, SAG_KAPALI_DERECE);
  } else {
    Serial.println("  bariyer aciliyor: once SAG, sonra SOL");
    servoGit(sR, PIN_SERVO_R, aciR, BARIYER_ACIK_DERECE);
    servoGit(sL, PIN_SERVO_L, aciL, BARIYER_ACIK_DERECE);
  }
}
void gosteri() {
  Serial.println("  Sensorsuz gosteri: derinlik yapay olarak 0 -> 36 mm cikar, 4 s bekler, sonra iner.");
  Serial.println("  Esikler ana koddaki gibi: 15 mm IZLEME, 30 mm YUKSEK; iniste 26 mm ve 11 mm.");
  Serial.println("  (Ana koddaki hiz / ETA kurali ve 10 s inis beklemesi burada yok; bu bir isik-siren-bariyer gosterisi.)");
  float d = 0;
  int durum = 0;
  bool kapali = false, iniyor = false, dur = false;
  unsigned long tepe = 0;
  int sayac = 0;
  isik(false, false, true);
  while (!dur) {
    if (!iniyor) {
      d += 1.0;
      if (d >= 36) { d = 36; if (!tepe) tepe = millis(); if (millis() - tepe >= 4000) iniyor = true; }
    } else {
      d -= 1.0;
      if (d < 0) d = 0;
    }
    int yeni = durum;
    int hedef = d >= 30 ? 2 : (d >= 15 ? 1 : 0);
    if (hedef > durum) yeni = hedef;
    else if (durum == 2 && d < 26) yeni = 1;
    else if (durum == 1 && d < 11) yeni = 0;
    if (yeni != durum) {
      durum = yeni;
      Serial.printf("  >> DURUM: %s  (derinlik %.0f mm)\n", DURUM_AD[durum], d);
      isik(durum == 2, durum == 1, durum == 0);
      gosteriEkran(d, durum, kapali);
      if (durum == 2 && !kapali) { sirenModu = true; bariyer(true); kapali = true; }
      if (durum < 2 && kapali) { sirenModu = false; siren(false); bariyer(false); kapali = false; }
    }
    if (++sayac % 2 == 0)
      Serial.printf("  derinlik=%4.1f mm  durum=%s  bariyer=%s\n", d, DURUM_AD[durum], kapali ? "kapali" : "acik");
    gosteriEkran(d, durum, kapali);
    if (iniyor && d <= 0 && durum == 0) break;
    dur = bekle(500);
  }
  sirenModu = false; siren(false);
  if (kapali) bariyer(false);
  servolariBirak();
  isik(false, false, false);
  ekranYaz("BITTI", "gosteri tamam", "");
  Serial.println(dur ? "  Gosteri durduruldu, bariyer acildi." : "  Gosteri bitti.");
}

void hepsiniKapat() {
  sirenModu = false; siren(false);
  isik(false, false, false);
  servolariBirak();
  ekranYaz("HAZIR", "her sey kapali", "menuden secin");
  Serial.println("  Isiklar ve siren kapandi, servolar birakildi.");
}

void hepsi() {
  Serial.println("  --- 1/6 OLED ---");               testOled();
  Serial.println("  --- 2/6 Trafik isiklari ---");    if (testIsik()) return;
  Serial.println("  --- 3/6 Siren ---");              if (testSiren()) return;
  Serial.println("  --- 4/6 SOL servo ---");          testServo(true);
  if (bekle(800)) return;
  Serial.println("  --- 5/6 SAG servo ---");          testServo(false);
  Serial.println("  --- 6/6 Yagmur sensoru (5 s) ---"); if (testYagmur(5)) return;
  ekranYaz("HEPSI", "1-6 bitti", "");
  Serial.println("  Hepsi bitti.");
}

// ------------------------------------------------------------------ menu
const char *nedenAd(esp_reset_reason_t n) {
  switch (n) {
    case ESP_RST_POWERON:   return "guc verildi / EN dugmesi";
    case ESP_RST_SW:        return "yazilim";
    case ESP_RST_PANIC:     return "program hatasi (panic)";
    case ESP_RST_INT_WDT:
    case ESP_RST_TASK_WDT:
    case ESP_RST_WDT:       return "watchdog";
    case ESP_RST_BROWNOUT:  return "BROWNOUT: gerilim coktu";
    case ESP_RST_DEEPSLEEP: return "derin uyku";
    default:                return "diger";
  }
}

void menu() {
  Serial.println();
  Serial.println("=== MASA TESTI (USB besleme; samandira, HC-SR04, buton YOK) ===");
  Serial.println("1 OLED: I2C tarama + test yazisi");
  Serial.println("2 Trafik isiklari: yesil -> sari -> kirmizi -> ucu birden");
  Serial.println("3 Siren: 3 kisa + 1 uzun");
  Serial.println("4 SOL servo (GPIO32): 90 -> 0 -> 90, yavas");
  Serial.println("5 SAG servo (GPIO33): 90 -> 180 -> 90, yavas");
  Serial.println("6 Yagmur sensoru: 15 s canli (plakayi islatin)");
  Serial.println("7 Sensorsuz gosteri: su yukselir -> IZLEME -> YUKSEK -> iner");
  Serial.println("8 Hepsi sirayla (1-6)");
  Serial.println("9 Buzzer teshisi: aktif mi pasif mi? (4 adim)");
  Serial.println("0 Hepsini kapat");
  Serial.println("Calisan testi durdurmak icin: x + Enter");
  Serial.print("> ");
}

void setup() {
  pinMode(PIN_BUZ, OUTPUT); siren(false);     // GPIO14 acilista bir an cizirdayabilir; hemen sustur
  for (int p : {PIN_RED, PIN_YEL, PIN_GRN}) pinMode(p, OUTPUT);
  isik(false, false, false);
  Serial.begin(115200);
  analogReadResolution(12);
  Wire.begin(21, 22);
  delay(400);
  esp_reset_reason_t neden = esp_reset_reason();
  Serial.println();
  Serial.printf("=== MASA TESTI basladi - acilis nedeni: %s ===\n", nedenAd(neden));
  if (neden == ESP_RST_BROWNOUT) {
    Serial.println("!!! ESP onceki calismada BROWNOUT ile kapandi: USB'nin akimi yetmedi.");
    Serial.println("!!! Servolari tek tek deneyin, USB 3.0 / USB-C portu ve kisa kablo kullanin.");
  }
  if (ekranBul()) {
    ekranYaz(neden == ESP_RST_BROWNOUT ? "BROWNOUT!" : "HAZIR", "Seri: 115200 baud", "menuden 1-8 secin");
    Serial.printf("  OLED bulundu (0x%02X).\n", ekranAdres);
  } else {
    Serial.println("  OLED bulunamadi; diger testler yine calisir (1 ile tarayin).");
  }
  menu();
}

void loop() {
  sirenGuncelle();
  if (!Serial.available()) return;
  char c = Serial.read();
  if (c == '\n' || c == '\r' || c == ' ') return;
  Serial.println(c);
  switch (c) {
    case '1': testOled(); break;
    case '2': testIsik(); break;
    case '3': testSiren(); break;
    case '4': testServo(true); break;
    case '5': testServo(false); break;
    case '6': testYagmur(15); break;
    case '7': gosteri(); break;
    case '8': hepsi(); break;
    case '9': testBuzzer(); break;
    case '0': hepsiniKapat(); break;
    default: Serial.println("  Bilinmeyen secim (1-9 ya da 0)."); break;
  }
  menu();
}
