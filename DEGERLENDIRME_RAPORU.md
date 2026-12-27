# Karabük İlinde Bisiklet ve Elektrikli Scooter Güzergâhlarının CBS Tabanlı Analizi — Değerlendirme Raporu

## 1. Çalışma Özeti

Bu çalışmada, Karabük Merkez ve Safranbolu/Bostanbükü bölgelerinde bulunan **9 KYK öğrenci yurdu** ile **Karabük Üniversitesi Merkez (Demir Çelik) Kampüsü** arasında bisiklet ve elektrikli scooter kullanımına uygun ulaşım güzergâhları **QGIS 4.5.0**, **OpenStreetMap (OSM)** ve **Copernicus DEM GLO-30** verileri kullanılarak Coğrafi Bilgi Sistemleri (CBS) tabanlı olarak analiz edilmiştir.

Tüm mekânsal işlemler ve mesafe/eğim hesaplamaları, Karabük ilinin bulunduğu metrik projeksiyon olan **`EPSG:32636` (WGS 84 / UTM Zone 36N)** koordinat sisteminde gerçekleştirilmiştir.

---

## 2. Veri Kaynakları ve Envanter

| Veri Seti | Kaynak | Kapsam / Özet | Kullanım Amacı |
|---|---|---|---|
| Yol Ağı ve Kavşaklar | OpenStreetMap (Overpass API, ODbL) | **6.963 segment** (**815,4 km**), 2.805 mikromobiliteye uygun yol | Ağ analizi, yol genişliği, trafik güvenliği |
| Trafik Işığı ve Yaya Geçidi | OpenStreetMap | **4 trafik ışığı**, **15 yaya geçidi** | Güvenlik puanlaması |
| Yükseklik Modeli (DEM) | Copernicus DEM GLO-30 (ESA / AWS Open Data) | 30 m çözünürlük, **229,3 – 1.550,2 m** | Arazi eğimi (%), yol boyuna eğimi (%), kabartma |
| Arazi Kullanımı ve Su Yüzeyleri | OpenStreetMap | **171 poligon** (park, konut, sanayi vb.), 15 akarsu hattı | Konfor/arazi puanı ve harita altlığı |
| KBÜ Merkez Kampüsü | OpenStreetMap (`way 555820187`) | Hedef nokta (`41.207405, 32.656423`) + kampüs sınırı poligonu | Hedef nokta ve kampüs sınırı |
| KYK Öğrenci Yurtları (9 adet) | OSM (`İsmail Necati`, `Asiye Hatun`) + Resmi Adres / Yandex Maps | Merkez (5 yurt) + Safranbolu/Bostanbükü/Karıt/Tokatlı (4 yurt) | Başlangıç noktaları |

### Veri Doğrulama ve Sınırlılıklar (Şeffaflık Notu)
- OpenStreetMap verisinde Karabük genelinde **`cycleway` (ayrılmış bisiklet yolu) etiketi 0 adet**, **`width` (yol genişliği) etiketi 5 adet**, **`lanes` (şerit) etiketi 11 adet** ve **`surface` (yüzey) etiketi 80 adet** olarak kayıtlıdır.
- Eksik yol genişliği bilgileri, yol sınıfına (`trunk`, `primary`, `secondary`, `tertiary`, `residential`, `service`, `footway`) göre Türkiye kentsel yol standartlarına dayalı varsayımsal genişliklerle tamamlanmış ve **`genislik_kyn`** sütununda (`OSM`, `OSM Şerit Tahmini`, `Yol Sınıfı Tahmini`) açıkça işaretlenmiştir.
- Ağ analizinde bisiklet ve elektrikli scooterlar için uygun olmayan `motorway`, `motorway_link`, `steps` (merdiven), `construction`, `proposed` yolları ağdan çıkarılmıştır.
- `Asiye Hatun KYK` konumu OpenStreetMap `way 1389195763` (`41.204294, 32.660660`, Kılavuzlar güneyi) üzerinden alınmıştır; saha doğrulaması veya güncel resmi koordinat değişikliği halinde QGIS içinde doğrudan güncellenebilir.
- **Yol boyuna eğimi (%)**: 30 m çözünürlüklü DEM'in vadi yamaçlarındaki dik yanal eğimini (cliff cross-slope) yanlış yansıtmaması için her yol segmenti boyunca DEM üzerinden çift doğrusal (bilinear) enterpolasyonla örnekleme yapılmış ve gerçek boyuna eğim (%85) ile arazi eğimi (%15) birleştirilmiştir.

---

## 3. Ağırlıklı Çakıştırma (Weighted Overlay) ve Uygunluk Kriterleri

Her yol segmenti 1 (en düşük) ile 5 (en yüksek) arasında dört kriterde puanlanmış ve aşağıdaki ağırlıklarla birleştirilmiştir:

$$\text{Uygunluk Skoru} = 0.35 \times \text{Eğim} + 0.30 \times \text{Güvenlik} + 0.20 \times \text{Genişlik/Yüzey} + 0.15 \times \text{Arazi Kullanımı}$$

- **Eğim (%35):** `0–3%` → 5, `3–6%` → 4, `6–9%` → 3, `9–12%` → 2, `>12%` → 1
- **Trafik ve Güvenlik (%30):** Yaya/konut/servis yolları yüksek, `secondary`/`primary`/`trunk` (yüksek hızlı D755 vb. arterler) düşük puanlıdır; hız limiti, aydınlatma, kaldırım ve yaya geçitleri puanı artırır.
- **Yol Genişliği ve Yüzey (%20):** Geniş ve asfalt/parke yüzeyler yüksek, dar veya stabilize/toprak yollar düşük puanlıdır.
- **Arazi Kullanımı (%15):** Park/yeşil alan/kampüs ve konut çevreleri yüksek, sanayi ve maden sahaları düşük puanlıdır.

### Yol Ağının Uygunluk Sınıflarına Dağılımı (Toplam 815,4 km)

| Uygunluk Sınıfı | Toplam Uzunluk (km) | Oran (%) |
|---|---:|---:|
| Çok Uygun (≥ 4,2) | 36,9 | %4,5 |
| Uygun (3,5 – 4,19) | 369,8 | %45,4 |
| Orta (2,8 – 3,49) | 311,4 | %38,2 |
| Düşük (2,0 – 2,79) | 84,9 | %10,4 |
| Uygun Değil (< 2,0) | 12,4 | %1,5 |

---

## 4. Üç Alternatif Güzergâhın Karşılaştırmalı Özeti (9 KYK Yurdu Ortalaması)

| Alternatif | Açıklama | Ort. Mesafe (km) | E-Scooter Süre (dk) | Bisiklet Süre (dk) | Ort. Eğim (%) | Ort. Tırmanış (m) | Yüksek Trafik (%) | Güvenlik (1–5) | Uygunluk (1–5) | Önerilen Yurt Sayısı |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| **Alt-1** | En Kısa Mesafe | **4,39** | **19,4** | **25,3** | %5,85 | 76,6 | %29,8 | 3,20 | 3,52 | 3 |
| **Alt-2** | En Güvenli / Düşük Trafik | 5,05 | 22,5 | 29,5 | %5,89 | 95,5 | **%4,5** | **3,83** | 3,64 | **4** |
| **Alt-3** | Ağırlıklı Uygun (Eğim+Güvenlik) | 4,84 | 21,1 | 27,5 | **%5,25** | **74,4** | %31,2 | 3,31 | **3,71** | 2 |

### Temel Bulgular
1. **Alt-2 (En Güvenli / Düşük Trafik)** ortalama yalnızca **+0,66 km** (%15) daha uzun olmasına rağmen yüksek trafikli ana arter kullanımını **%29,8'den %4,5'e** (yaklaşık **6,6 kat azalma**) düşürmekte ve güvenlik skorunu **3,20'den 3,83'e** yükseltmektedir.
2. **Alt-3 (Ağırlıklı Uygun)** hem **en düşük ortalama eğimi (%5,25)** hem **en az toplam tırmanışı (74,4 m)** hem de **en yüksek genel uygunluk skorunu (3,71)** sunmaktadır.
3. Kampüse çok yakın yurtlarda (`Karabük/Kılavuzlar`, `Asiye Hatun`, `Katip Çelebi`) ana arter kullanımı zaten %0–4 civarında olduğu için **Alt-1 (En Kısa Mesafe)** doğal olarak en verimli seçimdir.

---

## 5. Yurt Bazlı Detaylı Karşılaştırma Tablosu

Tam metrikler [guzergah_karsilastirma.csv](guzergah_karsilastirma.csv) ve [alternatif_ozet.csv](alternatif_ozet.csv) dosyalarında yer almaktadır.

| Yurt | İlçe | Önerilen | Alt-1 Mesafe / Trafik | Alt-2 Mesafe / Trafik | Alt-3 Mesafe / Eğim / Uygunluk |
|---|---|---|---|---|---|
| Soğuksu KYK | Merkez | **Alt-2** | 7,67 km / %27 | **8,00 km / %2** | 7,92 km / %4,9 / 3,69 |
| Taşkent KYK | Merkez | **Alt-3** | 4,88 km / %64 | 6,97 km / %2 | **5,22 km / %4,4 / 3,59** |
| Hubbi Hatun KYK | Merkez | **Alt-3** | 2,75 km / %42 | 4,23 km / %9 | **3,03 km / %4,9 / 3,65** |
| Karabük (Kılavuzlar) KYK | Merkez | **Alt-1** | **1,65 km / %0** | 1,65 km / %0 | 1,72 km / %6,5 / 3,73 |
| Asiye Hatun KYK | Merkez | **Alt-1** | **0,49 km / %0** | 0,49 km / %0 | 0,52 km / %7,4 / 3,72 |
| Bahaddin Gazi KYK | Safranbolu | **Alt-2** | 2,59 km / %0 | **2,88 km / %0** | 2,95 km / %4,7 / 3,91 |
| Katip Çelebi KYK | Safranbolu | **Alt-1** | **3,57 km / %4** | 3,72 km / %0 | 3,65 km / %4,7 / 3,89 |
| İsmail Necati KYK | Safranbolu | **Alt-2** | 6,80 km / %80 | **7,25 km / %25** | 7,17 km / %3,4 / 3,62 |
| Aişe Ana KYK | Safranbolu | **Alt-2** | 9,14 km / %51 | **10,30 km / %2** | 11,34 km / %6,9 / 3,62 |

---

## 6. Bisiklet ve Elektrikli Scooter Ulaşımı İçin Öneriler

1. **Öncelikli Ayrılmış Bisiklet / E-Scooter Koridoru:** `Kılavuzlar – Bostanbükü – 100. Yıl – Üniversite Mah.` hattı (yurtların büyük çoğunluğunun kesiştiği ana düğüm) ve `D755 / Karabük–Safranbolu` bulvarına paralel düşük trafikli alternatif şeritlerin öncelikli olarak projelendirilmesi önerilir.
2. **Eğim Hassasiyeti ve Şarj Altyapısı:** %6 üzeri tırmanış içeren `Taşkent` ve `Hubbi Hatun` bağlantılarında geleneksel bisiklet yerine **elektrik destekli bisiklet (e-bike)** ve **e-scooter** kullanımı daha uygundur; kampüs girişlerine ve Kılavuzlar/Bostanbükü yurt çıkışlarına kapalı park ve şarj istasyonları eklenmelidir.
3. **Kavşak Güvenliği ve Aydınlatma:** `İsmail Necati KYK` (Karıt) ve `Taşkent KYK` güzergâhlarında yüksek hızlı yol geçişleri (%25–64) kaçınılmaz olduğundan sinyalize yaya/bisiklet geçitleri, hız kesici uygulamalar ve gece aydınlatması artırılmalıdır.
4. **Saha Ölçümü ve Açık Veri Katkısı:** OSM'de eksik olan yol genişliği, yüzey kalitesi ve trafik sayım verileri belediye/üniversite iş birliğiyle toplanıp OpenStreetMap'e işlenerek Karabük'ün açık CBS envanteri güçlendirilebilir.

---

## 7. Üretilen Haritalar ve Proje Çıktıları

1. `outputs/maps/1_konum_haritasi.png` — Çalışma alanı ve konum haritası
2. `outputs/maps/2_yol_agi_haritasi.png` — Öğrenci yurtları ve mevcut yol ağı haritası
3. `outputs/maps/3_egim_haritasi.png` — Copernicus DEM arazi eğim haritası (%)
4. `outputs/maps/4_uygunluk_haritasi.png` — Ağırlıklı çakıştırma güzergâh uygunluk haritası
5. `outputs/maps/5_alternatif_guzergahlar.png` — Alternatif güzergâhlar karşılaştırma haritası (merkez odak)
6. `outputs/maps/5b_alternatif_guzergahlar_genel.png` — Alternatif güzergâhlar (Aişe Ana KYK dahil tüm ilçe)
7. `Karabuk_Mikromobilite_CBS.qgz` — Tüm katmanlar, semboloji, etiketler ve 6 baskı düzeniyle hazır QGIS projesi
