"""Tamamlanan portal verilerini yerel siteye aktarır ve tam dizini üretir."""

import json
from pathlib import Path

from kultur_portali_birlestir import birlestir
from kultur_portali_topla import kaydet


KOK = Path(__file__).resolve().parent


def main():
    kaynak = KOK.parent / "veri" / "kultur_portali_detaylar.json"
    portal = json.loads(kaynak.read_text(encoding="utf-8"))
    liste = json.loads((KOK.parent / "veri" / "kultur_portali_yerler.json").read_text(encoding="utf-8"))
    assert len(portal) == liste["toplam"]
    assert set(portal) == {r["url"] for r in liste["yerler"]}
    assert all(r.get("durum") == "ok" for r in portal.values())
    dosyalar = [KOK / "data" / n for n in ("yerler.json", "yerler_diger.json")]
    ana, diger = [json.loads(p.read_text(encoding="utf-8")) for p in dosyalar]
    haric_idler = set(json.loads((KOK / "site_haric_yerler.json").read_text(encoding="utf-8")))
    ham = json.loads((KOK.parent / "gezi_veri_turkiye.json").read_text(encoding="utf-8"))
    osm = json.loads((KOK.parent / "gezi_veri_osm.json").read_text(encoding="utf-8"))
    haric = [y for y in ham + osm if str(y["id"]) in haric_idler]
    yerler = ana + diger
    rapor = birlestir(yerler, portal, sorted({r["city"] for r in ana}), haric)
    gorunen = [y for y in yerler if y.get("gizli") != "evet" and y.get("onem") != "dusuk"]
    gizli = [y for y in yerler if y.get("gizli") == "evet" or y.get("onem") == "dusuk"]
    assert len({y["id"] for y in yerler}) == len(yerler)
    assert not ({y["id"] for y in yerler} & haric_idler)
    bekleyen_url = {r["url"] for r in rapor["inceleme"] + rapor["haric"]}
    kabul = {u: r for u, r in portal.items() if u not in bekleyen_url}
    kaydet(KOK / "data" / "kultur_portali.json", kabul)
    kaydet(KOK.parent / "veri" / "kultur_portali_eslestirme.json", rapor)
    for p, rows in zip(dosyalar, (gorunen, gizli)):
        p.write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    with (KOK / "data" / "kumeler.json").open(encoding="utf-8") as f:
        eski_kumeler = json.load(f)
    from kume import kume_kayitlari
    kumeler = kume_kayitlari(yerler)
    kaydet(KOK / "data" / "kumeler.json", kumeler)
    from kultur_portali_sayfa import sayfa_uret
    sayfa_uret(portal, yerler)
    print({k: len(v) for k, v in rapor.items()})
    print(f"Görünen: {len(gorunen)} | Diğer: {len(gizli)} | Kümeler: {len(eski_kumeler)} → {len(kumeler)}")


if __name__ == "__main__":
    main()
