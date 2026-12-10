# 🗺️ Türkiye Gezi Rehberi & Planlayıcı

**Türkiye genelinde 81 il ve 769 ilçeyi kapsayan, etkileşimli harita tabanlı gezi rehberi, puanlı keşif aracı ve günlük rota planlayıcısı.**

Tamamen statik olarak çalışır — sunucu, veritabanı veya harita API anahtarı gerektirmez. Masaüstü ve mobil cihazlarda çevrimdışı PWA desteğiyle kullanılabilir.

## 🌐 Canlı Site

- 👉 **Ana Uygulama & Planlayıcı:** [https://cisey.github.io/gezi-planlayici/](https://cisey.github.io/gezi-planlayici/)
- 📚 **81 İl & 769 İlçe Rehberleri:** [https://cisey.github.io/gezi-planlayici/rehberler/](https://cisey.github.io/gezi-planlayici/rehberler/)

## ✨ Öne Çıkan Özellikler

- 🗺️ **Etkileşimli Kümelenmiş Harita:** Leaflet + MarkerCluster + OpenStreetMap altyapısı ile kategori renkli işaretçiler ve yakınlaşmaya göre otomatik kümeleme.
- ☰ **Sol Rehber Menüsü:** Ana sayfanın solundan açılan menü ile 81 il ve 769 ilçe rehberine anlık arama, bağlamsal kısayol ve hızlı araçlarla tek tıkla erişim.
- ⭐ **Google Haritalar puanı ve yorum sayısı** ile yerleri en yüksek puana veya en çok yoruma göre sıralama.
- 🎛️ **Kapsamlı Süzgeçler:** İl/ilçe, kategori, alt tür, ziyaret süresi, dönem, minimum puan/yorum sayısı, **🎫 Müzekart**, **📍 Yakınımda** mesafe süzgeci ve oylama durumu (⭐ / 🤔 / ✖).
- 🚶 **471 Yürünebilir Gezi Kümesi:** Birbirine yaklaşık 10 dakikalık yürüme mesafesindeki tarihi ve kültürel yoğunluk bölgelerini tek dokunuşla listeleme.
- 🗓️ **Günlük Rota Planlayıcı & Dışa Aktarım:** Seçili yerleri gün sayısına ve günlük gezi süresine göre en yakın komşu rotasına bölme; **KML**, **CSV** ve metin olarak dışa aktarma.
- 👥 **Sunucusuz Arkadaş Paylaşımı:** Beğenileri URL hash (`#k=...`) üzerinden kodlayarak arkadaşlarla birleştirme ve ortak liste planlama.
- 📚 **851 Bağımsız İl & İlçe Rehberi:** Koyu/açık tema destekli, `En İyi` öneri kutulu, rastgele durak (`🎲 Nereye gitsem?`) ve harita sekmeli statik rehber sayfaları.
- 📱 **Mobil Odaklı & Çevrimdışı PWA:** Service Worker önbelleği (`sw.js`) ve ayrıştırılmış veri yüklemesiyle hızlı açılış.

- **Kültür Portalı** ile 3.534 resmî yer sayfasının aranabilir dizini. Haritada 2.326 yeni durak ve mevcut kayıtlarla 638 eşleşme bulunur. 535 eşleşme inceleme bekler, daha önce kaldırılan 35 kayıt dizinden açılabilir. [Kültür Portalı dizini](https://cisey.github.io/gezi-planlayici/kultur-portali.html)

## 📊 Veri Kapsamı

| Kapsam | Adet |
|---|---:|
| Varsayılan görünen gezilecek yer ([yerler.json](data/yerler.json)) | **8.801** |
| Toplam veri havuzu ([yerler_diger.json](data/yerler_diger.json) dahil) | **15.782** |
| Google puanlı görünen yer | **4.867 (%55,3)** |
| Doğrudan Google mekân kartı olan görünen yer | **1.623** |
| Müzekartlı yerler (puanlı / toplam) | **377 / 414** |
| Statik HTML rehberleri (`81 il + 769 ilçe + 1 dizin`) | **851** |
| Yürünebilir gezi kümesi ([kumeler.json](data/kumeler.json)) | **471** |

Ana uygulama ve il/ilçe rehberleri Google bağlantısı için aynı veriyi kullanır. Sabit mekân kimliği bulunmadığında bağlantı yerin koordinatını açar. Birden çok durak aynı Google kartına bağlandığında puan yalnızca kartın hangi durağa ait olduğu belirlenebiliyorsa yayımlanır. Kalan eski puanlar derleme girdisindeki anlık görüntülerdir.

## 📁 Proje Yapısı

```text
gezi-planlayici/
├── index.html             # Ana uygulama kabuğu (harita, liste, modallar ve sol menü)
├── app.js                 # Filtreleme, sıralama, harita kümeleme, planlayıcı, paylaşım ve sol menü
├── style.css              # Masaüstü/mobil duyarlı stil kuralları
├── sw.js                  # PWA Service Worker (Stale-While-Revalidate + çevrimdışı destek)
├── manifest.webmanifest   # PWA uygulama manifestosu
├── data/
│   ├── yerler.json        # Varsayılan görünen 8.801 yer
│   ├── yerler_diger.json  # Tembel yüklenen gizli / düşük önemli 6.981 kayıt
│   └── kumeler.json       # 471 yürünebilir küme
├── rehberler/
│   ├── index.html         # 81 il & 769 ilçe dizin sayfası
│   ├── <Il>.html          # 81 il rehber sayfası
│   ├── <Il>-<Ilce>.html   # 769 ilçe rehber sayfası
│   ├── rehber.css         # Rehber sayfaları koyu/açık tema stili
│   └── rehber.js          # Rehber filtreleme, sıralama ve Leaflet harita mantığı
├── vendor/                # Leaflet ve MarkerCluster yerel kütüphaneleri
├── site_haric_yerler.json # Siteye dahil edilmeyen 4.819 kaydın kimliği
├── build_data.py          # Ham kaynakları birleştiren, temizleyen ve tekilleştiren veri derleyici
├── kume.py                # Yürünebilir gezi kümelerini hesaplayan modül
├── rehber_uret.py         # Statik il ve ilçe rehberlerinin üreteci
└── robots.txt
```

## 🚀 Yerel Olarak Çalıştırma & Veri Derleme

Tarayıcı güvenlik kuralları (`fetch` ve `Service Worker`) nedeniyle dosyaları yerel bir HTTP sunucusu üzerinden açın:

```bash
python -m http.server 8000
```

Ardından tarayıcıda `http://localhost:8000/` adresini ziyaret edin.

Kaynak verileri yeniden derlemek için depo üstünde `gezi_veri_turkiye.json` gerekir. OpenStreetMap, ek yer, Müzekart, Google puan ve onaylanmış Google aday dosyaları varsa derleyici bunları da okur. Statik rehberler doğrudan `data/yerler.json` üzerinden üretilebilir.

```bash
python build_data.py
python rehber_uret.py
```

## Google Haritalar kart kimliği

Depo kökünden aşağıdaki komutla kuyruk büyüklüğünü ve seçilen sorgu sınırını görebilirsin. Bu komut ağ isteği göndermez.

```powershell
python google_places_eslestir.py --il Ankara --limit 20
```

İlk canlı deneme için Google Cloud projesinde Places API (New) etkin olmalı. API anahtarını `GOOGLE_PLACES_API_KEY` ortam değişkenine tanımladıktan sonra `--calistir` ekle. Her yer için en fazla bir Text Search Pro sorgusu yapılır. Komut kota veya erişim hatasında durur ve işlenen yerleri kaydeder. `--yer-id` ile tek bir yeri seçebilir, `--tekrar-incele` ile daha önce onaylanmayanları yeniden deneyebilirsin.

`../veri/google_yer_kimlikleri.json` dosyasında Place ID'ler ve yerel eşleşme durumları saklanır. Derleyici onaylanmış kimlikleri Google Haritalar bağlantılarında kullanır. Birden fazla uygun kart veya aynı kimliği isteyen birden fazla yer varsa sonuç incelemeye kalır. Bu akış Google puanı ve yorum sayısı toplamaz. Bunları göstermek için Place Details ve Google atfıyla çalışan ayrı bir ziyaretçi görünümü gerekir.

## 🙏 Veri Kaynakları

- OpenStreetMap, Wikidata ve Türkçe Vikipedi
- T.C. Kültür ve Turizm Bakanlığı Kültür Portalı
- T.C. Kültür ve Turizm Bakanlığı Müzekart listesi
- Google Haritalar puan ve yorum verileri
