/*
  Su Baskini Erken Uyari Sistemi - Alt Gecit Saha Dugumu (ESP32) · KOMPAKT POMPASIZ (yercekimli) surum
  >>> 3D BASKILI MAKET ICIN KOPYA (firmware/baskili). Ozgun dosyadan (su_baskini_dugum.ino) farklari:
      1) Bariyer servolari ters yonlere doner: baskili bariyer kutusu servoyu mili yukari tutar, kollar birbirine
         bakar (sol kol saga, sag kol sola). Ayni aci iki kola verilirse biri yolun ustune, digeri arkaya doner.
         Bu yuzden sol ve sag icin ayri "kapali" acisi var (SOL_KAPALI_DERECE, SAG_KAPALI_DERECE).
      2) Trafik isiklari hazir LED MODULU (GND, R, Y, G; direncler modulun uzerinde). Ortak uclu modul GND yerine
         VCC ise (ortak anot) ISIK_AKTIF_HIGH = false yapin.
      Karar mantigi, pinler, komutlar ve JSON telemetri ozgun dosyayla birebir aynidir (sunucu degismeden calisir).
  ----------------------------------------------------------------------------------------------
  Kart   : ESP32 DevKit (ESP32-WROOM-32, 30 veya 38 pin).
  Cekirdek: Arduino-ESP32 3.x (2.x ile de derlenir)
  Kutuphaneler (Arduino IDE > Kutuphane Yoneticisi):
     ESP32Servo (Kevin Harrington), Adafruit SSD1306, Adafruit GFX Library
     MQTT acilacaksa ayrica: PubSubClient (Nick O'Leary)

  Su devresi pompasizdir: yagis, 0,5 L'lik Mariotte sisesinden akvaryum hava ayar muslugu ile akar; alt gecit
  tabandaki 4 mm ekten yercekimiyle (kapasitesi muslukla sinirlanmis) toplama kabina bosalir. Kart suyu yonetmez;
  olcer, karar verir ve trafigi yonetir. Yagmur sensoru yagisin basladigini gosterir (karar icin kullanilmaz).
  Kompakt makette H0 (sensor yuzu -> kuru yol) ~ 90 mm; 15 mm su ~ 0,11 L, 30 mm su ~ 0,29 L.

  Ne yapar?
   - Ultrasonik sensor + 2 samandira (+ sunucudan gelen kamera olcumu) ile su derinligini izler
   - Son 10 saniyenin egiminden yukselme hizini, buradan kritik seviyeye kalan sureyi (ETA) hesaplar
   - Sensorleri birbirleriyle karsilastirip tutarsizligi (ariza) fark eder
   - Bariyerleri, trafik isiklarini, sireni ve OLED levhayi KARTIN UZERINDE yonetir
     (Wi-Fi ya da sunucu koparsa guvenlik karari yine verilir)
   - Saniyede bir JSON telemetri yollar: seri port (USB) ve istege bagli MQTT

  Seri port / MQTT komutlari (satir sonu \n):
     KAM 23.5          kameranin olctugu derinlik (mm); sunucu yollar, 3 s icinde yenilenmezse yok sayilir
     ARIZA 0..3        0 yok, 1 ultrasonik donmus, 2 ultrasonik 20 mm eksik okuyor, 3 ultrasonik kopuk
     MOD OTO | MANUEL
     BARIYER 0|1       (yalniz MANUEL) 1 = kapat
     H0 90             sensor ile kuru yol yuzeyi arasindaki mesafe (mm) - kalibrasyon
*/
#include <Arduino.h>
#include <Wire.h>
#include <ESP32Servo.h>
#include <Adafruit_GFX.h>
#include <Adafruit_SSD1306.h>

#define WOKWI_SIM 0   // Wokwi simulasyonunda 1 (sensor yuksekligi 10 cm kabul edilir)
#define USE_MQTT 0    // Wi-Fi + MQTT icin 1 yapin ve asagidaki ayarlari doldurun

#if USE_MQTT
#include <WiFi.h>
#include <PubSubClient.h>
const char* WIFI_SSID = "AG_ADI";
const char* WIFI_SIFRE = "AG_SIFRESI";
const char* MQTT_SUNUCU = "192.168.1.10";   // Mosquitto calisan dizustu bilgisayarin IP adresi
const uint16_t MQTT_PORT = 1883;
WiFiClient wifiIstemci;
PubSubClient mqtt(wifiIstemci);
unsigned long sonMqttDeneme = 0;
#endif

// ------------------------------------------------------------------ PINLER
// Not: 0, 2, 5, 12, 15 acilis (strapping) pinleri -> kullanilmadi.
//      34-39 yalniz giris, dahili pull-up YOK. 39 (VN) Wi-Fi acikken kisa dusuk darbeler uretebildigi icin bos.
const int PIN_TRIG = 25;          // HC-SR04 TRIG  (seviye donusturucu kanal 3 uzerinden)
const int PIN_ECHO = 26;          // HC-SR04 ECHO  (5 V -> 3,3 V seviye donusturucu kanal 1)
const int PIN_FS1 = 4;            // samandira 1 (uyari, 15 mm)  - INPUT_PULLUP, diger ucu GND
const int PIN_FS2 = 13;           // samandira 2 (kritik, 30 mm) - INPUT_PULLUP, diger ucu GND
const int PIN_BTN = 35;           // ariza senaryosu butonu (harici 10k pull-up -> 3V3)
const int PIN_RAIN = 36;          // yagmur sensoru AO (VP, ADC1) - yagmur basliginin altinda
const int PIN_SERVO_L = 32, PIN_SERVO_R = 33;   // bariyer servolari
const int PIN_RED = 19, PIN_YEL = 18, PIN_GRN = 23;  // iki trafik isigi MODULU paralel (modul pinleri: GND, R, Y, G)
const int PIN_BUZ = 14;           // 5 V aktif buzzer, NPN transistor (2N2222A) uzerinden
// I2C OLED: SDA 21, SCL 22. Bos pinler: 16, 17, 27, 34 (ileride ek sensor icin)

// ------------------------------------------------------------------ AYARLAR
#if WOKWI_SIM
float H0_MM = 100.0;              // Wokwi HC-SR04 mesafe ayari 10 cm = kuru yol
#else
float H0_MM = 90.0;               // 3D modeldeki deger; KALIBRASYONDA OLCUN: sensor yuzu -> kuru yol yuzeyi
#endif
const float UYARI_MM = 15.0, KRITIK_MM = 30.0, HIST_MM = 4.0;
const float ETA_KAPAT_S = 20.0;   // uyari seviyesindeyken kritik seviyeye tahmini sure bundan kisaysa yolu kapat
const float HIZ_IZLEME = 0.5;     // mm/s: bundan hizli yukselis -> IZLEME
const unsigned long INDIRME_BEKLE_MS = 10000;   // risk dusurmeden once kesintisiz iyilesme suresi
const bool FS_AKTIF_LOW = true;   // samandira suya kalkinca kontak kapanir -> LOW (NO tip). NC tipte false yapin
// Bariyer: kol yatay duzlemde doner. 90 derecede iki kol da yola PARALEL (yol acik).
// Kapaninca sol kol 0'a, sag kol 180'e gider; ikisi de yolun ustune (one) doner.
// Bir kol arkaya donuyorsa O TARAFIN degerini 0 <-> 180 degistirin. Kol tam dik/paralel degilse 5'er derece oynatin.
const int BARIYER_ACIK_DERECE = 90;
const int SOL_KAPALI_DERECE = 0, SAG_KAPALI_DERECE = 180;
const bool ISIK_AKTIF_HIGH = true;   // trafik modulu: ortak uc GND ise true (yaygin). Ortak uc VCC ise false
const bool BUZ_AKTIF_HIGH = true; // NPN transistorlu devre: true. "Dusuk seviye tetiklemeli" hazir modul: false

Adafruit_SSD1306 ekran(128, 64, &Wire, -1);
bool ekranVar = false;
Servo servoL, servoR;

enum Durum { NORMAL = 0, IZLEME = 1, YUKSEK = 2 };
const char* DURUM_AD[] = {"NORMAL", "IZLEME", "YUKSEK"};
enum Ariza { ARIZA_YOK = 0, US_DONMUS = 1, US_KAYMA = 2, US_KOPUK = 3 };
const char* ARIZA_AD[] = {"YOK", "US_DONMUS", "US_KAYMA", "US_KOPUK"};

Durum durum = NORMAL;
Ariza ariza = ARIZA_YOK;
bool manuel = false, manuelBariyer = false;
float kameraMm = NAN;
unsigned long kameraZaman = 0;

const int N_GECMIS = 20;          // 20 ornek x 0,5 s = 10 s pencere
float gecmisD[N_GECMIS], gecmisT[N_GECMIS];
int gecmisSay = 0, gecmisIdx = 0;

float sonUsMm = NAN, donmusUsMm = NAN;
unsigned long iyilesmeBaslangic = 0, sonOrnek = 0, sonTelemetri = 0, sonEkran = 0;
bool btnOnceki = true;

// ------------------------------------------------------------------ OLCUM
float ultrasonikTekMm() {
  digitalWrite(PIN_TRIG, LOW);
  delayMicroseconds(3);
  digitalWrite(PIN_TRIG, HIGH);
  delayMicroseconds(10);
  digitalWrite(PIN_TRIG, LOW);
  unsigned long sure = pulseIn(PIN_ECHO, HIGH, 30000UL);   // 30 ms ~ 5 m
  if (sure == 0) return NAN;
  return sure * 0.1715f;          // ses hizi 343 m/s; gidis-donus / 2 -> mm
}

float ultrasonikMedyanMm() {      // 5 olcumun medyani: tek tuk yanlis yankiyi eler
  float v[5];
  int n = 0;
  for (int i = 0; i < 5; i++) {
    float m = ultrasonikTekMm();
    if (!isnan(m) && m > 20 && m < 4000) v[n++] = m;
    delay(8);
  }
  if (n < 3) return NAN;
  for (int i = 1; i < n; i++) {
    float k = v[i];
    int j = i - 1;
    while (j >= 0 && v[j] > k) { v[j + 1] = v[j]; j--; }
    v[j + 1] = k;
  }
  return v[n / 2];
}

bool samandira(int pin) {
  bool seviye = digitalRead(pin);
  return FS_AKTIF_LOW ? !seviye : seviye;
}

float yukselmeHizi() {            // en kucuk kareler egimi (mm/s)
  if (gecmisSay < 6) return 0;
  float st = 0, sd = 0, stt = 0, std_ = 0;
  for (int i = 0; i < gecmisSay; i++) { st += gecmisT[i]; sd += gecmisD[i]; }
  float mt = st / gecmisSay, md = sd / gecmisSay;
  for (int i = 0; i < gecmisSay; i++) {
    float dt = gecmisT[i] - mt;
    stt += dt * dt;
    std_ += dt * (gecmisD[i] - md);
  }
  return stt > 0 ? std_ / stt : 0;
}

void yaz(char* buf, size_t n, float v, int ondalik) {
  if (isnan(v) || isinf(v)) snprintf(buf, n, "null");
  else snprintf(buf, n, "%.*f", ondalik, v);
}

// ------------------------------------------------------------------ CIKISLAR
void isiklar(bool k, bool s, bool y) {
  digitalWrite(PIN_RED, k == ISIK_AKTIF_HIGH ? HIGH : LOW);
  digitalWrite(PIN_YEL, s == ISIK_AKTIF_HIGH ? HIGH : LOW);
  digitalWrite(PIN_GRN, y == ISIK_AKTIF_HIGH ? HIGH : LOW);
}

int sonBariyer = -1;
void bariyer(bool kapali) {
  int hedef = kapali ? 1 : 0;
  if (hedef != sonBariyer) {      // ayni aciyi tekrar yazmamak servoyu titretmez
    servoL.write(kapali ? SOL_KAPALI_DERECE : BARIYER_ACIK_DERECE);
    servoR.write(kapali ? SAG_KAPALI_DERECE : BARIYER_ACIK_DERECE);
    sonBariyer = hedef;
  }
}

// ------------------------------------------------------------------ KOMUTLAR
void komutIsle(String s) {
  s.trim();
  int bosluk = s.indexOf(' ');
  String k = bosluk > 0 ? s.substring(0, bosluk) : s;
  String a = bosluk > 0 ? s.substring(bosluk + 1) : "";
  k.toUpperCase();
  a.trim();
  if (k == "KAM") { kameraMm = a.toFloat(); kameraZaman = millis(); }
  else if (k == "ARIZA") { ariza = (Ariza)constrain(a.toInt(), 0, 3); donmusUsMm = sonUsMm; }
  else if (k == "MOD") { a.toUpperCase(); manuel = (a == "MANUEL"); }
  else if (k == "BARIYER") { manuelBariyer = (a.toInt() == 1); }
  else if (k == "H0") { float h = a.toFloat(); if (h > 30 && h < 4000) H0_MM = h; }
}

#if USE_MQTT
void mqttGeldi(char* konu, byte* veri, unsigned int uzunluk) {
  String s;
  for (unsigned int i = 0; i < uzunluk; i++) s += (char)veri[i];
  komutIsle(s);
}

void mqttBaglan() {
  if (WiFi.status() != WL_CONNECTED || mqtt.connected()) return;
  if (millis() - sonMqttDeneme < 5000) return;     // 5 s'de bir dene, donguyu kilitleme
  sonMqttDeneme = millis();
  if (mqtt.connect("altgecit1")) mqtt.subscribe("subaskini/altgecit1/komut");
}
#endif

// ------------------------------------------------------------------ KURULUM
void setup() {
  Serial.begin(115200);
  pinMode(PIN_TRIG, OUTPUT);
  pinMode(PIN_ECHO, INPUT);
  pinMode(PIN_FS1, INPUT_PULLUP);
  pinMode(PIN_FS2, INPUT_PULLUP);
  pinMode(PIN_BTN, INPUT);        // GPIO35: dahili pull-up yok, harici 10k sart
  pinMode(PIN_RED, OUTPUT);
  pinMode(PIN_YEL, OUTPUT);
  pinMode(PIN_GRN, OUTPUT);
  pinMode(PIN_BUZ, OUTPUT);
  digitalWrite(PIN_BUZ, BUZ_AKTIF_HIGH ? LOW : HIGH);   // siren kapali baslar
  analogReadResolution(12);

  servoL.setPeriodHertz(50);
  servoR.setPeriodHertz(50);
  servoL.attach(PIN_SERVO_L, 500, 2400);
  servoR.attach(PIN_SERVO_R, 500, 2400);
  bariyer(false);
  isiklar(false, false, true);

  Wire.begin(21, 22);
  ekranVar = ekran.begin(SSD1306_SWITCHCAPVCC, 0x3C);   // bazi moduller 0x3D
  if (ekranVar) { ekran.clearDisplay(); ekran.display(); }

#if USE_MQTT
  WiFi.mode(WIFI_STA);
  WiFi.begin(WIFI_SSID, WIFI_SIFRE);
  mqtt.setServer(MQTT_SUNUCU, MQTT_PORT);
  mqtt.setCallback(mqttGeldi);
  mqtt.setBufferSize(512);        // varsayilan 256 bayt telemetri JSON'u icin yetmez
#endif
  Serial.println("{\"olay\":\"basladi\",\"id\":\"altgecit1\"}");
}

// ------------------------------------------------------------------ DONGU
void loop() {
  unsigned long simdi = millis();

  static String satir;
  while (Serial.available()) {
    char c = Serial.read();
    if (c == '\n') { komutIsle(satir); satir = ""; }
    else if (c != '\r' && satir.length() < 64) satir += c;
  }
#if USE_MQTT
  mqttBaglan();
  mqtt.loop();
#endif

  // ariza senaryosu butonu: her basista sonraki ariza (YOK -> DONMUS -> KAYMA -> KOPUK -> YOK)
  bool btn = digitalRead(PIN_BTN);
  if (btnOnceki && !btn) { ariza = (Ariza)((ariza + 1) % 4); donmusUsMm = sonUsMm; }
  btnOnceki = btn;

  if (simdi - sonOrnek < 500) return;
  sonOrnek = simdi;

  // ---- olcumler
  float usMesafe = ultrasonikMedyanMm();
  float usMm = isnan(usMesafe) ? NAN : max(0.0f, H0_MM - usMesafe);
  if (!isnan(usMm)) sonUsMm = usMm;
  if (ariza == US_DONMUS) usMm = donmusUsMm;                                   // deney: donmus sensor
  else if (ariza == US_KAYMA && !isnan(usMm)) usMm = max(0.0f, usMm - 20.0f);  // deney: kaymis sensor
  else if (ariza == US_KOPUK) usMm = NAN;                                      // deney: kopuk kablo
  // tek tuk kayip olcum (kopuk yanki) normaldir: son gecerli degeri en fazla 1 s kullan,
  // 3 ardisik kayipta (1,5 s) ultrasonik supheli sayilir
  static int usKayip = 0;
  static float usSonGecerli = NAN;
  if (isnan(usMm)) { if (++usKayip < 3) usMm = usSonGecerli; }
  else { usKayip = 0; usSonGecerli = usMm; }

  bool fs1 = samandira(PIN_FS1), fs2 = samandira(PIN_FS2);
  bool kameraTaze = !isnan(kameraMm) && (simdi - kameraZaman < 3000);

  // ---- tutarlilik kontrolu: bagimsiz sensorler birbirini denetler
  bool usSupheli = isnan(usMm);
  if (!usSupheli && fs2 && usMm < KRITIK_MM - 8) usSupheli = true;    // kritik samandira kalkik ama ultrasonik dusuk
  if (!usSupheli && fs1 && usMm < UYARI_MM - 8) usSupheli = true;     // uyari samandirasi kalkik ama ultrasonik cok dusuk
  if (!usSupheli && !fs1 && usMm > UYARI_MM + 12) usSupheli = true;   // ultrasonik yuksek ama samandira kuru
  if (!usSupheli && kameraTaze && fabs(usMm - kameraMm) > 12) usSupheli = true;

  // ---- guvenlik oncelikli birlestirme: guvenilir kaynaklarin EN KOTUSU (en derini) esas alinir
  float derinlik = fs2 ? KRITIK_MM : (fs1 ? UYARI_MM : 0);
  if (!usSupheli) derinlik = max(derinlik, usMm);
  if (kameraTaze) derinlik = max(derinlik, kameraMm);

  gecmisD[gecmisIdx] = derinlik;
  gecmisT[gecmisIdx] = simdi / 1000.0f;
  gecmisIdx = (gecmisIdx + 1) % N_GECMIS;
  if (gecmisSay < N_GECMIS) gecmisSay++;
  float hiz = yukselmeHizi();
  float eta = (hiz > 0.05f && derinlik < KRITIK_MM) ? (KRITIK_MM - derinlik) / hiz : NAN;

  // ---- risk durumu: yukselirken aninda, duserken 10 s kesintisiz iyilesmeden sonra
  Durum hedef = NORMAL;
  if (derinlik >= KRITIK_MM || fs2 || (!isnan(eta) && eta < ETA_KAPAT_S && derinlik >= UYARI_MM)) hedef = YUKSEK;
  else if (derinlik >= UYARI_MM || fs1 || hiz > HIZ_IZLEME || usSupheli) hedef = IZLEME;

  if (hedef > durum) { durum = hedef; iyilesmeBaslangic = 0; }
  else if (hedef < durum) {
    float esik = (durum == YUKSEK) ? KRITIK_MM - HIST_MM : UYARI_MM - HIST_MM;
    if (derinlik < esik && hiz <= 0.05f) {      // su hala yukseliyorsa yol yeniden acilmaz
      if (iyilesmeBaslangic == 0) iyilesmeBaslangic = simdi;
      if (simdi - iyilesmeBaslangic > INDIRME_BEKLE_MS) { durum = (Durum)(durum - 1); iyilesmeBaslangic = 0; }
    } else iyilesmeBaslangic = 0;
  } else iyilesmeBaslangic = 0;

  // ---- eylemler
  bool bariyerKapali = manuel ? manuelBariyer : (durum == YUKSEK);
  bariyer(bariyerKapali);
  isiklar(durum == YUKSEK, durum == IZLEME, durum == NORMAL);
  bool sirenAcik = (durum == YUKSEK && (simdi / 500) % 2 == 0);                     // kesik siren
  digitalWrite(PIN_BUZ, sirenAcik == BUZ_AKTIF_HIGH ? HIGH : LOW);

  // ---- telemetri (1 s)
  if (simdi - sonTelemetri >= 1000) {
    sonTelemetri = simdi;

    char sD[12], sUs[12], sKam[12], sHiz[12], sEta[12];
    yaz(sD, sizeof sD, derinlik, 1);
    yaz(sUs, sizeof sUs, usMm, 1);
    yaz(sKam, sizeof sKam, kameraTaze ? kameraMm : NAN, 1);
    yaz(sHiz, sizeof sHiz, hiz, 2);
    yaz(sEta, sizeof sEta, eta, 0);
    char json[512];
    snprintf(json, sizeof json,
             "{\"id\":\"altgecit1\",\"t\":%lu,\"derinlik_mm\":%s,\"us_mm\":%s,\"kamera_mm\":%s,\"fs1\":%d,\"fs2\":%d,"
             "\"hiz_mm_s\":%s,\"eta_s\":%s,\"durum\":\"%s\",\"bariyer_kapali\":%d,"
             "\"yagmur_adc\":%d,\"ariza\":\"%s\",\"us_supheli\":%d,\"mod\":\"%s\"}",
             simdi, sD, sUs, sKam, fs1, fs2, sHiz, sEta, DURUM_AD[durum], bariyerKapali,
             analogRead(PIN_RAIN), ARIZA_AD[ariza], usSupheli, manuel ? "MANUEL" : "OTO");
    Serial.println(json);
#if USE_MQTT
    if (mqtt.connected()) mqtt.publish("subaskini/altgecit1/telemetri", json);
#endif
  }

  // ---- OLED (koprudeki mesaj levhasi)
  if (ekranVar && simdi - sonEkran >= 500) {
    sonEkran = simdi;
    ekran.clearDisplay();
    ekran.setTextColor(SSD1306_WHITE);
    ekran.setTextSize(1);
    ekran.setCursor(0, 0);
    ekran.print("ALT GECIT 1   ");
    ekran.print(manuel ? "MAN" : "OTO");
    ekran.setTextSize(2);
    ekran.setCursor(0, 14);
    ekran.print(derinlik, 0);
    ekran.print(" mm");
    ekran.setTextSize(1);
    ekran.setCursor(0, 36);
    ekran.print("Durum: ");
    ekran.print(DURUM_AD[durum]);
    ekran.setCursor(0, 46);
    ekran.print(bariyerKapali ? "YOL KAPALI" : "Yol acik");
    ekran.setCursor(0, 56);
    ekran.print(usSupheli ? "Sensor tutarsiz!" : "Sensorler tutarli");
    ekran.display();
  }
}
