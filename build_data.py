# -*- coding: utf-8 -*-
"""
Gezi Planlayıcı veri hazırlayıcı (81 il)

Girdi : ../gezi_veri_turkiye.json   (gezi_veri_hazirla.py üretir)
Çıktı : data/yerler.json            (site sadece bunu okur)

Çift tıkla çalıştırabilirsin. Başka bir girdi dosyası vermek istersen:
    python build_data.py yol/dosya.json
"""
import hashlib, json, math, os, re, sys, urllib.parse as up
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


def ilce_duzelt(d, city=""):
    if not d:
        return ""
    d = re.sub(r"\s+district$", "", d.strip(), flags=re.I).strip()
    fl = fold(d)
    if fl in ("prince islands", "princes islands", "princes' islands", "adalar"):
        return "Adalar"
    if fl in ("marmara ereglisi", "marmaraereglisi"):
        return "Marmaraereğlisi"
    if fl in ("central", "merkez ilce"):
        return "Merkez"
    if re.search(r"\bmerkez(i| ilçe)?\)?$", tr_lower(d)):
        return "Merkez"
    if city and fl == fold(city):
        return "Merkez"
    if d == d.upper() and any(c.isalpha() for c in d):
        return " ".join(w[:1].upper() + tr_lower(w[1:]) if w[:1] != "İ" else "İ" + tr_lower(w[1:]) for w in d.split())
    return d


def _nokta_poligonda(lon, lat, ring):
    inside = False
    n = len(ring)
    if n < 3:
        return False
    j = n - 1
    for i in range(n):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if ((yi > lat) != (yj > lat)) and (lon < (xj - xi) * (lat - yi) / ((yj - yi) or 1e-12) + xi):
            inside = not inside
        j = i
    return inside


def eksik_ilceleri_doldur(cikti):
    """ADM2.geojson ilçe sınırlarını kullanarak ilçe bilgisi boş kayıtlara ilçe atar."""
    adm2_yol = r"C:\Users\Kahveci\projeler\local-radar\sinir_verisi\ADM2.geojson"
    if not os.path.exists(adm2_yol):
        return 0
    try:
        with open(adm2_yol, encoding="utf-8") as f:
            gj = json.load(f)
    except Exception:
        return 0

    poligonlar = []
    for feat in gj.get("features", []):
        ad = ((feat.get("properties") or {}).get("shapeName") or "").strip()
        geom = feat.get("geometry") or {}
        gtype = geom.get("type")
        coords = geom.get("coordinates") or []
        parts = [coords] if gtype == "Polygon" else (coords if gtype == "MultiPolygon" else [])
        for part in parts:
            if not part or not part[0]:
                continue
            outer = part[0]
            xs = [pt[0] for pt in outer]
            ys = [pt[1] for pt in outer]
            holes = part[1:] if len(part) > 1 else []
            poligonlar.append((min(xs), min(ys), max(xs), max(ys), outer, holes, ad))

    doldurulan = 0
    for k in cikti:
        if k.get("district"):
            continue
        lat, lon = k.get("lat"), k.get("lon")
        if not isinstance(lat, (int, float)) or not isinstance(lon, (int, float)):
            continue
        for minx, miny, maxx, maxy, outer, holes, ad in poligonlar:
            if minx <= lon <= maxx and miny <= lat <= maxy and _nokta_poligonda(lon, lat, outer):
                if any(_nokta_poligonda(lon, lat, h) for h in holes):
                    continue
                ilce_ad = ilce_duzelt(ad, k.get("city", ""))
                if ilce_ad:
                    k["district"] = ilce_ad
                    doldurulan += 1
                break
    print(f"ADM2 sınırlarından boş ilçe doldurulan kayıt: {doldurulan}")
    return doldurulan


def gorsel_temizle(url):
    if not url:
        return ""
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


# ---------- Elle yapılan düzeltmeler ----------
CIFT_KAYIT_IDLER = {
    "5", "184", "4627", "305", "225", "490", "3560", "3434", "94", "13304", "4931", "5805", "87", "4389", "3053",
    "2425", "5836", "273", "779", "2960", "3066", "30816", "6134", "2863", "5975",
    "6", "osm-relation-7745955", "osm-way-989126381", "osm-way-748554782", "osm-way-1145126994", "1476",
    "osm-way-183688288", "4105",
    "1936", "osm-node-4352704449", "osm-way-931323702", "mzk-140", "4723", "4569", "31018",
    "osm-node-14269313022", "7592", "1507", "8526", "33775", "615", "10227", "7953", "8", "3460",
    "osm-node-6653655071",
    "osm-way-1193077391", "5490", "5931", "30937", "30938", "5857", "5234",
    "1031", "5979", "4968", "1606", "3114", "5111", "5852", "osm-way-234158577",
    "osm-way-1430156072", "202", "1896", "4301", "5507", "4382", "osm-way-173068031",
    "osm-way-1340311843", "61", "2859", "187", "3192", "144", "4843", "71",
    "60", "3063", "osm-node-14133293511", "235", "osm-way-870506937", "6128",
    "4837", "227", "4684", "3824", "4614", "osm-way-1238848505", "osm-way-540407678",
    "5096", "3882", "4567", "4732", "7905",
}
TEKIL_OLMAYAN_IDLER = {
    "909", "3045", "32639", "41521", "41624", "996", "3281", "3282", "3284", "41582", "41608", "2924", "10767",
    "41515", "780", "1408", "1409", "7577", "41518", "41544", "2532",
    "41478", "41473", "41467", "41530", "1073", "osm-way-1245813908",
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
    "1411": "Athena Tapınağı", "7622": "Ihlara Vadisi", "1329": "Karatepe-Aslantaş Açık Hava Müzesi",
    "10914": "Silivrikapı Hipojesi",
    "4047": "Şanlıurfa Arkeoloji Müzesi",
    "4330": "Erzurum Müzesi",
    "4804": "Efes Antik Kenti",
    "4840": "Alabanda Örenyeri",
    "7875": "Hierapolis Antik Kenti",
}
OZEL_DUZELTME = {
    # Kültür Portalı, lokomotif sergisinin Behiçbey adresini listeliyor.
    "4148": {"district": "Yenimahalle", "lat": 39.9424637, "lon": 32.7727586},
    "4060": {"lat": 40.3472633, "lon": 27.9534779},
    "4330": {"lat": 39.90335, "lon": 41.27744},
    "4804": {"tur": "Antik Kent / Ören Yeri", "lat": 37.9409263, "lon": 27.3414579},
    "4840": {"lat": 37.5919083, "lon": 27.9849756},
    # UNESCO, Hierapolis-Pamukkale Dünya Mirası alanı.
    "7875": {"tur": "Antik Kent / Ören Yeri", "lat": 37.92389, "lon": 29.12333, "muzekart": "evet"},
    # MEB Okul Dışı Öğrenme Ortamları, Myra Örenyeri ziyaretçi konumu.
    "4848": {"lat": 36.25868290, "lon": 29.98523561},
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
    "4057": {"muzekart": "evet"},
    "2621": {"tur": "Yerleşim / Kasaba", "ziyaret_suresi": "2-3 saat", "ziyaret_dk": 150},
    "4625": {"lat": 37.144258, "lon": 38.79277},
}

RUSCA_AD_DUZELTME = {
    "35102": "Küçük Katranlı Dağı",
    "35106": "Büyük İkiz Dağı",
    "36338": "Çiftlik Tepesi",
    "36340": "İnkılap Tepesi",
    "34794": "Hallaçmansur Dağı",
    "34913": "Korçik Dağı",
    "35176": "Arat Dağı",
    "35307": "Zerdüşvin Dağı",
    "36173": "Alaklıtepe",
    "36206": "Şenzeri Dağı",
    "36208": "Sarnıç Dağı",
    "36348": "Algvnet Dağı",
    "34504": "Şifiri Dağı",
    "35357": "Darat Dağı",
    "35358": "Mevuz Dağı",
    "35359": "Tabura Dağı",
    "35372": "Sivritepe",
    "35473": "Serdi Dağı",
    "39369": "Nakaba Hacıresumu Dağı",
    "35282": "Cebel Çümerli Dağı",
    "35286": "Mareş Dağı",
    "36421": "Baytarlı Tepesi",
    "36526": "Büyük Dağ",
    "36537": "Aladağ",
    "36538": "Muğruşems Dağı",
    "36541": "Raşit Dağı",
    "39850": "Acarköy Tepesi",
    "34162": "Sinek Dağı",
    "35051": "Çelibeşan Dağı",
    "34453": "Mamemusa Dağı",
    "34911": "Karntazo Dağı",
    "35305": "Kuhitala Dağı",
    "40523": "Alandaşdüzü Yaylası",
    "35300": "Çiyareşk Dağı",
    "32944": "Pertavin Dağı",
    "34390": "Sasa Dağı",
    "35337": "Çiyanellah Mevkii",
    "40530": "El-Cezire Platosu",
}


def norm_ad(s):
    t = re.sub(r"[^a-z0-9 ]", " ", fold(s))
    t = re.sub(r"(.)\1+", r"\1", t)
    return re.sub(r"\s+", " ", t).strip()


EN_TR_TERIMLER = (
    ("open air museum", "acik hava muzesi"),
    ("underground city", "yeralti sehri"),
    ("city gate", "sehir kapisi"),
    ("rock shelter", "kaya siginagi"),
    ("ancient city", "antik kenti"),
    ("caravanserai", "kervansarayi"),
    ("monastery", "manastiri"),
    ("waterfall", "selalesi"),
    ("fortress", "kalesi"),
    ("castle", "kalesi"),
    ("museum", "muzesi"),
    ("mosque", "camii"),
    ("church", "kilisesi"),
    ("caves", "magaralari"),
    ("cave", "magarasi"),
    ("theatre", "tiyatrosu"),
    ("theater", "tiyatrosu"),
    ("bridge", "koprusu"),
    ("cistern", "sarnici"),
    ("palace", "sarayi"),
    ("tower", "kulesi"),
    ("tomb", "turbesi"),
    ("bath", "hamami"),
    ("ruins", "oren yeri"),
    ("house", "evi"),
    ("inn", "hani"),
)
EN_TR_RE = re.compile(r"\b(" + "|".join(re.escape(k) for k, _ in EN_TR_TERIMLER) + r")\b")
EN_TR_MAP = dict(EN_TR_TERIMLER)

JENERIK_TEK_ADLAR = {
    "roma hamami", "roma hamam", "tiyatro", "tiyatrosu", "antik tiyatro", "kale", "kalesi",
    "cami", "camii", "kilise", "kilisesi", "magara", "magarasi", "kopru", "koprusu",
    "hamam", "hamami", "han", "hani", "muze", "muzesi", "sarnic", "sarnici", "turbe",
    "turbesi", "kule", "kulesi", "antik kent", "oren yeri", "cesme", "cesmesi",
    "kilise kalintisi", "kaya mezari", "kaya mezarlari",
}
AYIRICI_KELIMELER = {
    "nekropol", "nekropolu", "nekropolisi", "nekropole", "akropol", "akropolu", "akropolisi", "akropolis",
    "kapi", "kapisi", "sarnic", "sarnici", "hamam", "hamami", "stadyum", "stadyumu",
    "bazilika", "bazilikasi", "basilica", "kopru", "koprusu", "sadirvan", "sadirvani",
    "bostan", "cesme", "cesmesi", "kuzey", "guney", "bati", "dogu", "kule", "kulesi",
    "burc", "burcu", "villa", "fresk", "freski", "mezar", "mezari", "mezarlari",
    "magara", "magarasi", "bastion", "watchtower", "cistern", "zisterne", "sarkophag",
    "felsengrab", "heroon", "pfeiler", "wachturm", "surlari", "suru", "kuleleri",
    "mescid", "mescidi", "camisi", "camii", "cami",
    "kosk", "kosku", "palas", "saray", "sarayi", "havuz", "havuzu", "tiyatro", "tiyatrosu", "amfitiyatrosu",
}
JENERIK_DEDUP_KELIMELER = {
    "kale", "kalesi", "muze", "muzesi", "antik", "kenti", "kent", "oren", "yeri", "orenyeri",
    "yeralti", "sehri", "sehir", "cami", "camii", "camisi", "kilise", "kilisesi", "manastir",
    "manastiri", "magara", "magarasi", "magaralari", "hamam", "hamami", "han", "hani",
    "kopru", "koprusu", "sarnic", "sarnici", "turbe", "turbesi", "kule", "kulesi", "park",
    "parki", "selale", "selalesi", "kapi", "kapisi", "tiyatro", "tiyatrosu", "hisar",
    "hisari", "ev", "evi", "konak", "konagi", "acik", "hava", "acikhava", "belediyesi",
    "tarihi", "etnografya", "arkeoloji", "arkeolojik", "milli", "eski", "yeni", "ve", "ile",
    "kaya", "siginagi", "siginak", "folklorik", "kervansaray", "kervansarayi", "fabrika",
    "fabrikasi", "seramik", "porselen", "stadyum", "bostan", "sadirvan", "sadirvani",
    "sanat", "demokrasi", "kultur", "ani", "binasi", "kapali",
    "trail", "start", "point", "outer", "wall", "buildings", "and",
}


def norm_cift_ad(ad):
    t = re.sub(r"[^a-z0-9 ]", " ", fold(ad))
    t = EN_TR_RE.sub(lambda m: EN_TR_MAP[m.group(1)], t)
    t = re.sub(r"\s+", " ", t).strip()
    ns = re.sub(r"(.)\1+", r"\1", t.replace(" ", ""))
    return t, ns


def _dist_km(a, b):
    p1, p2 = math.radians(a["lat"]), math.radians(b["lat"])
    dp, dl = p2 - p1, math.radians(b["lon"] - a["lon"])
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2.0 * 6371.0 * math.asin(math.sqrt(h))


def _gmaps_koord(gp_kay):
    m = re.search(r"!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)", (gp_kay or {}).get("gmaps_url") or "")
    return (float(m.group(1)), float(m.group(2))) if m else (None, None)


GOOGLE_DOGRULANMIS = {
    # Kompleksin veya örenyerinin kartını ana ziyaret noktasına bağla.
    "90": "ChIJYw5gNEJsvhQRcRzUhvXx1Cs",  # Bodrum Kalesi ve Sualtı Arkeoloji Müzesi
    "4047": "ChIJ-bxaI6VxNBUR2AVvlSGSKcA",  # Şanlıurfa Arkeoloji Müzesi
    "4060": "ChIJw3on-WvTtRQRlWd87bfxSzY",  # Bandırma Arkeoloji Müzesi
    "4330": "ChIJu_ykIVVfbkARZdo1Ak9Vd2U",  # Erzurum Müzesi
    "4804": "ChIJRwSz8EitvhQR-LYkCYrx-9A",  # Efes Antik Kenti
    "4840": "ChIJ0e5pOqYnvxQRff_SZ0QlocQ",  # Alabanda Örenyeri
    "7875": "ChIJ9w9lP8QRxxQRCKJKEFgDyiY",  # Hierapolis Antik Kenti
    # Adres ve kapsamı Google kartında doğrulanan Müzekart noktaları.
    "412": "ChIJz4Po2onPuBQRzMTPW-kHn5g",  # Nysa
    "452": "ChIJUyT7mrqMuxQR4XBIFVyGnqo",  # Teos
    "4333": "ChIJa9AjYwS3fUARnQCzgtFPqpI",  # Tokat Atatürk Evi
    "4713": "ChIJq6q6oitVg0ARzdNbTobor1E",  # Safranbolu Kent Tarih Müzesi
    "4810": "ChIJo6L7LUdRuBQRlgZXLDcbm60",  # Sardes
    "4836": "ChIJudygaDSFwxQRn0ixFR04RS4",  # Perge
    "4848": "ChIJJ4_c9XDywRQRkvMbfox4qHQ",  # Myra
    "4910": "ChIJQdwgfuEnwhQRcVpDJgbQMC4",  # Limyra
    "4935": "ChIJC6kmgP42wBQRAe4gDAUD6g4",  # Pınara
    "6136": "ChIJA50aoZD4uRQRFRtp8SsklPw",  # Bergama Akropolü
    "7586": "ChIJOam7IwGMwxQRY8hKqb5xIlE",  # Termessos
    "osm-node-5227841264": "ChIJp4RjNfGNzhQRIkRLCUpAtOE",  # Midas Yazılıkaya
    "osm-way-692162182": "ChIJh-OsLZSGMRUR6IPaLI4d7HA",  # Zeugma
    # Bu kart yanlışlıkla Hasan Efendi Çeşmesi'ne bağlanmıştı.
    "osm-way-1568025382": "ChIJ3wK85ngvsxQRTb899JRHgmE",
    "ek-edirne-selimiye-camii": "ChIJlbOvxnUvsxQReyK2HRS8dUU",
    "ek-antep-hayvanat-bahcesi": "ChIJQUzuq4PkMRURPgDnCuBk7U4",
}
# Bu kartlar doğrudan açılarak ad, adres ve yorum sayısı kontrol edildi.
GOOGLE_DOGRULANMIS_CID = {
    "367": ("6045954504703700348", "St. Jean Kilisesi"),
    "7913": ("11486359621596647204", "Tarihi Roma Hamamı"),
    "ek-urfa-eyup-makami": ("11810423486393592733", "Hz. Eyyub (A.S.) Sabır Makamı"),
}
GOOGLE_YANLIS_ESLESMELER = {
    # Örenyerinin ikinci Google kartı Varius Hamamı'nı temsil etmiyor.
    "7898": "ChIJzZejNgStvhQRj9kpexms7O8",
}
GOOGLE_PUAN_ALANLARI = ("google_puan", "google_oy", "google_skor", "google_place_id", "google_cid")
GOOGLE_PLACE_ID_RE = re.compile(r"[A-Za-z0-9_-]+")


def google_yer_imzasi(yer):
    alanlar = ("id", "name", "city", "district", "lat", "lon", "tur")
    degerler = json.dumps([yer.get(alan) for alan in alanlar], ensure_ascii=False)
    return hashlib.sha256(degerler.encode("utf-8")).hexdigest()


def places_kimliklerini_isle(yerler, kayitlar):
    """Aynı güncel kayıt için onaylanan kimliği, eski puanı taşımadan ekler."""
    mevcut_sahipler = {
        yer["google_place_id"] for yer in yerler if yer.get("google_place_id")
    }
    adaylar = []
    for yer in yerler:
        kayit = kayitlar.get(str(yer["id"]), {})
        pid = kayit.get("place_id") or ""
        if (kayit.get("durum") == "dogrulandi" and GOOGLE_PLACE_ID_RE.fullmatch(pid)
                and kayit.get("imza") == google_yer_imzasi(yer)
                and not (yer.get("google_place_id") or yer.get("google_cid"))):
            adaylar.append((yer, pid))

    sayac = Counter(pid for _, pid in adaylar)
    eklenen = 0
    for yer, pid in adaylar:
        if sayac[pid] != 1 or pid in mevcut_sahipler:
            continue
        for alan in ("google_puan", "google_oy", "google_skor"):
            yer.pop(alan, None)
        yer["google_place_id"] = pid
        eklenen += 1
    return eklenen


def google_kimlik(kayit):
    url = up.urlsplit(kayit.get("gmaps_url") or "")
    if url.scheme != "https" or url.hostname not in {"www.google.com", "maps.google.com"}:
        return "", "", ""
    params = up.parse_qs(url.query)
    pid = (params.get("query_place_id") or [""])[0]
    cid = (params.get("cid") or [""])[0]
    if "/maps/place/" in url.path:
        url_yol = up.unquote(url.path)
        m = re.search(r"!\d+s(ChIJ[\w-]+)", url_yol)
        pid = m[1] if m else pid
        ftid = re.search(r"!1s0x[\da-f]+:0x([\da-f]+)", url_yol, re.I)
        if ftid:
            cid = str(int(ftid[1], 16))
    pid = pid if re.fullmatch(r"[A-Za-z0-9_-]+", pid) else ""
    cid = cid if re.fullmatch(r"\d+", cid) else ""
    return pid, cid, pid or cid


def _google_kimlik_gruplari(kayitlar):
    """Aynı kartta gözlenen Place ID ile CID'yi aynı gruba bağlar."""
    ebeveyn = {}

    def kok(kimlik):
        ebeveyn.setdefault(kimlik, kimlik)
        while ebeveyn[kimlik] != kimlik:
            kimlik = ebeveyn[kimlik]
        return kimlik

    satirlar = []
    for yer, puan, pid, cid in kayitlar:
        kimlikler = [k for k in (("pid", pid), ("cid", cid)) if k[1]]
        if not kimlikler:
            continue
        ilk = kimlikler[0]
        ilk_kok = kok(ilk)
        if len(kimlikler) == 2:
            ebeveyn[kok(kimlikler[1])] = ilk_kok
        satirlar.append((ilk, yer, puan, pid))

    gruplar = {}
    for kimlik in ebeveyn:
        gruplar.setdefault(kok(kimlik), ([], []))[0].append(kimlik)
    for kimlik, yer, puan, pid in satirlar:
        gruplar[kok(kimlik)][1].append((yer, puan, pid))
    return gruplar.values()


def google_eslesmelerini_denetle(yerler, puanlar, adaylar):
    """Aynı Google kartının puanını yalnızca doğrulanabilen mekâna bağla."""
    kimlik_kayitlari = []
    incelenen = set()
    cakisan_onaylilar = set()
    onayli_cid_idleri = {cid: yid for yid, (cid, _) in GOOGLE_DOGRULANMIS_CID.items()}
    onayli_pid_idleri = {pid: yid for yid, pid in GOOGLE_DOGRULANMIS.items()}
    for yer in yerler:
        yid = yer["id"]
        onayli = GOOGLE_DOGRULANMIS.get(yid)
        cid_kaydi = GOOGLE_DOGRULANMIS_CID.get(yid)
        if cid_kaydi:
            yer["google_cid"] = cid_kaydi[0]
            incelenen.add(yid)
        if onayli:
            yer["google_place_id"] = onayli
            incelenen.add(yid)
        puan = puanlar.get(yid)
        if not puan or puan.get("durum") != "ok":
            continue
        pid, cid, _ = google_kimlik(puan)
        if GOOGLE_YANLIS_ESLESMELER.get(yid) == pid:
            del puanlar[yid]
            incelenen.add(yid)
            continue
        if (onayli and pid != onayli) or (cid_kaydi and cid != cid_kaydi[0]):
            del puanlar[yid]
            continue
        if pid or cid:
            kimlik_kayitlari.append((yer, puan, pid, cid))

    for kimlikler, grup in _google_kimlik_gruplari(kimlik_kayitlari):
        onaylilar = {
            yid for tur, deger in kimlikler
            if (yid := (onayli_pid_idleri if tur == "pid" else onayli_cid_idleri).get(deger))
        }
        onayli_id = next(iter(onaylilar)) if len(onaylilar) == 1 else None
        if len(onaylilar) > 1:
            cakisan_onaylilar.update(onaylilar)
        if onayli_id is not None:
            secenekler = [puan for _, puan, _ in grup if puan.get("puan") and puan.get("oy")]
            if secenekler:
                puanlar[onayli_id] = max(secenekler, key=lambda p: (p.get("tarih") or "", p["oy"]))
        elif not onaylilar and len(grup) == 1:
            yer, puan, place_id = grup[0]
            lat, lon = _gmaps_koord(puan)
            if lat is None or _dist_km(yer, {"lat": lat, "lon": lon}) <= 2:
                if place_id and yer["id"] not in GOOGLE_DOGRULANMIS:
                    yer["google_place_id"] = place_id
                continue
        elif not onaylilar:
            ayni_ad = [
                yer for yer, puan, _ in grup if puan.get("kaynak_ad")
                and norm_cift_ad(yer["name"])[1] == norm_cift_ad(puan["kaynak_ad"])[1]
                and yer.get("gizli") != "evet" and yer.get("onem") != "dusuk"
                and float(puan.get("mesafe_m") or 0) <= 2000
            ]
            onayli_id = ayni_ad[0]["id"] if len(ayni_ad) == 1 else None

        for yer, puan, place_id in grup:
            yid = yer["id"]
            if yid == onayli_id:
                if place_id:
                    yer["google_place_id"] = place_id
            else:
                puanlar.pop(yid, None)
                incelenen.add(yid)

    for yer in yerler:
        if yer["id"] in cakisan_onaylilar:
            yer.pop("google_place_id", None)
            yer.pop("google_cid", None)

    for yid, pid in GOOGLE_DOGRULANMIS.items():
        if yid in cakisan_onaylilar:
            continue
        if yid not in puanlar or puanlar[yid].get("durum") != "ok":
            aday = next((a for a in adaylar.get(yid, {}).get("adaylar", [])
                         if google_kimlik(a)[0] == pid and a.get("puan") and a.get("oy")), None)
            if aday:
                puanlar[yid] = {**aday, "durum": "ok"}
    for yid, (cid, ad) in GOOGLE_DOGRULANMIS_CID.items():
        if yid in cakisan_onaylilar or puanlar.get(yid, {}).get("durum") == "ok":
            continue
        aday = next((a for a in adaylar.get(yid, {}).get("adaylar", [])
                     if google_kimlik(a)[1] == cid
                     and fold(a.get("ad")) == fold(ad) and not a.get("ticari")
                     and a.get("puan") and a.get("oy")), None)
        if aday:
            puanlar[yid] = {**aday, "durum": "ok"}
    return incelenen


def google_puanlarini_isle(yerler, puanlar, adaylar):
    for yer in yerler:
        for alan in GOOGLE_PUAN_ALANLARI:
            yer.pop(alan, None)
    incelenen = google_eslesmelerini_denetle(yerler, puanlar, adaylar)
    islenen = 0
    for yer in yerler:
        puan = puanlar.get(yer["id"])
        if puan and puan.get("durum") == "ok" and puan.get("puan") and puan.get("oy"):
            yer["google_puan"] = round(float(puan["puan"]), 1)
            yer["google_oy"] = int(puan["oy"])
            yer["google_skor"] = float(puan.get("skor") or yer["google_puan"])
            islenen += 1
    return incelenen, islenen


def ayni_yer_mi(a, b, dist_km, gp_veri):
    if {a["id"], b["id"]} == {"4848", "4958"}:
        # Myra Örenyeri ile örenyerinin içindeki antik tiyatro ayrı duraklardır.
        return False
    norm_a, ns_a = norm_cift_ad(a["name"])
    norm_b, ns_b = norm_cift_ad(b["name"])
    if not norm_a or not norm_b:
        return False

    nums_a = re.findall(r"(?:\d+|\b(?:i|ii|iii|iv|v|vi|vii|viii|ix|x)\b)", norm_a)
    nums_b = re.findall(r"(?:\d+|\b(?:i|ii|iii|iv|v|vi|vii|viii|ix|x)\b)", norm_b)
    if (nums_a or nums_b) and set(nums_a) != set(nums_b):
        return False

    # Kural 1: 2.5 km icinde birebir / bosluksuz ayni normalize ad
    if norm_a not in JENERIK_TEK_ADLAR and len(ns_a) >= 5 and (norm_a == norm_b or ns_a == ns_b) and dist_km <= 2.5:
        return True

    # Kural 2: Ayni Google Maps kaynagi + uyumlu grup + yakin mesafe + ortak ozel ad
    ga = gp_veri.get(a["id"])
    gb = gp_veri.get(b["id"])
    if not (ga and gb and ga.get("durum") == "ok" and gb.get("durum") == "ok"):
        return False
    if int(ga.get("oy") or 0) < 5 or int(gb.get("oy") or 0) < 5:
        return False
    if not ga.get("kaynak_ad") or fold(ga.get("kaynak_ad")) != fold(gb.get("kaynak_ad")):
        return False
    if ga.get("puan") != gb.get("puan") or ga.get("oy") != gb.get("oy"):
        return False
    if dist_km > 1.5:
        return False

    grp_a, grp_b = a.get("grup"), b.get("grup")
    grp_ok = (
        grp_a == grp_b
        or {grp_a, grp_b} <= {"Dini ve Mezar", "Müze"}
        or ({grp_a, grp_b} <= {"Arkeoloji", "Doğa"} and any(w in (norm_a + " " + norm_b) for w in ("magara", "siginag", "siginagi")))
        or ({grp_a, grp_b} <= {"Müze", "Tarihi Yapı ve Çarşı"} and any(w in (norm_a + " " + norm_b) for w in ("park", "parki", "muze", "muzesi", "konak", "konagi", "fabrika", "fabrikasi")))
    )
    if not grp_ok:
        return False

    wa = set(norm_a.split())
    wb = set(norm_b.split())
    for k1, k2 in (("acik", "kapali"), ("kucuk", "buyuk")):
        if (k1 in wa and k2 in wb) or (k2 in wa and k1 in wb):
            return False
    city_w = set(norm_cift_ad(a.get("city", ""))[0].split()) | set(norm_cift_ad(a.get("district", ""))[0].split())
    gen_w = JENERIK_DEDUP_KELIMELER | city_w

    ta = {w for w in wa if len(w) >= 3 and w not in gen_w}
    tb = {w for w in wb if len(w) >= 3 and w not in gen_w}

    # Ayni koordinatta salt alan + ana tiyatro (ör. Aspendos + Aspendos Antik Tiyatrosu)
    if dist_km <= 0.1 and (ta | tb):
        sa = {w for w in wa if w not in ("antik", "tiyatro", "tiyatrosu") and w not in city_w}
        sb = {w for w in wb if w not in ("antik", "tiyatro", "tiyatrosu") and w not in city_w}
        if sa and sa == sb:
            return True

    if (wa & AYIRICI_KELIMELER) != (wb & AYIRICI_KELIMELER):
        return False

    if ta and tb:
        if ta == tb:
            return True
        if (ta <= tb or tb <= ta) and max(len(t) for t in (ta & tb)) >= 4:
            if (len(ta & tb) >= 2 and abs(len(ta) - len(tb)) <= 1) or (dist_km <= 0.05 and abs(len(ta) - len(tb)) <= 1):
                return True
    return False


def cift_kayitlari_birlestir(cikti, gp_veri):
    """Türkiye genelinde aynı yerin mükerrer kayıtlarını tekilleştirir ve meta verileri birleştirir."""
    gorunen = [k for k in cikti if k.get("gizli") != "evet" and k.get("onem") != "dusuk"]
    il_gruplari = {}
    for k in gorunen:
        il_gruplari.setdefault(k["city"], []).append(k)

    en_uzak = 0
    kume_say = 0
    for il, liste in il_gruplari.items():
        n = len(liste)
        if n < 2:
            continue
        parent = list(range(n))

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        for i in range(n):
            for j in range(i + 1, n):
                a, b = liste[i], liste[j]
                if abs(a["lat"] - b["lat"]) > 0.03 or abs(a["lon"] - b["lon"]) > 0.04:
                    continue
                d = _dist_km(a, b)
                if d <= 2.5 and ayni_yer_mi(a, b, d, gp_veri):
                    ri, rj = find(i), find(j)
                    if ri != rj:
                        parent[rj] = ri

        kumeler = {}
        for i in range(n):
            kumeler.setdefault(find(i), []).append(liste[i])

        for grup in kumeler.values():
            if len(grup) < 2:
                continue
            kume_say += 1
            glat, glon = None, None
            for m in grup:
                lat_g, lon_g = _gmaps_koord(gp_veri.get(m["id"]))
                if lat_g is not None and any(_dist_km(x, {"lat": lat_g, "lon": lon_g}) <= 2.5 for x in grup):
                    glat, glon = lat_g, lon_g
                    break

            def rank(m):
                fn = fold(m["name"])
                is_eski = 1 if fn.startswith("eski ") else 0
                is_en = 1 if re.search(r"\b(castle|museum|monastery|theatre|theater|city gate|trail|church|rock shelter|waterfall)\b", fn) else 0
                dist_bucket = 0
                if glat is not None:
                    dg = _dist_km(m, {"lat": glat, "lon": glon})
                    dist_bucket = 0 if dg < 0.15 else 1
                has_mzk = 0 if m.get("muzekart") == "evet" else 1
                meta_score = -((1 if m.get("wikipedia_tr") else 0) + (1 if m.get("image_url") else 0))
                src_rank = 0 if m.get("kaynak") in ("ana", "ek_yer") else 1
                return (is_eski, is_en, dist_bucket, has_mzk, meta_score, src_rank, len(m["name"]))

            grup.sort(key=rank)
            keep = grup[0]
            for drop in grup[1:]:
                if drop.get("muzekart") == "evet" and not keep.get("muzekart"):
                    keep["muzekart"] = "evet"
                for alan in ("wikipedia_tr", "wikidata_id", "image_url", "district", "donem", "donem_kaynagi"):
                    if not keep.get(alan) and drop.get(alan):
                        keep[alan] = drop[alan]
                drop["gizli"] = "evet"
                drop["gizli_sebep"] = f"çift kayıt: {keep['name']}"
                en_uzak += 1

            if glat is not None and keep["id"] not in GOOGLE_DOGRULANMIS:
                dg = _dist_km(keep, {"lat": glat, "lon": glon})
                if 0.05 <= dg <= 2.0:
                    keep["lat"] = round(glat, 6)
                    keep["lon"] = round(glon, 6)

    print(f"Otomatik çift kayıt tekilleştirme: {en_uzak} fazla kayıt gizlendi ({kume_say} küme).")
    return en_uzak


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
    if not any(str(y["id"]) == "ek-edirne-selimiye-camii" for y in ham):
        # Edirne İl Kültür ve Turizm Müdürlüğü, Selimiye Camii.
        ham.append({
            "id": "ek-edirne-selimiye-camii", "name": "Selimiye Camii",
            "city": "Edirne", "district": "Merkez", "lat": 41.6781, "lon": 26.5591,
            "tur": "Cami", "ziyaret_suresi": "30-60 dk", "donem": "Osmanlı",
            "wikipedia_tr": "https://tr.wikipedia.org/wiki/Selimiye_Camii", "kaynak": "ek_yer",
        })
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
        if rid in RUSCA_AD_DUZELTME:
            ad = RUSCA_AD_DUZELTME[rid]
            if sebep == "Rusça harita adı":
                gizli, sebep = "", ""
        elif fold(ad).startswith("bugor "):
            gizli, sebep = "evet", "Rusça harita adı"
        if rid in CIFT_KAYIT_IDLER:
            gizli, sebep = "evet", "çift kayıt"
        if rid in TEKIL_OLMAYAN_IDLER:
            gizli, sebep = "evet", "gezilecek tekil nokta değil"
        if rid in AD_DUZELTME:
            ad = AD_DUZELTME[rid]

        kaynak_ham = r.get("kaynak") or "ana"
        if kaynak_ham not in ("osm", "ek_yer", "muzekart"):
            kaynak_ham = "ana"
        kayit = {
            "id": rid, "name": ad, "city": il, "district": ilce_duzelt(r.get("district"), il),
            "lat": r["lat"], "lon": r["lon"], "tur": tur, "ziyaret_suresi": sure, "ziyaret_dk": sure_dk(sure),
            "donem": donem_normal(r.get("donem")), "donem_kaynagi": r.get("donem_kaynagi") or "",
            "gizli": gizli, "gizli_sebep": sebep,
            "wikipedia_tr": wiki_duzelt(r.get("wikipedia_tr")), "wikidata_id": r.get("wikidata_id") or "",
            "image_url": gorsel_temizle(r.get("image_url")), "kaynak": kaynak_ham,
        }
        if rid in OZEL_DUZELTME:
            kayit.update(OZEL_DUZELTME[rid])
            if "ziyaret_suresi" in OZEL_DUZELTME[rid] and "ziyaret_dk" not in OZEL_DUZELTME[rid]:
                kayit["ziyaret_dk"] = sure_dk(kayit["ziyaret_suresi"])
        if rid == "ek-antep-hayvanat-bahcesi":
            # Burç Ormanı, Gaziantep Büyükşehir Belediyesi Doğal Yaşam Parkı.
            kayit.update(lat=37.0379574, lon=37.2925799, district="Şahinbey")
        if rid == "ek-urfa-eyup-makami":
            kayit.update(lat=37.1324267, lon=38.7965549)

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
        if kayit["kaynak"] == "ek_yer" or rid in ("2621", "osm-way-1138701021"):
            kayit["onem"] = ""
        cikti.append(kayit)

    eksik_ilceleri_doldur(cikti)

    # Müzekart (kimlik eşleşmesi)
    if mz_idler or mz_eksik:
        for k in cikti:
            if k["id"] in mz_idler or k["kaynak"] == "muzekart":
                k["muzekart"] = "evet"
                if k.get("onem") == "dusuk":
                    k["onem"] = ""
                if k["gizli"] == "evet" and k["gizli_sebep"] not in ("çift kayıt", "hatalı yorum kaydı", "gezilecek tekil nokta değil"):
                    k["gizli"], k["gizli_sebep"] = "", ""
        print("Müzekart işaretli:", sum(1 for k in cikti if k.get("muzekart")),
              "| bunlardan gizli kalan:", sum(1 for k in cikti if k.get("muzekart") and k["gizli"] == "evet"))

    # Müzekart eşleştirme (liste dosyası varsa)
    if muze_adlari:
        muzekart_jenerik_atla = JENERIK_TEK_ADLAR | set(IL_ESLEME.keys()) | {
            "bodrum", "amasra", "yeralti sehri", "antik tiyatro", "arkeoloji muzesi",
            "etnografya muzesi", "etnografya", "ataturk muzesi", "tumulus", "magara",
            "tiyatro", "manastir", "kaya mezari", "moukaporis",
        }
        eslesen = set()
        for k in cikti:
            if k["tur"] not in ("Müze", "Antik Kent / Ören Yeri", "Kale", "Kilise / Manastır", "Külliye",
                                "Han / Kervansaray", "Tarihi Konak / Ev", "Hamam", "Mozaik / Kalıntı",
                                "Antik Tiyatro", "Höyük", "Höyük / Arkeolojik Alan", "Cami", "Türbe / Mezar",
                                "Mağara", "Tarihi Yapı (Diğer)", "Su Yapısı", "Çarşı", "Medrese"):
                continue
            a = norm_ad(k["name"])
            if a in muzekart_jenerik_atla:
                continue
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
    gp_veri = {}
    if os.path.exists(gp_yol):
        with open(gp_yol, encoding="utf-8") as f:
            gp_veri = json.load(f)
    cift_kayitlari_birlestir(cikti, gp_veri)

    aday_yol = os.path.join(kok_dizin, "veri", "puan_adaylari.json")
    adaylar = {}
    if os.path.exists(aday_yol):
        with open(aday_yol, encoding="utf-8") as f:
            adaylar = json.load(f)
    incelenen_google, gp_n = google_puanlarini_isle(cikti, gp_veri, adaylar)
    kimlik_yolu = os.path.join(kok_dizin, "veri", "google_yer_kimlikleri.json")
    if os.path.isfile(kimlik_yolu):
        with open(kimlik_yolu, encoding="utf-8") as f:
            kimlikler = places_kimliklerini_isle(cikti, json.load(f))
        print("Places API kimliği eklenen kayıt:", kimlikler)
        gp_n = sum(1 for yer in cikti if yer.get("google_puan"))
    print("Google puanı eklenen kayıt:", gp_n)

    # Google puanı, Vikipedi, Wikimedia fotoğrafı ve Müzekart'ı olmayan boş kayıtları varsayılan düşük öneme al
    bos_puansiz_n = 0
    for k in cikti:
        if k["gizli"] != "evet" and k["onem"] != "dusuk":
            if (not k.get("google_puan") and not k.get("wikipedia_tr")
                    and not k.get("image_url") and k.get("muzekart") != "evet"
                    and not k.get("google_place_id")
                    and k.get("kaynak") != "ek_yer" and k["id"] not in incelenen_google):
                k["onem"] = "dusuk"
                bos_puansiz_n += 1
    print("Verisiz puansız (düşük öneme alınan):", bos_puansiz_n)

    gorunen = [k for k in cikti if k["gizli"] != "evet" and k["onem"] != "dusuk"]
    diger = [k for k in cikti if k["gizli"] == "evet" or k["onem"] == "dusuk"]

    with open(os.path.join(KLASOR, "site_haric_yerler.json"), encoding="utf-8") as f:
        site_haric_idler = set(json.load(f))
    cikti = [k for k in cikti if k['id'] not in site_haric_idler]
    gorunen = [k for k in gorunen if k['id'] not in site_haric_idler]
    diger = [k for k in diger if k['id'] not in site_haric_idler]

    portal_yolu = os.path.join(KLASOR, "data", "kultur_portali.json")
    if os.path.isfile(portal_yolu):
        from kultur_portali_birlestir import birlestir
        with open(portal_yolu, encoding="utf-8") as f:
            portal = json.load(f)
        portal_rapor = birlestir(cikti, portal, ILLER)
        gorunen = [k for k in cikti if k.get("gizli") != "evet" and k.get("onem") != "dusuk"]
        diger = [k for k in cikti if k.get("gizli") == "evet" or k.get("onem") == "dusuk"]
        print("Kültür Portalı:", {k: len(v) for k, v in portal_rapor.items()})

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
    sys.exit(kod)
