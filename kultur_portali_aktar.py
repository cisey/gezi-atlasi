"""Tamamlanan portal verilerini yerel siteye aktarır ve tam dizini üretir."""

import html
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
    satirlar = []
    for r in sorted(portal.values(), key=lambda r: (r["il_slug"], r["ad"])):
        ad, il, tur, url = (html.escape(str(r.get(k, "")), quote=True) for k in ("baslik", "il_slug", "tur", "url"))
        satirlar.append(f'<li><a href="{url}" target="_blank" rel="noopener noreferrer">{ad}</a><small>{il} · {tur}</small></li>')
    sayfa = """<!doctype html><html lang="tr"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow">
<title>Kültür Portalı Yerleri · Türkiye Gezi</title>
<style>body{font:16px system-ui;color:#0f172a;background:#f8fafc;margin:24px auto;padding:0 16px;max-width:960px}a{color:#0f766e}input{box-sizing:border-box;width:100%;padding:12px;font:inherit;border:1px solid #cbd5e1;border-radius:8px}ul{padding:0;list-style:none}li{padding:12px 0;border-bottom:1px solid #e2e8f0}small{display:block;color:#475569;margin-top:4px}</style>
</head><body><a href="./">← Haritaya dön</a><h1>Kültür Portalı yerleri</h1>
<p>T.C. Kültür ve Turizm Bakanlığı Kültür Portalı’ndan 3.534 yerin resmî sayfaları.</p>
<label for="ara">Yer, il veya tür ara</label><input id="ara" type="search">
<p id="sayi" aria-live="polite">3.534 yer</p><ul>""" + "".join(satirlar) + """</ul>
<script>
const rows = [...document.querySelectorAll('li')];
const fold = s => s.toLocaleLowerCase('tr').normalize('NFD').replace(/[\u0300-\u036f]/g,'').replace(/ı/g,'i');
const texts = rows.map(r => fold(r.textContent));
document.getElementById('ara').addEventListener('input', e => {
  const terms = fold(e.target.value).trim().split(/\s+/); let count = 0;
  rows.forEach((row,i) => {row.hidden = !terms.every(t => texts[i].includes(t)); if (!row.hidden) count++;});
  document.getElementById('sayi').textContent = count.toLocaleString('tr') + ' yer';
});
</script></body></html>"""
    (KOK / "kultur-portali.html").write_text(sayfa, encoding="utf-8")
    print({k: len(v) for k, v in rapor.items()})
    print(f"Görünen: {len(gorunen)} | Diğer: {len(gizli)} | Kümeler: {len(eski_kumeler)} → {len(kumeler)}")


if __name__ == "__main__":
    main()
