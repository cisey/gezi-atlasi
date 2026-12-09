"""Google Maps Places API ile yer kimliği doğrular. Puan veya yorum toplamaz."""

import argparse
from collections import Counter
from contextlib import contextmanager
import json
import os
from pathlib import Path
import tempfile
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from build_data import (
    GOOGLE_DOGRULANMIS, GOOGLE_PLACE_ID_RE, _dist_km, fold, google_yer_imzasi, norm_cift_ad,
)


KOK = Path(__file__).resolve().parent
YERLER = KOK / "data" / "yerler.json"
KIMLIKLER = KOK.parent / "veri" / "google_yer_kimlikleri.json"
ENDPOINT = "https://places.googleapis.com/v1/places:searchText"
ALANLAR = "places.id,places.displayName,places.location,places.types,places.businessStatus,nextPageToken"
YAKINLIK_KM = 0.25
AYNI_AD_KM = 1.0
JENERIK_ADLAR = {"muze", "muzesi", "kale", "kalesi", "oren yeri", "antik kent"}


@contextmanager
def kuyruk_kilidi(yol):
    """Aynı kuyruğu ikinci bir işlemin değiştirmesini önler."""
    with yol.with_suffix(".lock").open("ab") as kilit:
        try:
            if os.name == "nt":
                import msvcrt

                msvcrt.locking(kilit.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(kilit, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as hata:
            raise RuntimeError("Eşleştirme kuyruğu başka bir işlem tarafından kullanılıyor.") from hata
        yield


def json_oku(yol):
    with yol.open(encoding="utf-8") as dosya:
        return json.load(dosya)


def kimlikleri_kaydet(yol, kimlikler):
    yol.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=yol.parent, delete=False) as dosya:
        gecici = Path(dosya.name)
    try:
        with gecici.open("w", encoding="utf-8") as dosya:
            json.dump(kimlikler, dosya, ensure_ascii=False, indent=2)
            dosya.write("\n")
        gecici.replace(yol)
    finally:
        gecici.unlink(missing_ok=True)


def yerel_ad(ad, yer):
    ad, _ = norm_cift_ad(ad)
    tam_ad = ad
    for alan in ("city", "district"):
        bolge, _ = norm_cift_ad(yer.get(alan))
        if bolge and bolge != "merkez":
            ad = ad.removeprefix(bolge + " ").removesuffix(" " + bolge)
    return tam_ad if not ad or ad in JENERIK_ADLAR else ad


def tek_aday(yer, kartlar):
    """Tek bir yakın, güçlü eşleşme varsa yalnızca Place ID döndürür."""
    hedef = yerel_ad(yer["name"], yer)
    if not hedef or hedef in JENERIK_ADLAR:
        return "", "inceleme", "yer adı ayırt edici değil"
    adaylar = {}
    for kart in kartlar:
        pid = kart.get("id") or ""
        if not GOOGLE_PLACE_ID_RE.fullmatch(pid):
            continue
        if kart.get("businessStatus") == "CLOSED_PERMANENTLY":
            continue
        if yerel_ad(kart.get("displayName", {}).get("text"), yer) != hedef:
            continue
        if yer.get("tur") == "Müze" and "museum" not in kart.get("types", []):
            continue
        konum = kart.get("location", {})
        lat, lon = konum.get("latitude"), konum.get("longitude")
        if lat is None or lon is None or not (-90 <= lat <= 90 and -180 <= lon <= 180):
            continue
        mesafe = _dist_km(yer, {"lat": lat, "lon": lon})
        if mesafe <= AYNI_AD_KM:
            adaylar[pid] = mesafe

    if len(adaylar) == 1:
        pid, mesafe = next(iter(adaylar.items()))
        if mesafe <= YAKINLIK_KM:
            return pid, "dogrulandi", ""
    if kartlar:
        return "", "inceleme", "ad, tür ve konum tek bir yakın kartta doğrulanamadı"
    return "", "aday_yok", "Places araması aday döndürmedi"


def places_ara(yer, anahtar):
    parcalar = dict.fromkeys([yer["name"], yer.get("district"), yer.get("city")])
    govde = {
        "textQuery": ", ".join(p for p in parcalar if p and p != "Merkez"),
        "languageCode": "tr",
        "regionCode": "TR",
        "pageSize": 20,
        "locationBias": {"circle": {
            "center": {"latitude": yer["lat"], "longitude": yer["lon"]},
            "radius": 3000.0,
        }},
    }
    istek = Request(ENDPOINT, method="POST", data=json.dumps(govde).encode("utf-8"), headers={
        "Content-Type": "application/json",
        "X-Goog-FieldMask": ALANLAR,
    })
    istek.add_unredirected_header("X-Goog-Api-Key", anahtar)
    with urlopen(istek, timeout=15) as yanit:
        veri = json.load(yanit)
    return veri.get("places", []), bool(veri.get("nextPageToken"))


def kuyruk_olustur(yerler, kayitlar, *, tekrar=False):
    kuyruk = []
    for yer in yerler:
        yid = str(yer["id"])
        if (yer.get("gizli") == "evet" or yer.get("onem") == "dusuk"
                or yer.get("google_place_id") or yer.get("google_cid") or yid in GOOGLE_DOGRULANMIS
                or yer.get("lat") is None or yer.get("lon") is None):
            continue
        onceki = kayitlar.get(yid, {})
        if (onceki.get("imza") == google_yer_imzasi(yer)
                and (not tekrar or onceki.get("durum") == "dogrulandi")):
            continue
        kuyruk.append(yer)
    return kuyruk


def sonucu_kaydet(yer, sonuc, kayitlar, site_sahipleri):
    yid = str(yer["id"])
    pid, durum, sebep = sonuc
    if pid:
        digerleri = [k for k, kayit in kayitlar.items() if k != yid and kayit.get("place_id") == pid]
        if (pid in site_sahipleri and site_sahipleri[pid] != yid) or digerleri:
            durum, sebep = "inceleme", "aynı Google kartı başka bir kayıtta da bulundu"
            for k in digerleri:
                kayitlar[k].update(durum=durum, sebep=sebep)
    kayit = {"durum": durum, "sebep": sebep, "imza": google_yer_imzasi(yer)}
    if pid:
        kayit["place_id"] = pid
    kayitlar[yid] = kayit
    return kayit


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--il", help="Kuyruğu bir il ile sınırla.")
    parser.add_argument("--ilce", help="Kuyruğu bir ilçe ile sınırla.")
    parser.add_argument("--yer-id", action="append", help="Bir veya virgülle ayrılmış birkaç proje kimliği.")
    parser.add_argument("--limit", type=int, help="Bu çalıştırmada en fazla kaç kayıt işlenecek.")
    parser.add_argument("--tekrar-incele", action="store_true", help="Onaylanmayan kayıtları yeniden aday yap.")
    parser.add_argument("--calistir", action="store_true", help="Places API'ye sorgu gönder ve sonucu kaydet.")
    args = parser.parse_args()
    if args.limit is not None and args.limit < 1:
        parser.error("--limit pozitif olmalı.")
    if args.calistir and args.limit is None:
        parser.error("API çağrıları için --limit belirt.")
    if args.ilce and not args.il:
        parser.error("--ilce ile il adını da belirt.")
    anahtar = os.environ.get("GOOGLE_PLACES_API_KEY", "").strip()
    if args.calistir and not anahtar:
        parser.error("GOOGLE_PLACES_API_KEY ortam değişkeni tanımlı değil.")
    if not args.calistir:
        return kuyrugu_isle(args, parser, anahtar)
    try:
        KIMLIKLER.parent.mkdir(parents=True, exist_ok=True)
        with kuyruk_kilidi(KIMLIKLER):
            return kuyrugu_isle(args, parser, anahtar)
    except (RuntimeError, OSError) as hata:
        print(f"Eşleştirme kuyruğu açılamadı veya kaydedilemedi. {hata}")
        return 1


def kuyrugu_isle(args, parser, anahtar):
    yerler = json_oku(YERLER)
    kayitlar = json_oku(KIMLIKLER) if KIMLIKLER.is_file() else {}
    secili_idler = {
        kimlik.strip() for secim in args.yer_id or [] for kimlik in secim.split(",") if kimlik.strip()
    }
    imzalar = {str(yer["id"]): google_yer_imzasi(yer) for yer in yerler}
    kayitlar = {yid: kayit for yid, kayit in kayitlar.items() if imzalar.get(yid) == kayit.get("imza")}
    kapsam = [
        yer for yer in yerler
        if (not args.il or fold(yer.get("city")) == fold(args.il))
        and (not args.ilce or fold(yer.get("district")) == fold(args.ilce))
        and (not secili_idler or str(yer["id"]) in secili_idler)
    ]
    if not kapsam:
        parser.error("Bu filtreye uyan bir proje kaydı bulunamadı.")
    bulunamayan = secili_idler.difference(str(yer["id"]) for yer in kapsam)
    if bulunamayan:
        parser.error(f"Seçilen kapsamda bulunamayan kayıtlar: {', '.join(sorted(bulunamayan))}")
    kuyruk = kuyruk_olustur(kapsam, kayitlar, tekrar=args.tekrar_incele)
    secilenler = kuyruk[:args.limit]
    print(f"Eşleştirme kuyruğunda {len(kuyruk)} yer var. Bu çalıştırmanın üst sınırı {len(secilenler)} sorgu.")
    if not args.calistir:
        print("Önizleme. Places API çağrısı yapılmadı.")
        return 0

    sahipler = {pid: yid for yid, pid in GOOGLE_DOGRULANMIS.items()}
    sahipler.update({
        yer["google_place_id"]: str(yer["id"]) for yer in yerler if yer.get("google_place_id")
    })
    sonuclar = Counter()
    for no, yer in enumerate(secilenler, 1):
        try:
            kartlar, devam_var = places_ara(yer, anahtar)
        except HTTPError as hata:
            print(f"Google Places HTTP {hata.code} döndürdü. Bu kayıt ve kalan kuyruk daha sonra denenebilir.")
            return 1
        except (URLError, TimeoutError, ValueError):
            print("Google Places yanıtı alınamadı. Bu kayıt ve kalan kuyruk daha sonra denenebilir.")
            return 1
        sonuc = ("", "inceleme", "Google başka aday sayfaları da döndürdü") if devam_var else tek_aday(yer, kartlar)
        kayit = sonucu_kaydet(yer, sonuc, kayitlar, sahipler)
        kimlikleri_kaydet(KIMLIKLER, kayitlar)
        sonuclar[kayit["durum"]] += 1
        print(f"[{no}/{len(secilenler)}] {yer['name']} — {kayit['durum']} {kayit['sebep']}".rstrip(), flush=True)
    print(f"İşlendi {sum(sonuclar.values())}. Durumlar {dict(sonuclar)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
