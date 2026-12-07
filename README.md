# 🗺️ Türkiye Gezi Rehberi & Planlayıcı

**Türkiye genelinde 81 il ve 826 ilçeyi kapsayan, etkileşimli harita tabanlı gezi rehberi, puanlı keşif aracı ve günlük rota planlayıcısı.**

Tamamen statik olarak çalışır — sunucu, veritabanı veya harita API anahtarı gerektirmez. Masaüstü ve mobil cihazlarda çevrimdışı PWA desteğiyle kullanılabilir.

## 🌐 Canlı Site

- 👉 **Ana Uygulama & Planlayıcı:** [https://cisey.github.io/gezi-planlayici/](https://cisey.github.io/gezi-planlayici/)
- 📚 **81 İl & 826 İlçe Rehberleri:** [https://cisey.github.io/gezi-planlayici/rehberler/](https://cisey.github.io/gezi-planlayici/rehberler/)

## ✨ Öne Çıkan Özellikler

- 🗺️ **Etkileşimli Kümelenmiş Harita:** Leaflet + MarkerCluster + OpenStreetMap altyapısı ile kategori renkli işaretçiler ve yakınlaşmaya göre otomatik kümeleme.
- ☰ **Sol Rehber Menüsü:** Ana sayfanın solundan açılan menü ile 81 il ve 826 ilçe rehberine anlık arama, bağlamsal kısayol ve hızlı araçlarla tek tıkla erişim.
- ⭐ **Google Puanı & Güvenilir Skor Sıralaması:** Google Haritalar puanı, yorum sayısı ve Bayesçi güvenilir skor ile yüksek oylu önemli durakları öne çıkarma.
- 🎛️ **Kapsamlı Süzgeçler:** İl/ilçe, kategori, alt tür, ziyaret süresi, dönem, minimum puan/yorum sayısı, **🎫 Müzekart**, **📍 Yakınımda** mesafe süzgeci ve oylama durumu (⭐ / 🤔 / ✖).
- 🚶 **466 Yürünebilir Gezi Kümesi:** Birbirine yaklaşık 10 dakikalık yürüme mesafesindeki tarihi ve kültürel yoğunluk bölgelerini tek dokunuşla listeleme.
- 🗓️ **Günlük Rota Planlayıcı & Dışa Aktarım:** Seçili yerleri gün sayısına ve günlük gezi süresine göre en yakın komşu rotasına bölme; **KML**, **CSV** ve metin olarak dışa aktarma.
- 👥 **Sunucusuz Arkadaş Paylaşımı:** Beğenileri URL hash (`#k=...`) üzerinden kodlayarak arkadaşlarla birleştirme ve ortak liste planlama.
- 📚 **908 Bağımsız İl & İlçe Rehberi:** Koyu/açık tema destekli, arama motoru dostu (`sitemap.xml`), `En İyi` öneri kutulu, rastgele durak (`🎲 Nereye gitsem?`) ve harita sekmeli statik rehber sayfaları.
- 📱 **Mobil Odaklı & Çevrimdışı PWA:** Service Worker önbelleği (`sw.js`) ve ayrıştırılmış veri yüklemesiyle hızlı açılış.

## 📊 Veri Kapsamı

| Kapsam | Adet |
|---|---:|
| Varsayılan görünen gezilecek yer ([yerler.json](data/yerler.json)) | **8.563** |
| Toplam veri havuzu ([yerler_diger.json](data/yerler_diger.json) dahil) | **18.274** |
| Google puanlı görünen yer | **4.123** |
| Müzekartlı yerler (puanlı / toplam) | **385 / 414** |
| Statik HTML rehberleri (`81 il + 826 ilçe + 1 dizin`) | **908** |
| Yürünebilir gezi kümesi ([kumeler.json](data/kumeler.json)) | **466** |

## 📁 Proje Yapısı

```text
gezi-planlayici/
├── index.html             # Ana uygulama kabuğu (harita, liste, modallar ve sol menü)
├── app.js                 # Filtreleme, sıralama, harita kümeleme, planlayıcı, paylaşım ve sol menü
├── style.css              # Masaüstü/mobil duyarlı stil kuralları
├── sw.js                  # PWA Service Worker (Stale-While-Revalidate + çevrimdışı destek)
├── manifest.webmanifest   # PWA uygulama manifestosu
├── data/
│   ├── yerler.json        # Varsayılan görünen 8.563 yer
│   ├── yerler_diger.json  # Tembel yüklenen gizli / düşük önemli 9.711 kayıt
│   └── kumeler.json       # 466 yürünebilir küme
├── rehberler/
│   ├── index.html         # 81 il & 826 ilçe dizin sayfası
│   ├── <Il>.html          # 81 il rehber sayfası
│   ├── <Il>-<Ilce>.html   # 826 ilçe rehber sayfası
│   ├── rehber.css         # Rehber sayfaları koyu/açık tema stili
│   └── rehber.js          # Rehber filtreleme, Bayesçi sıralama ve Leaflet harita mantığı
├── vendor/                # Leaflet ve MarkerCluster yerel kütüphaneleri
├── build_data.py          # Ham kaynakları birleştiren, temizleyen ve tekilleştiren veri derleyici
├── kume.py                # Yürünebilir gezi kümelerini hesaplayan modül
├── rehber_uret.py         # 908 il/ilçe rehberi, sitemap.xml ve robots.txt üreteci
├── sitemap.xml            # 909 URL'li arama motoru site haritası
└── robots.txt
```

## 🚀 Yerel Olarak Çalıştırma & Veri Derleme

Tarayıcı güvenlik kuralları (`fetch` ve `Service Worker`) nedeniyle dosyaları yerel bir HTTP sunucusu üzerinden açın:

```bash
python -m http.server 8000
```

Ardından tarayıcıda `http://localhost:8000/` adresini ziyaret edin.

Veri tabanını ve statik rehber sayfalarını yeniden derlemek için:

```bash
python build_data.py
python rehber_uret.py
```

## 🙏 Veri Kaynakları

- [kahvetabela.com](https://kahvetabela.com/)
- OpenStreetMap, Wikidata ve Türkçe Vikipedi
- T.C. Kültür ve Turizm Bakanlığı Müzekart listesi
- Google Haritalar puan ve yorum verileri
