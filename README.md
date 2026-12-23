# Akıllı Su Baskını Erken Uyarı Sistemi

Alt geçitlerde biriken yağmur suyunu önceden fark eden, su tehlikeli seviyeye gelmeden yolu kapatan ve sürücüleri gerçek harita üzerinde başka bir güzergâha yönlendiren prototip.

![Yol kapalı: yağmurlu sokak görünümü, gerçek harita üzerinde alternatif güzergâh](docs/panel-yol-kapali.png)

## Nasıl çalışır?

1. **Ölçer.** Su derinliğini üç bağımsız kaynak izler: HC-SR04 ultrasonik sensör, iki şamandıra (15 ve 30 mm) ve kamera. Kaynaklar birbirini denetler; biri bozulursa fark edilir.
2. **Tahmin eder.** ESP32, suyun yükselme hızından kritik seviyeye kalan süreyi hesaplar.
3. **Kapatır.** Kalan süre 20 saniyenin altına inince bariyer iner, ışık kırmızıya döner, siren çalar. Karar kartta verilir; bilgisayar ya da internet kesilse de çalışır.
4. **Yönlendirir.** Sunucu, OpenStreetMap yol ağında tek yönlere uyarak yeni güzergâhı bulur ve panelde gösterir.

| Yol açık | Koyu tema |
|---|---|
| ![Yol açıkken panel](docs/panel-normal.png) | ![Koyu temada panel](docs/panel-koyu.png) |

## Donanım olmadan deneme

Gereken: Python 3.11 ya da üstü.

```powershell
cd sunucu
pip install -r requirements.txt
python sunucu.py --kaynak simulasyon
```

Tarayıcıda http://localhost:8000 adresini açın ve sokak görünümünün üstündeki **Şiddetli** düğmesine basın. Yaklaşık bir dakika içinde su yükselir, yol kapanır ve harita alternatif güzergâha geçer. **Yok** düğmesine basınca su çekilir ve yol bir dakika içinde kendiliğinden açılır; üstteki şerit ne kadar kaldığını yazar.

## Panel

- **Sokak görünümü:** alt geçide bakan bir yol kamerasının göreceği 3B sahne. Yağmurun şiddeti, su seviyesi (maketle aynı 1:87 ölçekte), bariyerler, trafik ışığı, siren ve mesaj panosu canlı veriden gelir; bina, araç ve yayalar canlandırmadır. Islak yolun ve suyun yansımaları her karede yeniden hesaplanır; dokular ve modeller tarayıcıda üretilir, hazır resim ya da model kullanılmaz ([sokak3b/](sunucu/static/sokak3b)).
  WebGL2 desteklemeyen ya da ekran kartı yetmeyen bilgisayarda panel kendiliğinden daha hafif bir 2B çizime geçer. Bu çizimi elle açmak için adresin sonuna `?sokak=duz` ekleyin.
- **Gerçek harita:** Ankara'da Kuğulu Alt Geçidi çevresi, 1024 kavşak ve 1555 yol. Başlangıç (A) ve hedef (B) işaretleri sürüklenebilir. İnternetsiz kullanım için bir kez `python leaflet_indir.py` çalıştırın; yol ağı o zaman harita resmi olmadan çizilir.
- **Dijital ikiz, grafik, olay günlüğü, komutlar:** alt geçidin kesiti, son 10 dakika, bariyerin elle yönetimi, arıza senaryoları, CSV indirme.

> Harita gerçek, ölçümler değildir: su verisi maketten ya da simülasyondan gelir. Kuğulu Alt Geçidi'nin gerçek durumunu göstermez.
> Süreler yol türüne göre varsayılan ortalama hızlarla hesaplanır; anlık trafik ve dönüş yasakları hesaba katılmaz.

Başka bir şehir için [gercek_harita_uret.py](sunucu/harita/gercek_harita_uret.py) dosyasındaki AYAR bölümünü değiştirip çalıştırın. Kendi maket görselinizi kullanmak için `sunucu/ayarlar.json` içinde `"harita": "maket"` yazın; yolları `/harita-duzenle` sayfasında çizebilirsiniz.

## Maket

![3D baskılı alt geçit maketi](docs/maket.png)

30 × 19 × 12 cm'lik şeffaf kutuya sığan, 3D yazıcıda basılan pompasız maket. Yağmur 0,5 litrelik bir şişeden damlar, su yerçekimiyle boşalır. Yağış sürerken tahliye musluğu kısık durur; yağış bitince musluğu açın, yoksa suyun çekilmesi ve yolun açılması birkaç dakika sürer.

1. Parçaları basın: `baski/stl/`. Sipariş listesi: `baski/malzeme_listesi_baski.csv`.
2. `firmware/baskili/su_baskini_baskili/` yazılımını ESP32'ye yükleyin (Arduino IDE 2; ESP32Servo, Adafruit SSD1306, Adafruit GFX).
3. Parçaları tek tek sınamak için `firmware/baskili/donanim_testi_baskili/` yazılımını kullanın.
4. Sunucuyu kartla başlatın: `python sunucu.py --kaynak seri --seri-port COM5`

Siren çıkışı **aktif** buzzer içindir. Pasif buzzer takılırsa ses için yazılımın `tone()` kullanması gerekir.

Paneli aynı Wi-Fi'deki telefonda açmak için sunucuyu `--ag` ile başlatın. Panelde parola yoktur; bunu yalnız güvendiğiniz ağda yapın.

## Testler

```powershell
cd sunucu
python test_karar.py   # 340 sanal deney: yol zamanında kapanıyor, su yükselirken açılmıyor, yağış bitince açılıyor
python rota.py         # maket ve gerçek haritada güzergâh, tek yön denetimi
python simulasyon.py   # yağış şiddetine göre kapanma süreleri
```

## Klasörler

| Klasör | İçerik |
|---|---|
| `sunucu/` | FastAPI sunucusu, panel, rota motoru, kamera ölçümü, simülasyon, analiz |
| `firmware/` | ESP32 yazılımları (`baskili/`: 3D baskılı maket, `su_baskini_dugum/`: levhadan kesilen ilk sürüm) |
| `baski/`, `3d/` | Basılacak parçalar, 3D modeller ve bunları üreten Python betikleri |
| `devre/`, `cizimler/` | Devre şeması, Wokwi simülasyonu, ölçülü çizimler |

## Kaynaklar

Harita verisi © [OpenStreetMap](https://www.openstreetmap.org/copyright) katkıda bulunanlar, ODbL 1.0. Harita çizimi: [Leaflet](https://leafletjs.com). 3B çizim: [three.js](https://threejs.org) 0.187 (MIT); gereken kısmı `sokak3b/three-secki.min.js` dosyasında depoya eklendi, internet gerektirmez.
