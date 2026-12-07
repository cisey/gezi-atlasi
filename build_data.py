# -*- coding: utf-8 -*-
"""
Gezi Planlayıcı veri hazırlayıcı (81 il)

Girdi : ../gezi_veri_turkiye.json   (gezi_veri_hazirla.py üretir)
Çıktı : data/yerler.json            (site sadece bunu okur)

Çift tıkla çalıştırabilirsin. Başka bir girdi dosyası vermek istersen:
    python build_data.py yol/dosya.json
"""
import json, os, re, sys, urllib.parse as up
from collections import Counter

KLASOR = os.path.dirname(os.path.abspath(__file__))
GIRDI = sys.argv[1] if len(sys.argv) > 1 else os.path.join(KLASOR, "..", "gezi_veri_turkiye.json")
CIKTI = os.path.join(KLASOR, "data", "yerler.json")
CIKTI_DIGER = os.path.join(KLASOR, "data", "yerler_diger.json")

GORSEL_HEPSINI_GOSTER = False  # False: sadece Wikimedia görselleri tutulur (telif/hotlink riski)

ILLER = ["Adana", "Adıyaman", "Afyonkarahisar", "Ağrı", "Aksaray", "Amasya", "Ankara", "Antalya", "Ardahan",
         "Artvin", "Aydın", "Balıkesir", "Bartın", "Batman", "Bayburt", "Bilecik", "Bingöl", "Bitlis", "Bolu",
         "Burdur", "Bursa", "Çanakkale", "Çankırı", "Çorum", "Denizli", "Diyarbakır", "Düzce", "Edirne", "Elazığ",
         "Erzincan", "Erzurum", "Eskişehir", "Gaziantep", "Giresun", "Gümüşhane", "Hakkâri", "Hatay", "Iğdır",
         "Isparta", "İstanbul", "İzmir", "Kahramanmaraş", "Karabük", "Karaman", "Kars", "Kastamonu", "Kayseri",
         "Kilis", "Kırıkkale", "Kırklareli", "Kırşehir", "Kocaeli", "Konya", "Kütahya", "Malatya", "Manisa",
         "Mardin", "Mersin", "Muğla", "Muş", "Nevşehir", "Niğde", "Ordu", "Osmaniye", "Rize", "Sakarya", "Samsun",
         "Siirt", "Sinop", "Sivas", "Şanlıurfa", "Şırnak", "Tekirdağ", "Tokat", "Trabzon", "Tunceli", "Uşak", "Van",
         "Yalova", "Yozgat", "Zonguldak"]
assert len(ILLER) == 81


def tr_lower(s):
    return (s or "").replace("İ", "i").replace("I", "ı").lower()


def fold(s):
    t = tr_lower(s)
    for a, b in (("ş", "s"), ("ı", "i"), ("ğ", "g"), ("ü", "u"), ("ö", "o"), ("ç", "c"), ("â", "a"), ("î", "i"), ("û", "u")):
        t = t.replace(a, b)
    return t.strip()


IL_ESLEME = {fold(i): i for i in ILLER}

# ---------- Tür -> grup ----------
TUR_TO_GRUP = {}
for grup, turler in {
    "Arkeoloji": ["Höyük", "Höyük / Arkeolojik Alan", "Antik Kent / Ören Yeri", "Antik Tiyatro", "Mozaik / Kalıntı",
                  "Kaya Kabartması / Tümülüs", "Kaya Kabartması / Yazıt", "Tümülüs / Dolmen"],
    "Kale ve Savunma": ["Kale", "Burç / Sur", "Şehir Kapısı"],
    "Müze": ["Müze"],
    "Dini ve Mezar": ["Cami", "Kilise / Manastır", "Medrese", "Külliye", "Minare", "Türbe / Mezar"],
    "Tarihi Yapı ve Çarşı": ["Han / Kervansaray", "Hamam", "Çarşı", "Tarihi Konak / Ev", "Çeşme / Sebil", "Köprü",
                             "Su Yapısı", "Kule / Saat Kulesi", "Tarihi Yapı (Diğer)", "Heykel / Anıt",
                             "Anıt / Yapı (belirsiz)", "Yerleşim / Kasaba"],
    "Doğa": ["Manzara Noktası", "Mağara", "Şelale", "Göl / Baraj", "Doğa (Nehir/Vadi)", "Doğa", "Park / Bahçe", "Tepe / Dağ"],
}.items():
    for t in turler:
        TUR_TO_GRUP[t] = grup

# Varsayılan olarak gizlenen "önemsiz" türler (Vikipedi sayfası ve Wikimedia fotoğrafı da yoksa)
# Bu türlerde fotoğraf yetmez, Vikipedi sayfası da gerekir (sokak çeşmeleri, Atatürk büstleri vb. liste kirletmesin)
SADECE_VIKI_TURLERI = {"Çeşme / Sebil", "Heykel / Anıt", "Anıt / Yapı (belirsiz)", "Diğer"}
DUSUK_ONEM_TURLERI = {"Höyük", "Höyük / Arkeolojik Alan", "Tepe / Dağ", "Tümülüs / Dolmen", "Çeşme / Sebil",
                      "Heykel / Anıt", "Anıt / Yapı (belirsiz)", "Diğer", "Yerleşim / Kasaba"}


def sure_dk(metin):
    t = (metin or "").lower().strip()
    if "değişken" in t or not t:
        return 30
    saat = "saat" in t
    sayilar = [float(x) for x in re.findall(r"\d+", t)]
    if not sayilar:
        return 30
    ort = sum(sayilar) / len(sayilar)
    return int(round(ort * (60 if saat else 1)))


def donem_normal(d):
    if not d:
        return ""
    ilk = d.split(",")[0].strip()
    t = tr_lower(ilk)
    kurallar = [
        (("neolit", "cilalı taş", "bakır", "kalkolit", "tarihöncesi", "chalcolit"), "Neolitik / Kalkolitik"),
        (("tunç",), "Tunç Çağı"),
        (("demir", "hitit", "asur", "early iron"), "Demir Çağı / Hitit-Asur"),
        (("helenist", "roma", "klasik antik", "antik yunan", "ilk çağ"), "Helenistik / Roma"),
        (("bizans", "erken orta çağ", "erken islam"), "Bizans / Erken İslam"),
        (("selçuklu", "orta çağ", "beylik"), "Selçuklu / Beylikler"),
        (("osmanlı",), "Osmanlı"),
        (("cumhuriyet",), "Cumhuriyet"),
    ]
    for anahtarlar, ad in kurallar:
        if any(a in t for a in anahtarlar):
            return ad
    return ""


def ilce_duzelt(d):
    if not d:
        return ""
    d = d.strip()
    if re.search(r"\bmerkez( ilçe)?\)?$", tr_lower(d)):
        return "Merkez"
    if d == d.upper() and any(c.isalpha() for c in d):
        return " ".join(w[:1].upper() + tr_lower(w[1:]) if w[:1] != "İ" else "İ" + tr_lower(w[1:]) for w in d.split())
    return d


def gorsel_temizle(url):
    if not url:
        return ""
    if url.startswith("/"):
        url = "https://kahvetabela.com" + url
    if "/api/wm-image?" in url:
        q = up.parse_qs(up.urlparse(url).query)
        if q.get("url"):
            url = q["url"][0]
    host = up.urlparse(url).netloc.lower()
    if GORSEL_HEPSINI_GOSTER:
        return url
    return url if host in ("upload.wikimedia.org", "commons.wikimedia.org") else ""


def wiki_duzelt(u):
    if u and u.count("(") > u.count(")"):
        u += ")" * (u.count("(") - u.count(")"))
    return u or ""


# ---------- Elle yapılan düzeltmeler (kahvetabela kimlikleriyle) ----------
CIFT_KAYIT_IDLER = {
    "5", "184", "4627", "305", "225", "490", "3560", "3434", "94", "13304", "4931", "5805", "87", "4389", "3053",
    "2425", "5836", "273", "779", "2960", "3066", "30816", "6134", "2863", "5975",
    "6", "osm-relation-7745955", "osm-way-989126381", "osm-way-748554782", "osm-way-1145126994", "1476",
    "osm-way-183688288",
}
TEKIL_OLMAYAN_IDLER = {
    "909", "3045", "32639", "41521", "41624", "996", "3281", "3282", "3284", "41582", "41608", "2924", "10767",
    "41515", "780", "1408", "1409", "7577", "41518", "41544", "2532",
}
AD_DUZELTME = {
    "224": "Büyük Buğday Hanı", "627": "Bakırcılar Çarşısı", "1229": "İhsanbey Kasteli", "1231": "Pişirici Kasteli",
    "3435": "Zeugma Kaya Mezarları", "10578": "Küçükkarakuyu Dolmen Mezarı",
    "28": "Reji Kilisesi (Aziz Petrus ve Aziz Pavlus Kilisesi)", "29": "Şanlıurfa Kurtuluş Müzesi",
    "1060": "Halfeti Batık Minare (Ulu Cami)", "1490": "Haleplibahçe Roma Hamamı", "2862": "Hemite Kaya Kabartması",
    "635": "Tellallar Çarşısı", "3177": "Şamrah Asur Kaya Kabartması", "999": "On Gözlü Köprü (Dicle Köprüsü)",
    "1010": "Eski Antakya Evleri", "10990": "Haron (Cehennem Kayıkçısı) Kabartması", "31121": "Züveroğlu Camii Çeşmesi",
    "829": "Eski Kahta Selçuklu Köprüsü (Şeytan Köprüsü)", "5903": "Turuş (Tharsa) Kaya Mezarları",
    "5978": "Fırat Arsameia'sı (Gerger)", "2685": "Sevdilli Hanı Kalıntıları",
    "896": "Savaşan Köyü Batık Minare", "4623": "Şanlıurfa Mutfak Müzesi",
}
OZEL_DUZELTME = {
    "7574": {"tur": "Antik Kent / Ören Yeri", "ziyaret_suresi": "1-2 saat", "ziyaret_dk": 90},
    "4487": {"district": "Silvan", "lat": 38.14306, "lon": 41.00197},
    "3991": {"lat": 36.220037, "lon": 36.183863},
    "41345": {"lat": 38.0623, "lon": 38.7982},
    "32556": {"lat": 37.062947, "lon": 37.169592},
    "224": {"tur": "Han / Kervansaray", "ziyaret_suresi": "20-40 dk", "ziyaret_dk": 30},
    "7899": {"tur": "Kale", "ziyaret_suresi": "45-90 dk", "ziyaret_dk": 68, "lat": 37.14585, "lon": 38.78365},
    "1368": {"tur": "Kale", "ziyaret_suresi": "45-90 dk", "ziyaret_dk": 68},
    "10289": {"tur": "Mağara", "ziyaret_suresi": "45-90 dk", "ziyaret_dk": 68},
    "4047": {"muzekart": "evet"},
    "2621": {"tur": "Yerleşim / Kasaba", "ziyaret_suresi": "2-3 saat", "ziyaret_dk": 150},
}


def norm_ad(s):
    t = re.sub(r"[^a-z0-9 ]", " ", fold(s))
    t = re.sub(r"(.)\1+", r"\1", t)
    return re.sub(r"\s+", " ", t).strip()


def muzekart_oku(yol):
    """muzekart_listesi.txt: her satır 'Yer adı' ya da 'İl; Yer adı' (ya da 'Yer adı; İl')."""
    if not os.path.exists(yol):
        return []
    sonuc = []
    for satir in open(yol, encoding="utf-8-sig").read().splitlines():
        satir = satir.strip()
        if not satir or satir.startswith("#"):
            continue
        parcalar = [x.strip() for x in re.split(r"[;\t|]", satir) if x.strip()]
        il, ad = "", parcalar[0]
        for x in parcalar:
            if fold(x) in IL_ESLEME:
                il = fold(IL_ESLEME[fold(x)])
        ad_p = [x for x in parcalar if fold(x) not in IL_ESLEME]
        if ad_p:
            ad = ad_p[0]
        sonuc.append({"ad": norm_ad(ad), "il": il, "satir": satir})
    return sonuc


def main():
    if not os.path.exists(GIRDI):
        print("HATA: girdi dosyası bulunamadı:", GIRDI)
        return 1
    with open(GIRDI, encoding="utf-8") as f:
        ham = json.load(f)

    # İsteğe bağlı: OpenStreetMap'ten gelen ek yerler (osm_tamamla.py çıktısı)
    osm_yol = os.path.join(os.path.dirname(os.path.abspath(GIRDI)), "gezi_veri_osm.json")
    if os.path.exists(osm_yol):
        with open(osm_yol, encoding="utf-8") as f:
            osm = json.load(f)
        ham = ham + osm
        print("OSM'den eklenen kayıt:", len(osm))

    kok_dizin = os.path.dirname(os.path.abspath(GIRDI))
    ek_yol = os.path.join(kok_dizin, "veri", "ek_yerler.json")
    if not os.path.exists(ek_yol):
        ek_yol = os.path.join(kok_dizin, "ek_yerler.json")
    if os.path.exists(ek_yol):
        with open(ek_yol, encoding="utf-8") as f:
            ek = json.load(f)
        ham = ham + ek
        print("Ek yerler dosyasından eklenen kayıt:", len(ek))
    mz_json = os.path.join(kok_dizin, "muzekart_temiz.json")
    if not os.path.exists(mz_json):
        mz_json = os.path.join(kok_dizin, "veri", "muzekart_temiz.json")
    mz_idler, mz_eksik = {}, []
    if os.path.exists(mz_json):
        with open(mz_json, encoding="utf-8") as f:
            for m in json.load(f):
                if m.get("mevcut_eslesme_id"):
                    mz_idler[str(m["mevcut_eslesme_id"])] = m
                else:
                    mz_eksik.append(m)
        for m in mz_eksik:
            ham.append({"id": "mzk-%s" % m["id"], "name": m["name"], "city": m["city"], "district": "",
                        "lat": m["lat"], "lon": m["lon"], "tur": m["tur"], "ziyaret_suresi": m.get("ziyaret_suresi") or "değişken",
                        "donem": "", "donem_kaynagi": "", "gizli": "", "gizli_sebep": "", "wikipedia_tr": "",
                        "wikidata_id": "", "image_url": "", "kaynak": "muzekart"})
        print("Müzekart: %d yer (eşleşen %d, listeye yeni eklenen %d)" % (len(mz_idler) + len(mz_eksik), len(mz_idler), len(mz_eksik)))

    muze_adlari = muzekart_oku(os.path.join(os.path.dirname(os.path.abspath(GIRDI)), "muzekart_listesi.txt"))

    cikti, bilinmeyen_il, kastel = [], Counter(), Counter()
    for r in ham:
        rid = str(r["id"])
        il = IL_ESLEME.get(fold(r.get("city", "")))
        if not il:
            bilinmeyen_il[r.get("city", "")] += 1
            il = (r.get("city") or "").title()
        tur = r.get("tur") or "Diğer"
        ad = (r.get("name") or "").strip()
        tip = (r.get("wikidata_tipi") or "")
        gizli, sebep = (r.get("gizli") or ""), (r.get("gizli_sebep") or "")

        # Tümülüs ile kaya kabartmasını ayır
        if tur == "Kaya Kabartması / Tümülüs":
            if re.search(r"tumulus|dolmen|anit mezar", fold(ad + " " + tip)):
                tur = "Tümülüs / Dolmen"
            else:
                tur = "Kaya Kabartması / Yazıt"

        sure = r.get("ziyaret_suresi") or "değişken"

        # Kasteller: Kale değil, yeraltı su yapısı
        if "kastel" in fold(ad) and il in ("Gaziantep", "Hatay", "Kilis"):
            tur, sure = "Su Yapısı", "15-30 dk"
            kastel[il] += 1

        # Elle işaretlenen kayıtlar
        if rid == "2844":
            gizli, sebep = "evet", "hatalı yorum kaydı"
        if fold(ad).startswith("bugor "):
            gizli, sebep = "evet", "Rusça harita adı"
        if rid in CIFT_KAYIT_IDLER:
            gizli, sebep = "evet", "çift kayıt"
        if rid in TEKIL_OLMAYAN_IDLER:
            gizli, sebep = "evet", "gezilecek tekil nokta değil"
        if rid in AD_DUZELTME:
            ad = AD_DUZELTME[rid]

        kayit = {
            "id": rid, "name": ad, "city": il, "district": ilce_duzelt(r.get("district")),
            "lat": r["lat"], "lon": r["lon"], "tur": tur, "ziyaret_suresi": sure, "ziyaret_dk": sure_dk(sure),
            "donem": donem_normal(r.get("donem")), "donem_kaynagi": r.get("donem_kaynagi") or "",
            "gizli": gizli, "gizli_sebep": sebep,
            "wikipedia_tr": wiki_duzelt(r.get("wikipedia_tr")), "wikidata_id": r.get("wikidata_id") or "",
            "image_url": gorsel_temizle(r.get("image_url")), "kaynak": r.get("kaynak") or "kahvetabela",
        }
        if rid in OZEL_DUZELTME:
            kayit.update(OZEL_DUZELTME[rid])
            if "ziyaret_suresi" in OZEL_DUZELTME[rid] and "ziyaret_dk" not in OZEL_DUZELTME[rid]:
                kayit["ziyaret_dk"] = sure_dk(kayit["ziyaret_suresi"])

        kayit["grup"] = TUR_TO_GRUP.get(kayit["tur"], "Diğer")

        # Önem: Vikipedi sayfası ve Wikimedia fotoğrafı olmayan "sıradan" türler varsayılan olarak gizlenir
        dusuk = kayit["tur"] in DUSUK_ONEM_TURLERI
        if kayit["tur"] == "Türbe / Mezar" and re.search(r"kabri|kabir|mezar", fold(ad)) and "turbe" not in fold(ad):
            dusuk = True
        if kayit["tur"] in SADECE_VIKI_TURLERI:
            kayit["onem"] = "" if kayit["wikipedia_tr"] else "dusuk"
        else:
            kayit["onem"] = "dusuk" if (dusuk and not kayit["wikipedia_tr"] and not kayit["image_url"]) else ""
        # OSM kaynaklı, Vikipedi/Wikidata kimliği olmayan sıradan kayıtlar varsayılan gizli
        if kayit["kaynak"] == "osm" and not kayit["wikipedia_tr"] and not kayit["wikidata_id"] and \
                kayit["tur"] in ("Antik Kent / Ören Yeri", "Türbe / Mezar", "Köprü", "Su Yapısı", "Diğer", "Cami",
                                 "Tarihi Konak / Ev", "Kilise / Manastır", "Çeşme / Sebil"):
            kayit["onem"] = "dusuk"
        if kayit["kaynak"] == "ek_yer" or rid == "2621":
            kayit["onem"] = ""
        cikti.append(kayit)

    # Müzekart (kimlik eşleşmesi)
    if mz_idler or mz_eksik:
        for k in cikti:
            if k["id"] in mz_idler or k["kaynak"] == "muzekart":
                k["muzekart"] = "evet"
                if k.get("onem") == "dusuk":
                    k["onem"] = ""
                if k["gizli"] == "evet" and k["gizli_sebep"] not in ("çift kayıt", "hatalı yorum kaydı"):
                    k["gizli"], k["gizli_sebep"] = "", ""
        print("Müzekart işaretli:", sum(1 for k in cikti if k.get("muzekart")),
              "| bunlardan gizli kalan:", sum(1 for k in cikti if k.get("muzekart") and k["gizli"] == "evet"))

    # Müzekart eşleştirme (liste dosyası varsa)
    if muze_adlari:
        eslesen = set()
        for k in cikti:
            if k["tur"] not in ("Müze", "Antik Kent / Ören Yeri", "Kale", "Kilise / Manastır", "Külliye",
                                "Han / Kervansaray", "Tarihi Konak / Ev", "Hamam", "Mozaik / Kalıntı",
                                "Antik Tiyatro", "Höyük", "Höyük / Arkeolojik Alan", "Cami", "Türbe / Mezar",
                                "Mağara", "Tarihi Yapı (Diğer)", "Su Yapısı", "Çarşı", "Medrese"):
                continue
            a = norm_ad(k["name"])
            for m in muze_adlari:
                if m["il"] and fold(k["city"]) != m["il"]:
                    continue
                if a == m["ad"] or (len(a) > 5 and len(m["ad"]) > 5 and (a in m["ad"] or m["ad"] in a)):
                    k["muzekart"] = "evet"
                    k["gizli"], k["gizli_sebep"] = ("", "") if k["gizli_sebep"] in ("", "hatalı yorum kaydı") and k["gizli"] != "evet" else (k["gizli"], k["gizli_sebep"])
                    if k.get("onem") == "dusuk":
                        k["onem"] = ""
                    eslesen.add(m["satir"])
                    break
        yok = [m["satir"] for m in muze_adlari if m["satir"] not in eslesen]
        print("Müzekart listesi: %d satır, %d eşleşti" % (len(muze_adlari), len(eslesen)))
        if yok:
            with open(os.path.join(os.path.dirname(CIKTI), "muzekart_eslesmeyen.txt"), "w", encoding="utf-8") as f:
                f.write("\n".join(yok))
            print("Eşleşmeyen %d satır -> muzekart_eslesmeyen.txt" % len(yok))

    # Google Haritalar puan ve yorum sayıları (google_puanlar.json varsa ekle)
    gp_yol = os.path.join(kok_dizin, "google_puanlar.json")
    if not os.path.exists(gp_yol):
        gp_yol = os.path.join(kok_dizin, "veri", "google_puanlar.json")
    if os.path.exists(gp_yol):
        with open(gp_yol, encoding="utf-8") as f:
            gp_veri = json.load(f)
        gp_n = 0
        for k in cikti:
            kay = gp_veri.get(k["id"])
            if kay and kay.get("durum") == "ok" and kay.get("puan") and kay.get("oy"):
                k["google_puan"] = round(float(kay["puan"]), 1)
                k["google_oy"] = int(kay["oy"])
                k["google_skor"] = float(kay.get("skor") or k["google_puan"])
                gp_n += 1
        print("Google puanı eklenen kayıt:", gp_n)

    gorunen = [k for k in cikti if k["gizli"] != "evet" and k["onem"] != "dusuk"]
    diger = [k for k in cikti if k["gizli"] == "evet" or k["onem"] == "dusuk"]

    os.makedirs(os.path.dirname(CIKTI), exist_ok=True)
    with open(CIKTI, "w", encoding="utf-8") as f:
        json.dump(gorunen, f, ensure_ascii=False, separators=(",", ":"))
    with open(CIKTI_DIGER, "w", encoding="utf-8") as f:
        json.dump(diger, f, ensure_ascii=False, separators=(",", ":"))

    try:
        sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
        import kume as _kume
        kumeler = _kume.kume_kayitlari(cikti)
        with open(os.path.join(os.path.dirname(CIKTI), "kumeler.json"), "w", encoding="utf-8") as f:
            json.dump(kumeler, f, ensure_ascii=False, separators=(",", ":"))
        print("Yürünebilir küme:", len(kumeler), "| kümelenen yer:", sum(c["n"] for c in kumeler))
    except ImportError:
        print("UYARI: kume.py bulunamadı, kümeler üretilmedi")

    gizli_n = sum(1 for k in cikti if k["gizli"] == "evet")
    dusuk_n = sum(1 for k in cikti if k["gizli"] != "evet" and k["onem"] == "dusuk")
    print("Toplam kayıt:", len(cikti))
    print("Gizli:", gizli_n, "| Önemsiz (varsayılan gizli):", dusuk_n, "| Varsayılan görünen:", len(gorunen))
    print("Wikimedia fotoğrafı olan:", sum(1 for k in cikti if k["image_url"]),
          "| Vikipedi linki olan:", sum(1 for k in cikti if k["wikipedia_tr"]))
    print("Kastel kuralı uygulanan:", dict(kastel))
    if bilinmeyen_il:
        print("UYARI tanınmayan il adları:", dict(bilinmeyen_il))
    print("Görünen yer, il bazında (ilk 12):", Counter(k["city"] for k in gorunen).most_common(12))
    print("Görünen, tür bazında:", Counter(k["tur"] for k in gorunen).most_common(12))
    print("Dosya:", CIKTI, "(%.2f MB)" % (os.path.getsize(CIKTI) / 1048576),
          "|", CIKTI_DIGER, "(%.2f MB)" % (os.path.getsize(CIKTI_DIGER) / 1048576))
    return 0


if __name__ == "__main__":
    kod = 1
    try:
        kod = main()
    except Exception:
        import traceback
        traceback.print_exc()
    if sys.stdin and sys.stdin.isatty():
        input("\nKapatmak için Enter'a bas...")
    sys.exit(kod)
