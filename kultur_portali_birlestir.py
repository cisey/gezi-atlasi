"""Resmî portal konumlarını site kayıtlarıyla birleştirir."""

import hashlib
import math
import re
import unicodedata
from difflib import SequenceMatcher


def anahtar(metin):
    metin = str(metin).casefold().replace("ı", "i")
    return "".join(c for c in unicodedata.normalize("NFKD", metin) if c.isascii() and c.isalnum())


def kisa_ad(ad):
    ad = re.sub(r"\b(?:antik|kenti|kent|ören|yeri|örenyeri)\b", "", str(ad).casefold())
    return anahtar(ad)


def uzaklik(a, b):
    lat = math.radians((a["lat"] + b["lat"]) / 2)
    return 111.2 * math.hypot(a["lat"] - b["lat"], (a["lon"] - b["lon"]) * math.cos(lat))


PORTAL_KONUM_DUZELTMELERI = {
    "https://www.kulturportali.gov.tr/turkiye/karaman/gezilecekyer/gokceseki-orenyeri": (
        "5126", "kultur-8a493da298378c24", "Gökçeseki Örenyeri (Philadelphia, Kilikya)",
    ),
    "https://www.kulturportali.gov.tr/turkiye/nevsehir/gezilecekyer/yilanli-aziz-onuphrius-kilise": (
        "334", "kultur-6d89475558bccb86", "Yılanlı Kilise",
    ),
}


def portal_konumlarini_duzelt(yerler, portal):
    """El ile doğrulanan portal bağlantıları yerel koordinatları kullanır."""
    ids = {yer["id"]: yer for yer in yerler}
    kaldir = set()
    for url, (yer_id, eski_id, ad) in PORTAL_KONUM_DUZELTMELERI.items():
        if url not in portal or yer_id not in ids:
            continue
        yer = ids[yer_id]
        yer["name"] = ad
        baglantilar = yer.setdefault("kultur_portali_url", [])
        if url not in baglantilar:
            baglantilar.append(url)
        portal[url].update(lat=yer["lat"], lon=yer["lon"])
        if yer.get("google_place_id") == "ChIJp2VZzK1pKhURR17zCz7Win0":
            for alan in ("google_place_id", "google_puan", "google_oy", "google_skor"):
                yer.pop(alan, None)
        kaldir.add(eski_id)
    if kaldir:
        yerler[:] = [yer for yer in yerler if yer["id"] not in kaldir]


def birlestir(yerler, portal, iller, haric_yerler=()):
    portal_konumlarini_duzelt(yerler, portal)
    iller = {anahtar(il): il for il in iller}
    illere_gore = {}
    for yer in yerler:
        illere_gore.setdefault(yer["city"], []).append(yer)
    rapor = {"baglanan": [], "yeni": [], "inceleme": [], "haric": []}
    haric_index = {(anahtar(y["city"]), anahtar(y["name"])) for y in haric_yerler}
    mevcut_url = {url: yer for yer in yerler for url in yer.get("kultur_portali_url", [])}
    turler = {
        "manastir": ("Kilise / Manastır", "Dini ve Mezar"),
        "kilise": ("Kilise / Manastır", "Dini ve Mezar"), "cami": ("Cami", "Dini ve Mezar"),
        "muze": ("Müze", "Müze"), "orenyeri": ("Antik Kent / Ören Yeri", "Arkeoloji"),
        "antikkent": ("Antik Kent / Ören Yeri", "Arkeoloji"), "kale": ("Kale", "Kale ve Savunma"),
        "selale": ("Şelale", "Doğa"), "kanyon": ("Doğa", "Doğa"),
        "magara": ("Mağara", "Doğa"), "millipark": ("Park / Bahçe", "Doğa"),
    }
    ek_turler = {
        "Türbe / Mezar": ["Türbe", "Kümbet", "Anıt Mezar", "Mezarlık", "Şehitlik"],
        "Kilise / Manastır": ["Sinagog"], "Cami": ["Mevlevihane"],
        "Han / Kervansaray": ["Han", "Kervansaray"], "Çarşı": ["Çarşı", "Bedesten"],
        "Tarihi Konak / Ev": ["Konak", "Köşk", "Kasır", "Saray"],
        "Tarihi Yapı (Diğer)": ["Sivil Mimari", "Taşınmaz Kültür Varlığı", "Kütüphane", "Kültür Merkezi", "İmaret", "Darüşşifa"],
        "Kule / Saat Kulesi": ["Kule", "Saat Kulesi"], "Burç / Sur": ["Sur", "Askeri Mimari"],
        "Antik Kent / Ören Yeri": ["Harabe", "Kazı Alanı", "Tapınak"],
        "Antik Tiyatro": ["Tiyatro"], "Höyük": ["Höyük"], "Tümülüs / Dolmen": ["Tümülüs"],
        "Kaya Kabartması / Yazıt": ["Kaya Kabartması"],
        "Manzara Noktası": ["Manzara-Gezi"], "Park / Bahçe": ["Park", "Tabiat Parkı"],
        "Göl / Baraj": ["Göl"], "Doğa": ["Yayla", "Anıt Ağaç", "Kaplıca"],
        "Yerleşim / Kasaba": ["Köy"], "Çeşme / Sebil": ["Çeşme"],
        "Heykel / Anıt": ["Anıt"], "Köprü": ["Köprü"], "Medrese": ["Medrese"],
        "Külliye": ["Külliye"], "Hamam": ["Hamam"],
    }
    from build_data import TUR_TO_GRUP
    for tur, adlar in ek_turler.items():
        for ad in adlar:
            turler[anahtar(ad)] = (tur, TUR_TO_GRUP[tur])
    for kaynak in portal.values():
        il = iller.get(anahtar(kaynak["il_slug"]))
        if kaynak.get("durum") != "ok" or not il or "lat" not in kaynak:
            rapor["inceleme"].append({"url": kaynak["url"], "sebep": "detay veya konum eksik"})
            continue
        ad = kaynak["baslik"]
        ad = re.sub(r"\s+-\s+" + re.escape(il) + r"\s*$", "", ad, flags=re.I)
        if kaynak["url"] in mevcut_url:
            rapor["baglanan"].append({"url": kaynak["url"], "id": mevcut_url[kaynak["url"]]["id"]})
            continue
        if (anahtar(il), anahtar(ad)) in haric_index:
            rapor["haric"].append({"url": kaynak["url"], "sebep": "kullanıcı tarafından kaldırılan yer"})
            continue
        adaylar = []
        for yer in illere_gore.get(il, []):
            mesafe = uzaklik(yer, kaynak)
            if mesafe > 2:
                continue
            benzerlik = SequenceMatcher(None, anahtar(yer["name"]), anahtar(ad)).ratio()
            if kisa_ad(yer["name"]) == kisa_ad(ad) and len(kisa_ad(ad)) >= 4:
                benzerlik = 1.0
            if mesafe <= 2 and benzerlik >= 0.72:
                adaylar.append((benzerlik, mesafe, yer))
        adaylar.sort(key=lambda a: (-a[0], a[1]))
        if adaylar:
            skor, mesafe, yer = adaylar[0]
            kesin = skor >= 0.9 and mesafe <= 0.5
            if not kesin or (len(adaylar) > 1 and adaylar[1][0] >= skor - 0.08):
                rapor["inceleme"].append({"url": kaynak["url"], "sebep": "eşleşme belirsiz", "adaylar": [a[2]["id"] for a in adaylar]})
                continue
            baglantilar = yer.setdefault("kultur_portali_url", [])
            if kaynak["url"] not in baglantilar:
                baglantilar.append(kaynak["url"])
            rapor["baglanan"].append({"url": kaynak["url"], "id": yer["id"]})
            continue
        # Aynı ada sahip uzak bir kayıt, taşınma veya yanlış portal konumu olabilir.
        if any(anahtar(y["name"]) == anahtar(ad) for y in illere_gore.get(il, [])):
            rapor["inceleme"].append({"url": kaynak["url"], "sebep": "aynı ad, uzak konum"})
            continue
        tur, grup = turler.get(anahtar(kaynak["tur"]), ("Tarihi Yapı (Diğer)", "Diğer"))
        yeni = {
            "id": "kultur-" + hashlib.sha256(kaynak["url"].encode()).hexdigest()[:16],
            "name": ad, "city": il, "district": "", "lat": kaynak["lat"], "lon": kaynak["lon"],
            "tur": tur, "grup": grup, "ziyaret_suresi": "değişken", "ziyaret_dk": 60,
            "kaynak": "kultur_portali", "onem": "", "gizli": "", "gizli_sebep": "",
            "wikipedia_tr": "", "wikidata_id": "", "image_url": "",
            "kultur_portali_url": [kaynak["url"]],
        }
        yerler.append(yeni)
        illere_gore.setdefault(il, []).append(yeni)
        mevcut_url[kaynak["url"]] = yeni
        rapor["yeni"].append(yeni)
    return rapor
