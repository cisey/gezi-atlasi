"""Kültür Portalı keşif sayfasının verisini ve HTML çıktısını üretir."""

import json
from pathlib import Path

from kultur_portali_birlestir import anahtar, portal_konumlarini_duzelt


KOK = Path(__file__).resolve().parent


def sayfa_uret(portal, yerler):
    portal_konumlarini_duzelt(yerler, portal)
    iller = {anahtar(y["city"]): y["city"] for y in yerler}
    baglantilar = {u: y for y in yerler for u in y.get("kultur_portali_url", [])}
    kayitlar = []
    for r in portal.values():
        yer = baglantilar.get(r["url"], {})
        il = iller.get(anahtar(r["il_slug"]), r["il_slug"])
        ad = r["baslik"]
        if ad.endswith(" - " + il):
            ad = ad[:-len(" - " + il)]
        kayitlar.append({
            "ad": ad, "il": il, "tur": r["tur"], "url": r["url"],
            "adres": r.get("adres", ""), "resim": yer.get("image_url", ""),
            "lat": r.get("lat"), "lon": r.get("lon"),
        })
    kayitlar.sort(key=lambda r: (anahtar(r["il"]), anahtar(r["ad"])))
    sablon = (KOK / "kultur-portali.template.html").read_text(encoding="utf-8")
    veri = json.dumps(kayitlar, ensure_ascii=False, separators=(",", ":")).replace("<", "\\u003c")
    assert sablon.count("{{VERI}}") == 1
    (KOK / "kultur-portali.html").write_text(sablon.replace("{{VERI}}", veri), encoding="utf-8")


if __name__ == "__main__":
    portal = json.loads((KOK.parent / "veri/kultur_portali_detaylar.json").read_text(encoding="utf-8"))
    yerler = []
    for ad in ("yerler.json", "yerler_diger.json"):
        yerler.extend(json.loads((KOK / "data" / ad).read_text(encoding="utf-8")))
    sayfa_uret(portal, yerler)
