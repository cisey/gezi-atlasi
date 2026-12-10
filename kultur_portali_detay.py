"""Kültür Portalı detaylarını yeniden başlatılabilir olarak toplar."""

import argparse
import html
import json
import re
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests

from kultur_portali_topla import kaydet


KOK = Path(__file__).resolve().parent.parent / "veri"


def temizle(metin):
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", metin)).split())


def detay_oku(yer):
    for deneme in range(3):
        try:
            yanit = requests.get(yer["url"], timeout=(10, 25), headers={
                "User-Agent": "GeziPlanlayici/1.0 (+https://github.com/cisey/gezi-planlayici)"
            })
            yanit.raise_for_status()
            metin = yanit.content.decode("utf-8-sig")
            baslik = re.search(r"<h3\b[^>]*>(.*?)</h3>", metin, re.S | re.I)
            if not baslik or "descriptionDiv" not in metin:
                raise ValueError("Detay sayfası doğrulanamadı")
            alanlar = {
                temizle(k).rstrip(":").strip(): temizle(v)
                for k, v in re.findall(r"<label[^>]*>(.*?)</label>\s*<span[^>]*>(.*?)</span>", metin, re.S | re.I)
            }
            koordinatlar = re.findall(r"center\s*:\s*\[\s*(-?\d+(?:\.\d+)?)\s*,\s*(-?\d+(?:\.\d+)?)\s*\]", metin)
            sonuc = {**yer, "baslik": temizle(baslik[1]), "tur": alanlar.get("Tür", ""),
                     "adres": alanlar.get("Adres", ""), "durum": "ok"}
            noktalar = {(float(a), float(b)) for a, b in koordinatlar}
            if len(noktalar) == 1:
                lat, lon = next(iter(noktalar))
                if 35 <= lat <= 43 and 25 <= lon <= 45:
                    sonuc.update(lat=lat, lon=lon)
            return sonuc
        except (requests.RequestException, ValueError, UnicodeError) as hata:
            if deneme == 2:
                return {**yer, "durum": "hata", "hata": str(hata)}
            time.sleep(2 * (deneme + 1))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tekrar", action="store_true", help="Başarısız sayfaları tekrar dene")
    args = parser.parse_args()
    yerler = json.loads((KOK / "kultur_portali_yerler.json").read_text(encoding="utf-8"))["yerler"]
    hedef = KOK / "kultur_portali_detaylar.json"
    kayitlar = json.loads(hedef.read_text(encoding="utf-8")) if hedef.exists() else {}
    kuyruk = [r for r in yerler if r["url"] not in kayitlar or
              (args.tekrar and kayitlar[r["url"]].get("durum") != "ok")]
    print(f"Detay taraması: {len(kuyruk)} bekleyen / {len(yerler)} toplam", flush=True)
    with ThreadPoolExecutor(max_workers=4) as havuz:
        isler = [havuz.submit(detay_oku, yer) for yer in kuyruk]
        for is_ in as_completed(isler):
            sonuc = is_.result()
            kayitlar[sonuc["url"]] = sonuc
            kaydet(hedef, kayitlar)
            saat = time.strftime("%H:%M")
            print(f"[{saat}] [{len(kayitlar)}/{len(yerler)}] {sonuc['durum']} {sonuc['ad']}", flush=True)
    hatalar = sum(r["durum"] != "ok" for r in kayitlar.values())
    print(f"Tamamlandı. Hatalı: {hatalar}", flush=True)


if __name__ == "__main__":
    main()
