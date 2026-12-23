/*
  Donanim testi - parcalari TEK TEK denemek icin (ana yazilimdan once yukleyin). KOMPAKT POMPASIZ surum (debi sensoru yok).
  >>> 3D BASKILI MAKET ICIN KOPYA (firmware/baskili): servolar ayri ayri ve ters yonlere sinanir (sol 0, sag 180),
      trafik isiklari hazir LED moduludur. Acilar ana yazilimla (su_baskini_baskili.ino) ayni olmalidir.
  Pinler ana yazilimla (su_baskini_dugum.ino) birebir aynidir.
  Seri monitor: 115200 baud, "Satir sonu: Yeni satir". Menu numarasini yazip Enter'a basin.
*/
#include <Arduino.h>
#include <Wire.h>
#include <ESP32Servo.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

const int PIN_TRIG = 25, PIN_ECHO = 26, PIN_FS1 = 4, PIN_FS2 = 13;
const int PIN_BTN = 35, PIN_RAIN = 36, PIN_SERVO_L = 32, PIN_SERVO_R = 33;
const int PIN_RED = 19, PIN_YEL = 18, PIN_GRN = 23, PIN_BUZ = 14;
const int BARIYER_ACIK_DERECE = 90, SOL_KAPALI_DERECE = 0, SAG_KAPALI_DERECE = 180;   // ana yazilimla ayni
const bool ISIK_AKTIF_HIGH = true;   // trafik modulu ortak ucu GND ise true

Servo sL, sR;
Adafruit_SSD1306 ekran(128, 64, &Wire, -1);

void menu() {
  Serial.println();
  Serial.println("=== DONANIM TESTI (kompakt, pompasiz) ===");
  Serial.println("1 HC-SR04: 10 olcum (mm)");
  Serial.println("2 Samandiralar + buton: 10 s canli");
  Serial.println("3 Servolar: once SOL, sonra SAG kapat-ac");
  Serial.println("4 Trafik isigi modulleri sirayla");
  Serial.println("5 Buzzer (siren) 1 s");
  Serial.println("6 OLED test yazisi + I2C tarama");
  Serial.println("7 Yagis debisi olcumu: 30 s geri sayim (dereceli kapla toplayin)");
  Serial.println("8 Yagmur sensoru ADC: 5 s (plakayi islatin)");
  Serial.print("> ");
}

float mesafe() {
  digitalWrite(PIN_TRIG, LOW); delayMicroseconds(3);
  digitalWrite(PIN_TRIG, HIGH); delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);
  unsigned long s = pulseIn(PIN_ECHO, HIGH, 30000UL);
  return s ? s * 0.1715f : NAN;
}

void setup() {
  Serial.begin(115200);
  pinMode(PIN_TRIG, OUTPUT); pinMode(PIN_ECHO, INPUT);
  pinMode(PIN_FS1, INPUT_PULLUP); pinMode(PIN_FS2, INPUT_PULLUP);
  pinMode(PIN_BTN, INPUT);
  for (int p : {PIN_RED, PIN_YEL, PIN_GRN}) { pinMode(p, OUTPUT); digitalWrite(p, ISIK_AKTIF_HIGH ? LOW : HIGH); }
  pinMode(PIN_BUZ, OUTPUT); digitalWrite(PIN_BUZ, LOW);
  analogReadResolution(12);
  sL.setPeriodHertz(50); sR.setPeriodHertz(50);
  sL.attach(PIN_SERVO_L, 500, 2400); sR.attach(PIN_SERVO_R, 500, 2400);
  sL.write(BARIYER_ACIK_DERECE); sR.write(BARIYER_ACIK_DERECE);
  Wire.begin(21, 22);
  delay(500);
  menu();
}

void loop() {
  if (!Serial.available()) return;
  char c = Serial.read();
  if (c == '\n' || c == '\r') return;
  Serial.println(c);
  switch (c) {
    case '1':
      for (int i = 0; i < 10; i++) {
        float m = mesafe();
        if (isnan(m)) Serial.println("  yanki yok (kablo? 5 V? seviye donusturucu?)");
        else Serial.printf("  %.1f mm\n", m);
        delay(200);
      }
      break;
    case '2':
      for (int i = 0; i < 20; i++) {
        Serial.printf("  FS1(GPIO4)=%s  FS2(GPIO13)=%s  BUTON(GPIO35)=%s\n",
                      digitalRead(PIN_FS1) ? "HIGH (kuru)" : "LOW (islak)",
                      digitalRead(PIN_FS2) ? "HIGH (kuru)" : "LOW (islak)",
                      digitalRead(PIN_BTN) ? "birakili" : "BASILI");
        delay(500);
      }
      Serial.println("  Not: samandirayi elle kaldirinca LOW olmali. Tersiyse samandirayi ters takin ya da FS_AKTIF_LOW=false.");
      break;
    case '3':
      Serial.printf("  SOL servo: %d -> %d -> %d derece\n", BARIYER_ACIK_DERECE, SOL_KAPALI_DERECE, BARIYER_ACIK_DERECE);
      sL.write(SOL_KAPALI_DERECE); delay(1200); sL.write(BARIYER_ACIK_DERECE); delay(1200);
      Serial.printf("  SAG servo: %d -> %d -> %d derece\n", BARIYER_ACIK_DERECE, SAG_KAPALI_DERECE, BARIYER_ACIK_DERECE);
      sR.write(SAG_KAPALI_DERECE); delay(1200); sR.write(BARIYER_ACIK_DERECE); delay(1200);
      Serial.println("  90'da iki kol da yola PARALEL (yol acik), kapaninca yolun USTUNE (one) donmeli.");
      Serial.println("  Bir kol arkaya donuyorsa o tarafin KAPALI acisini 0 <-> 180 degistirin (iki dosyada da).");
      break;
    case '4':
      for (int p : {PIN_GRN, PIN_YEL, PIN_RED}) {
        digitalWrite(p, ISIK_AKTIF_HIGH ? HIGH : LOW); delay(800); digitalWrite(p, ISIK_AKTIF_HIGH ? LOW : HIGH);
      }
      Serial.println("  yesil -> sari -> kirmizi yandi mi? Iki moduldeki ayni renk birlikte yanmali.");
      Serial.println("  Hep yaniyor, istenince sonuyorsa modul ortak anottur: ISIK_AKTIF_HIGH = false.");
      break;
    case '5':
      digitalWrite(PIN_BUZ, HIGH); delay(1000); digitalWrite(PIN_BUZ, LOW);
      Serial.println("  Ses yoksa: buzzer aktif mi, transistor bacaklari (E-B-C) dogru mu?");
      break;
    case '6': {
      int bulunan = 0;
      for (uint8_t a = 1; a < 127; a++) {
        Wire.beginTransmission(a);
        if (Wire.endTransmission() == 0) { Serial.printf("  I2C cihazi: 0x%02X\n", a); bulunan++; }
      }
      if (!bulunan) Serial.println("  I2C cihazi yok: SDA=21, SCL=22, VCC/GND sirasini kontrol edin.");
      if (ekran.begin(SSD1306_SWITCHCAPVCC, 0x3C) || ekran.begin(SSD1306_SWITCHCAPVCC, 0x3D)) {
        ekran.clearDisplay(); ekran.setTextColor(SSD1306_WHITE); ekran.setTextSize(2);
        ekran.setCursor(0, 0); ekran.println("OLED TAMAM"); ekran.setTextSize(1); ekran.println("Su Baskini Prototipi");
        ekran.display();
        Serial.println("  OLED'de 'OLED TAMAM' yaziyor olmali.");
      }
      break;
    }
    case '7':
      Serial.println("  Hortum ucunu dereceli kaba tutun. BASLA! (buzzer kisa oter)");
      digitalWrite(PIN_BUZ, HIGH); delay(150); digitalWrite(PIN_BUZ, LOW);
      for (int k = 30; k > 0; k -= 5) { Serial.printf("  %d s\n", k); delay(5000); }
      digitalWrite(PIN_BUZ, HIGH); delay(400); digitalWrite(PIN_BUZ, LOW);
      Serial.println("  DUR. Debi (L/dk) = toplanan mL x 2 / 1000. Hedef: hafif ~15 mL, orta ~70 mL, siddetli ~110 mL.");
      break;
    case '8':
      for (int i = 0; i < 10; i++) {
        Serial.printf("  YAGMUR(GPIO36)=%4d  (0-4095; islaninca dusmeli)\n", analogRead(PIN_RAIN));
        delay(500);
      }
      break;
    default:
      break;
  }
  menu();
}
