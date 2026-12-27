# cbs-karabuk-bisikletyolu
Karabük’te öğrenci yurtları ile Karabük Üniversitesi arasında bisiklet ve elektrikli scooter kullanımına uygun güzergâhların CBS yöntemleriyle belirlenmesini amaçlayan bir proje.
Karabük İlinde Bisiklet ve Elektrikli Scooter Güzergâhlarının CBS Tabanlı Analizi

1. Proje Nedir ?
Bu proje, Karabük'teki öğrenci yurtları ve Karabük Üniversitesi arasındaki otobüs ve dolmuşların doluluğu veya keyifsel nedenlerle bisiklet ve elektrikli scooter kullanılması için uygun ulaşım güzergâhlarının Coğrafi Bilgi Sistemleri (CBS) kullanılarak belirlenmesini amaçlanan bir projedir.
Çalışmada halihazırda olan yol ağı, arazi eğimi, yol genişliği, trafik yoğunluğu ve ulaşım güvenliği vs. kriterler değerlendirilecektir. Bu kriterler değerlendirildikten sonra farklı güzergâh alternatifleri oluşturularak en uygun ulaşım rotasının belirlenmesi hedeflenmektedir.

2. Projenin Amacı Nedir ?
Projenin asıl amacı, öğrencilerin yurtlardan üniversiteye daha güvenli, erişilebilir ve sürdürülebilir ulaşım sağlayabilmeleri için bisiklet ve elektrikli scooter kullanımına uygun güzergâhları belirlemektir. Bunun için :
•	Öğrenci yurtları ile üniversite arasındaki ulaşım bağlantıları incelenecektir.
•	Mevcut yol ağı CBS ortamına aktarılacaktır.
•	Yol eğimi ve ulaşım koşulları analiz edilecektir.
•	Alternatif güzergâhlar oluşturulacaktır.
•	Uygunluk kriterleri karşılaştırılarak en uygun güzergâh önerilecektir.


3. Çalışma Alanı
Çalışma alanı Karabük ilinde bulunan öğrenci yurtları ile Karabük Üniversitesi Demir Çelik Merkez Kampüsü arasındaki ulaşım bağlantılarını kapsamaktadır.
Analizlerde öğrenci yurtları başlangıç noktaları, üniversite kampüsü ise hedef nokta olarak değerlendirilecektir. Kesin çalışma alanı, kullanılacak yurt konumları ve yol ağı verileri doğrultusunda belirlenecektir.


4. Kullanılacak Yazılımlar ve Araçlar
Yazılım ve Araç	Kullanım Amacı
QGIS	CBS haritalama ve mekansal analiz
Google Earth Pro	Uydu görüntülerinin ve çalışma alanının incelenmesi
OpenStreetMap	Yol ağı ve ulaşım verilerinin elde edilmesi
Copernicus DEM	Yükseklik ve eğim verilerinin elde edilmesi
GitHub	Proje dosyalarının ve sonuçların paylaşılması


5. Kullanılacak Veriler
Projede kullanılması planlanan veriler aşağıda verilmiştir :
•	Öğrenci yurtlarının konumları
•	Karabük Üniversitesi Merkez Kampüsü konumu
•	Mevcut yol ve kavşak ağı
•	Yükseklik ve eğim verileri
•	Yol genişliği ve yol özellikleri
•	Trafik yoğunluğu ve güvenlik bilgileri
•	Arazi kullanımı ve imar planı verileri
Verilerin erişilebilirliği ve güncelliği kontrol edilecek, kullanılan kaynaklar proje içerisinde belirtilecektir.


6. Uygulanacak Yöntem
Proje planlanan dört temel aşamadan oluşmaktadır.
Aşama 1: Problemin Tanımlanması ve Çalışma Alanının Belirlenmesi
Öncelikle öğrenci yurtları ile Karabük Üniversitesi arasındaki ulaşım problemi tanımlanacaktır. Çalışma alanı belirlenerek başlangıç ve bitiş noktaları harita üzerinde gösterilecektir.
Aşama 2: Veri Toplama ve Hazırlama
OpenStreetMap, Google Earth Pro ve uygun açık veri kaynaklarından yol ağı, uydu görüntüsü, yükseklik ve konum verileri elde edilecektir. Toplanan veriler QGIS ortamına aktarılacak ve analiz için düzenlenecektir.
Aşama 3: CBS Analizlerinin Gerçekleştirilmesi ve Alternatif Güzergâhların Oluşturulması
QGIS kullanılarak yol ağı ve eğim analizleri yapılacaktır. Mesafe, eğim, trafik güvenliği, yol genişliği ve arazi kullanımı gibi kriterler birlikte değerlendirilecektir.
Bu kriterler doğrultusunda üç farklı güzergah alternatifi oluşturulması planlanmaktadır:
•	Alternatif 1: Mesafe bakımından kısa güzergah.
•	Alternatif 2: Trafik ve güvenlik koşulları bakımından daha uygun güzergah.
•	Alternatif 3: Eğim, yol özellikleri ve ulaşım koşullarını birlikte değerlendiren güzergah.
Aşama 4: Alternatiflerin Karşılaştırılması ve En Uygun Güzergahın Belirlenmesi
Oluşturulan güzergahlar uzunluk, eğim, güvenlik ve ulaşım uygunluğu bakımından karşılaştırılacaktır. Sonuçlar tematik haritalar ve karşılaştırma tabloları ile sunulacaktır.
En uygun güzergah belirlenerek bisiklet ve elektrikli scooter ulaşımına yönelik öneriler geliştirilecektir.


7. Kullanılacak CBS Analiz Yöntemleri
- Eğim Analizi (Slope): Yolların bulunduğu alanların eğim durumunu değerlendirmek.
- Ağ Analizi (Network Analysis): Mevcut yol ağı üzerinden ulaşım bağlantılarını incelemek.
- En Kısa Yol Analizi (Shortest Path): Başlangıç ve hedef noktaları arasındaki alternatif rotaları belirlemek.
- Uygunluk Analizi (Suitability Analysis): Farklı kriterleri birlikte değerlendirerek güzergâh uygunluğunu incelemek.
- Ağırlıklı Çakıştırma (Weighted Overlay): Belirlenen kriterleri önem derecelerine göre birleştirmek.
Bu yöntemler, kullanılabilir veri ve proje kapsamına göre uygulanacaktır.

8. Beklenen Proje Çıktıları
  Proje sonunda aşağıdaki çıktıların elde edilmesi hedeflenmektedir:
  1. Çalışma alanını gösteren konum haritası.
  2. Öğrenci yurtları ve üniversite arasındaki yol ağı haritası.
  3. Arazi eğim haritası.
  4. Bisiklet ve elektrikli scooter güzergâh uygunluk haritası.
  5. Alternatif güzergâhları gösteren karşılaştırma haritası.
  6. En uygun güzergâha ilişkin değerlendirme raporu.
     
9. Beklenen Sonuç
Bu çalışma ile Karabük'te öğrenci yurtları ile Karabük Üniversitesi arasında bisiklet ve elektrikli scooter kullanımına uygun güzergâhların CBS teknikleriyle belirlenmesi hedeflenmektedir.

Yalnızca en kısa mesafenin değil; eğim, yol özellikleri, trafik güvenliği ve arazi kullanımının da dikkate alınmasıyla daha güvenli ve sürdürülebilir ulaşım alternatiflerinin ortaya konulması amaçlanmaktadır.

Not: Bu depo proje planını ve yöntemini açıklamaktadır. Haritalar, analizler ve güzergâh karşılaştırmaları uygulama aşamasında hazırlanarak eklenecektir.

10. Veri Kaynakları
- OpenStreetMap: https://www.openstreetmap.org/
- QGIS: https://qgis.org/
- Google Earth Pro: https://earth.google.com/
- Copernicus Data Space: https://dataspace.copernicus.eu/
- GitHub: https://github.com/
Kullanılan verilerin kaynakları ve lisans koşulları proje tamamlandığında ayrıca belirtilecektir.

## Haritalar

![Konum Haritası](1_konum_haritasi.png)
![Yol Ağı Haritası](2_yol_agi_haritasi.png)
![Eğim Haritası](3_egim_haritasi.png)
![Uygunluk Haritası](4_uygunluk_haritasi.png)
![Alternatif Güzergâhlar](5_alternatif_guzergahlar.png)
![Alternatif Güzergâhlar Genel](5b_alternatif_guzergahlar_genel.png)

