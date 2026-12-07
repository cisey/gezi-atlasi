# -*- coding: utf-8 -*-
"""
81 İl ve tüm ilçeler için Local Radar tarzı bağımsız HTML gezi rehberleri üretir.

Çıktılar:
  rehberler/index.html              -> 81 il & ilçe dizini
  rehberler/<Il>.html               -> 81 il sayfası
  rehberler/<Il>-<Ilce>.html        -> Tüm ilçe sayfaları
  sitemap.xml & robots.txt          -> Arama motoru site haritası
"""
import collections
import html
import json
import math
import os
import re
import time
import urllib.parse

KOK = os.path.dirname(os.path.abspath(__file__))
YERLER_YOL = os.path.join(KOK, "data", "yerler.json")
PUANLAR_YOL = os.path.join(KOK, "..", "google_puanlar.json")
CIKTI_KLASOR = os.path.join(KOK, "rehberler")
SITEMAP_YOL = os.path.join(KOK, "sitemap.xml")
ROBOTS_YOL = os.path.join(KOK, "robots.txt")
CANLI_KOK = "https://cisey.github.io/gezi-planlayici"

TR_MAP = str.maketrans("çğıöşüÇĞİÖŞÜâîûÂÎÛ", "cgiosuCGIOSUaiuAIU")


def tr_fold(s):
    return (
        (s or "")
        .replace("İ", "i")
        .replace("I", "ı")
        .lower()
        .translate(str.maketrans("çğıöşüâîû", "cgiosuaiu"))
    )


def slug_parca(s):
    t = (s or "").strip().translate(TR_MAP)
    t = re.sub(r"[^A-Za-z0-9]+", "-", t).strip("-")
    return t or "diger"


def dist_km(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    h = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0 * math.asin(math.sqrt(h))


def ilde_eki(ad):
    """Türkçe ünlü uyumuna göre '-da / -de / -ta / -te' eki ekler (ör. Urfa'da, Antep'te)."""
    k = tr_fold(ad or "")
    if not k:
        return ad
    unlu = "a"
    for ch in reversed(k):
        if ch in "aeıioöuü":
            unlu = ch
            break
    sert = k[-1] in "fstkcshp"
    d = "t" if sert else "d"
    v = "a" if unlu in ("a", "ı", "o", "u") else "e"
    return f"{ad}'{d}{v}"


def gmaps_link(yer, gp_veri):
    yid = str(yer["id"])
    gp = gp_veri.get(yid) or {}
    gurl = gp.get("gmaps_url") or ""
    m = re.search(r"!3d(-?\d+\.\d+)!4d(-?\d+\.\d+)", gurl)
    if m:
        glat, glon = float(m.group(1)), float(m.group(2))
        if dist_km(yer["lat"], yer["lon"], glat, glon) <= 2.0:
            return gurl.split("?")[0]
    base = re.sub(r"\s*\([^)]*\)\s*", " ", yer["name"].replace(",", " "))
    base = re.sub(r"\s+", " ", base).strip() or yer["name"]
    q = base if tr_fold(yer["city"]) in tr_fold(base) else f"{base} {yer['city']}"
    return f"https://www.google.com/maps/search/{urllib.parse.quote(q)}/@{yer['lat']},{yer['lon']},17z"


def kompakta_cevir(y, gp_veri):
    w = (
        0.5
        + (1.5 if (y.get("wikipedia_tr") or y.get("wikidata_id")) else 0)
        + (0.5 if y.get("image_url") else 0)
        + (1.5 if y.get("muzekart") == "evet" else 0)
    )
    obj = {
        "n": y["name"],
        "d": y.get("district") or "",
        "g": y.get("grup") or "Diğer",
        "t": y.get("tur") or "Diğer",
        "s": y.get("ziyaret_suresi") or "",
        "p": y.get("google_puan") or None,
        "y": int(y.get("google_oy") or 0),
        "sc": y.get("google_skor") or 0,
        "mz": 1 if y.get("muzekart") == "evet" else 0,
        "dn": y.get("donem") or "",
        "w": y.get("wikipedia_tr") or "",
        "img": y.get("image_url") or "",
        "la": round(float(y["lat"]), 5),
        "lo": round(float(y["lon"]), 5),
        "l": gmaps_link(y, gp_veri),
        "wt": w,
    }
    # Bos alanlari cikar (boyutu kucultmek icin)
    return {k: v for k, v in obj.items() if v not in ("", None, 0)}


def html_esc(s):
    return html.escape(str(s or ""), quote=True)


def sayfa_html_uret(
    dosya_adi,
    baslik,
    alt_baslik,
    aciklama,
    geri_link,
    geri_metin,
    ilce_serit_html,
    yerler_ham,
    gp_veri,
    tarih,
    is_il=True,
    ilce_meta_listesi=None,
):
    ogeler = [kompakta_cevir(y, gp_veri) for y in yerler_ham]
    puanli_n = sum(1 for x in ogeler if x.get("p"))
    mzk_n = sum(1 for x in ogeler if x.get("mz"))

    veri_obj = {"isIl": is_il, "I": ogeler}
    if ilce_meta_listesi:
        veri_obj["D"] = ilce_meta_listesi
    veri_json = json.dumps(veri_obj, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")

    canon = f"{CANLI_KOK}/rehberler/{dosya_adi}"
    top_n = sorted(
        ogeler,
        key=lambda x: (-(1 if x.get("p") else 0), -(x.get("sc") or 0), -(x.get("y") or 0), -(x.get("wt") or 0)),
    )[:15]
    ld_json = json.dumps(
        {
            "@context": "https://schema.org",
            "@type": "ItemList",
            "name": baslik,
            "description": aciklama,
            "numberOfItems": len(ogeler),
            "itemListElement": [
                {
                    "@type": "ListItem",
                    "position": i + 1,
                    "item": {"@type": "TouristAttraction", "name": x["n"], "url": x["l"]},
                }
                for i, x in enumerate(top_n)
            ],
        },
        ensure_ascii=False,
    ).replace("</", "<\\/")

    noscript_li = "".join(
        f'<li><a href="{html_esc(x["l"])}">{html_esc(x["n"])}</a> ({html_esc(x["t"])}'
        + (f' · ★ {x["p"]} · {x.get("y", 0)} yorum' if x.get("p") else "")
        + ")</li>"
        for x in top_n[:25]
    )

    extra_mzk = f" · 🎫 {mzk_n} Müzekart" if mzk_n else ""
    sub_text = f"Veri tarihi: {tarih} · <span id=\"yerSayisi\">{len(ogeler)}</span> yer · {puanli_n} Google puanlı{extra_mzk}"

    return f"""<!DOCTYPE html>
<html lang="tr" data-tema="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="color-scheme" content="light dark">
<title>{html_esc(baslik)}</title>
<meta name="description" content="{html_esc(aciklama)}">
<link rel="canonical" href="{html_esc(canon)}">
<meta property="og:title" content="{html_esc(baslik)}">
<meta property="og:description" content="{html_esc(aciklama)}">
<meta property="og:type" content="website">
<meta property="og:url" content="{html_esc(canon)}">
<script type="application/ld+json">{ld_json}</script>
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="../vendor/leaflet.css">
<link rel="stylesheet" href="../vendor/MarkerCluster.css">
<link rel="stylesheet" href="../vendor/MarkerCluster.Default.css">
<link rel="stylesheet" href="./rehber.css">
<script>try{{var _t=localStorage.getItem('tema');document.documentElement.dataset.tema=(_t==='light')?'light':'dark';}}catch(e){{document.documentElement.dataset.tema='dark';}}</script>
</head>
<body>
<div class="wrap">
  <nav class="top-nav" aria-label="Gezinti">
    <div class="nav-links">
      <a class="back" href="{html_esc(geri_link)}">{html_esc(geri_metin)}</a>
      <a class="back" href="../">🗺️ Ana Harita</a>
    </div>
    <button type="button" id="temaBtn" class="tema-btn">☀️ Açık</button>
  </nav>

  <header class="head">
    <h1>{html_esc(alt_baslik)}</h1>
    <div class="sub-meta">{sub_text}</div>
  </header>

  {ilce_serit_html}

  <div class="filters">
    <input id="q" type="search" placeholder="🔍 Yer adı, tür veya dönem ara...">
    <details class="fdr" id="fdr">
      <summary>⚙️ Sırala · Filtrele · Seç</summary>
      <div class="fdr-icerik">
        <div class="frow">
          <select id="ic" aria-label="İlçe" style="display:none"></select>
          <select id="sirala" aria-label="Sıralama">
            <option value="skor">🏆 Güvenilir Skor</option>
            <option value="puan">⭐ En Yüksek Puan</option>
            <option value="yorum">💬 En Çok Yorum</option>
            <option value="onerilen">✨ Önerilen (Müzekart + Puan)</option>
            <option value="yakin">📍 Bana Yakın</option>
          </select>
        </div>
        <div class="frow">
          <label class="fld">En az puan<input id="mp" type="number" step="0.1" min="0" max="5" inputmode="decimal" placeholder="örn. 4,3"></label>
          <label class="fld">En az yorum<input id="my" type="number" step="10" min="0" inputmode="numeric" placeholder="örn. 50"></label>
          <label class="fld">Dönem<select id="donem" aria-label="Dönem"><option value="">Tüm dönemler</option></select></label>
        </div>
        <div class="check-row">
          <label class="chk"><input id="mzk" type="checkbox"> 🎫 Sadece Müzekart</label>
        </div>
        <div class="act-row">
          <button type="button" id="btnRastgele" class="reset">🎲 Nereye gitsem?</button>
          <button type="button" id="btnPaylas" class="reset">🔗 Paylaş</button>
          <button type="button" id="btnWa" class="reset">💬 WhatsApp</button>
          <button type="button" id="btnSifirla" class="reset">↺ Sıfırla</button>
        </div>
      </div>
    </details>
  </div>

  <div id="nesecBox" class="nesec" style="display:none"></div>
  <div class="tabs" id="tabs" role="tablist"></div>
  <div class="chips" id="chips"></div>
  <div id="map"></div>
  <main id="list"></main>
  <noscript><ul>{noscript_li}</ul></noscript>

  <footer class="foot">
    📍 Türkiye Gezi Planlayıcı · Google Haritalar puanları · Harita: © OpenStreetMap<br>
    <a href="./index.html">Tüm 81 İl ve İlçe Rehberleri</a> · <a href="../">Etkileşimli Ana Uygulama</a>
  </footer>
</div>

<script id="veri" type="application/json">{veri_json}</script>
<script src="../vendor/leaflet.js"></script>
<script src="../vendor/leaflet.markercluster.js"></script>
<script src="./rehber.js"></script>
</body>
</html>
"""


def dizin_html_uret(il_ozetleri, toplam_yer, toplam_puanli, toplam_mzk, toplam_ilce, tarih):
    kart_verisi = json.dumps(il_ozetleri, ensure_ascii=False).replace("</", "<\\/")
    return f"""<!DOCTYPE html>
<html lang="tr" data-tema="dark">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="color-scheme" content="light dark">
<title>Türkiye Gezi Rehberleri · 81 İl ve {toplam_ilce} İlçe</title>
<meta name="description" content="Türkiye'nin 81 ili ve {toplam_ilce} ilçesi için Google Haritalar puanlı ve Müzekart filtreli tarihi, arkeolojik ve doğal gezi rehberleri.">
<link rel="canonical" href="{CANLI_KOK}/rehberler/">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link href="https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap" rel="stylesheet">
<link rel="stylesheet" href="./rehber.css">
<style>
.idx-bar {{ display: flex; gap: 8px; margin-bottom: 14px; flex-wrap: wrap; }}
.idx-bar input {{ flex: 1; min-width: 180px; }}
.idx-bar select {{ flex: 0 0 175px; }}
.il-grid {{ display: flex; flex-direction: column; gap: 10px; }}
.il-kart {{
  background: var(--card);
  border: 1px solid var(--line);
  border-radius: 16px;
  padding: 13px 14px;
}}
.il-ust {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}}
.il-ad {{
  font-size: 16px;
  font-weight: 800;
  color: var(--text);
  text-decoration: none;
}}
.il-ad:hover {{ color: var(--accent); }}
.il-meta {{
  font-size: 12px;
  color: var(--muted);
  margin-top: 2px;
}}
.il-git {{
  padding: 6px 12px;
  border-radius: 99px;
  background: var(--accent-soft);
  color: var(--accent);
  font-size: 12.5px;
  font-weight: 700;
  text-decoration: none;
  white-space: nowrap;
}}
.il-git:hover {{ background: var(--accent); color: #fff; }}
.il-ilceler {{
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 9px;
  padding-top: 9px;
  border-top: 1px solid var(--line);
}}
.ilce-mini {{
  font-size: 11.5px;
  font-weight: 600;
  color: var(--muted);
  background: transparent;
  border: 1px solid var(--line);
  border-radius: 99px;
  padding: 3px 9px;
  text-decoration: none;
}}
.ilce-mini:hover {{ border-color: var(--accent); color: var(--accent); }}
.ilce-mini.match {{ border-color: var(--gold); color: var(--gold); background: var(--gold-soft); }}
</style>
<script>try{{var _t=localStorage.getItem('tema');document.documentElement.dataset.tema=(_t==='light')?'light':'dark';}}catch(e){{document.documentElement.dataset.tema='dark';}}</script>
</head>
<body>
<div class="wrap">
  <nav class="top-nav">
    <div class="nav-links">
      <a class="back" href="../">← Etkileşimli Ana Harita</a>
    </div>
    <button type="button" id="temaBtn" class="tema-btn">☀️ Açık</button>
  </nav>

  <header class="head">
    <h1>📍 Türkiye İl &amp; İlçe Rehberleri</h1>
    <div class="sub-meta">81 il · {toplam_ilce} ilçe · {toplam_yer:,} yer · {toplam_puanli:,} puanlı · 🎫 {toplam_mzk} Müzekart · {tarih}</div>
  </header>

  <div class="idx-bar">
    <input id="ara" type="search" placeholder="🔍 İl veya ilçe ara (ör. Şanlıurfa, Halfeti, Safranbolu)...">
    <select id="sirala" aria-label="Sıralama">
      <option value="az">Alfabetik (A–Z)</option>
      <option value="yer">En Çok Yer</option>
      <option value="puanli">En Çok Puanlı</option>
    </select>
  </div>

  <div id="sayac" class="sub-meta" style="margin-bottom:10px"></div>
  <main id="liste" class="il-grid"></main>

  <footer class="foot">
    📍 Türkiye Gezi Planlayıcı · <a href="../">Ana Haritaya Dön</a>
  </footer>
</div>

<script id="dizin" type="application/json">{kart_verisi}</script>
<script>
(() => {{
  const ILLER = JSON.parse(document.getElementById("dizin").textContent);
  const esc = (s) => String(s || "").replace(/[&<>"']/g, (c) => ({{"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}}[c]));
  const tl = (s) => String(s || "").replace(/İ/g,"i").replace(/I/g,"ı").toLowerCase()
    .replace(/ş/g,"s").replace(/ı/g,"i").replace(/ğ/g,"g").replace(/ü/g,"u").replace(/ö/g,"o").replace(/ç/g,"c");
  const ara = document.getElementById("ara");
  const sir = document.getElementById("sirala");
  const liste = document.getElementById("liste");
  const sayac = document.getElementById("sayac");

  function ciz() {{
    const q = tl(ara.value.trim());
    let f = ILLER.filter((x) => !q || tl(x.il).includes(q) || x.ilceler.some((d) => tl(d[0]).includes(q)));
    if (sir.value === "yer") f.sort((a, b) => b.n - a.n || a.il.localeCompare(b.il, "tr"));
    else if (sir.value === "puanli") f.sort((a, b) => b.p - a.p || b.n - a.n);
    else f.sort((a, b) => a.il.localeCompare(b.il, "tr"));

    sayac.textContent = q ? `${{f.length}} il eşleşti` : `81 il · {toplam_ilce} ilçe sayfası`;
    if (!f.length) {{
      liste.innerHTML = `<p class="none">Eşleşen il veya ilçe bulunamadı.</p>`;
      return;
    }}
    liste.innerHTML = f.map((x) => {{
      const ilceler = x.ilceler.filter((d) => !q || tl(x.il).includes(q) || tl(d[0]).includes(q));
      const ilceHtml = ilceler.length
        ? `<div class="il-ilceler">${{ilceler.map((d) => `<a class="ilce-mini${{q && tl(d[0]).includes(q) ? " match" : ""}}" href="./${{esc(d[1])}}">${{esc(d[0])}} (${{d[2]}})</a>`).join("")}}</div>`
        : "";
      return `<section class="il-kart">
        <div class="il-ust">
          <div>
            <a class="il-ad" href="./${{esc(x.dosya)}}">${{esc(x.il)}}</a>
            <div class="il-meta">${{x.n}} yer · ${{x.p}} Google puanlı${{x.mz ? " · 🎫 " + x.mz : ""}}${{x.ilceler.length ? " · " + x.ilceler.length + " ilçe" : ""}}</div>
          </div>
          <a class="il-git" href="./${{esc(x.dosya)}}">Aç →</a>
        </div>
        ${{ilceHtml}}
      </section>`;
    }}).join("");
  }}

  ara.addEventListener("input", ciz);
  sir.addEventListener("change", ciz);

  const temaBtn = document.getElementById("temaBtn");
  const syncTema = () => {{
    const k = (document.documentElement.dataset.tema || "dark") === "dark";
    temaBtn.textContent = k ? "☀️ Açık" : "🌙 Koyu";
  }};
  temaBtn.addEventListener("click", () => {{
    const k = (document.documentElement.dataset.tema || "dark") === "dark";
    const y = k ? "light" : "dark";
    document.documentElement.dataset.tema = y;
    try {{ localStorage.setItem("tema", y); }} catch {{}}
    syncTema();
  }});
  syncTema();
  ciz();
}})();
</script>
</body>
</html>
""".replace("{toplam_yer:,}", f"{toplam_yer:,}".replace(",", ".")).replace("{toplam_puanli:,}", f"{toplam_puanli:,}".replace(",", "."))


def atomik_yaz(yol, icerik):
    os.makedirs(os.path.dirname(yol), exist_ok=True)
    tmp = yol + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(icerik)
    os.replace(tmp, yol)


def main():
    if not os.path.exists(YERLER_YOL):
        print("HATA: yerler.json bulunamadı:", YERLER_YOL)
        return 1

    with open(YERLER_YOL, encoding="utf-8") as f:
        yerler = json.load(f)

    gp_veri = {}
    if os.path.exists(PUANLAR_YOL):
        with open(PUANLAR_YOL, encoding="utf-8") as f:
            gp_veri = json.load(f)

    tarih = time.strftime("%d.%m.%Y")
    os.makedirs(CIKTI_KLASOR, exist_ok=True)

    # Eski .html rehber sayfalarini temizle (yetim dosya kalmasin)
    for fn in os.listdir(CIKTI_KLASOR):
        if fn.endswith(".html"):
            os.remove(os.path.join(CIKTI_KLASOR, fn))

    illere_gore = collections.defaultdict(list)
    for y in yerler:
        illere_gore[y["city"]].append(y)

    il_ozetleri = []
    sitemap_urls = [f"{CANLI_KOK}/", f"{CANLI_KOK}/rehberler/"]
    toplam_ilce_sayfa = 0
    olusturulan_dosyalar = set()

    for il in sorted(illere_gore.keys(), key=lambda x: x.replace("İ", "i").replace("I", "ı").lower()):
        il_yerler = illere_gore[il]
        il_slug = slug_parca(il)
        il_dosya = f"{il_slug}.html"
        olusturulan_dosyalar.add(il_dosya)

        ilceler_map = collections.defaultdict(list)
        for y in il_yerler:
            d = (y.get("district") or "").strip()
            if d:
                ilceler_map[d].append(y)

        # Ilce dosya adlarini cakisma olmadan uret
        ilce_meta = []
        kullanilan_slug = set()
        for ilce_ad in sorted(ilceler_map.keys(), key=lambda x: x.replace("İ", "i").replace("I", "ı").lower()):
            base_slug = f"{il_slug}-{slug_parca(ilce_ad)}"
            s = base_slug
            say = 2
            while s in kullanilan_slug:
                s = f"{base_slug}-{say}"
                say += 1
            kullanilan_slug.add(s)
            ilce_dosya = f"{s}.html"
            ilce_meta.append([ilce_ad, ilce_dosya, len(ilceler_map[ilce_ad])])

        # Il sayfasindaki ilce seridi
        if len(ilce_meta) >= 1:
            chips_html = "".join(
                f'<a class="ilce-chip" href="./{html_esc(fn)}">{html_esc(ad)} <span>({n})</span></a>'
                for ad, fn, n in ilce_meta
            )
            ilce_serit_il = (
                f'<details class="ilce-kutusu">'
                f'<summary><span>📍 {html_esc(il)} İlçeleri ({len(ilce_meta)})</span><span>▾</span></summary>'
                f'<div class="ilce-strip">{chips_html}</div>'
                f'</details>'
            )
        else:
            ilce_serit_il = ""

        # Il sayfasi yaz
        il_baslik = f"{il} Gezilecek Yerler · Puanlı Rehber"
        il_h1 = f"📍 {il} Gezilecek Yerler"
        il_aciklama = f"{ilde_eki(il)} gezilecek {len(il_yerler)} tarihi, arkeolojik ve doğal yer; Google Haritalar puanlarına göre sırala ve haritada gör."
        il_html = sayfa_html_uret(
            dosya_adi=il_dosya,
            baslik=il_baslik,
            alt_baslik=il_h1,
            aciklama=il_aciklama,
            geri_link="./index.html",
            geri_metin="← Tüm İller",
            ilce_serit_html=ilce_serit_il,
            yerler_ham=il_yerler,
            gp_veri=gp_veri,
            tarih=tarih,
            is_il=True,
            ilce_meta_listesi=ilce_meta,
        )
        atomik_yaz(os.path.join(CIKTI_KLASOR, il_dosya), il_html)
        sitemap_urls.append(f"{CANLI_KOK}/rehberler/{il_dosya}")

        # Ilce sayfalarini yaz
        for ilce_ad, ilce_dosya, _ in ilce_meta:
            olusturulan_dosyalar.add(ilce_dosya)
            d_yerler = ilceler_map[ilce_ad]
            kardes_chips = "".join(
                f'<a class="ilce-chip{" aktif" if fn == ilce_dosya else ""}" href="./{html_esc(fn)}">{html_esc(ad)} <span>({n})</span></a>'
                for ad, fn, n in ilce_meta
            )
            ilce_serit_d = (
                f'<details class="ilce-kutusu">'
                f'<summary><span>📍 {html_esc(il)} · Diğer İlçeler ({len(ilce_meta)})</span><span>▾</span></summary>'
                f'<div class="ilce-strip">{kardes_chips}</div>'
                f'</details>'
            ) if len(ilce_meta) >= 2 else ""

            d_baslik = f"{ilce_ad} ({il}) Gezilecek Yerler · Puanlı Rehber"
            d_h1 = f"📍 {ilce_ad} · {il}"
            d_aciklama = f"{il} {ilde_eki(ilce_ad)} gezilecek {len(d_yerler)} yer; Google Haritalar puan ve yorumlarına göre sırala."
            d_html = sayfa_html_uret(
                dosya_adi=ilce_dosya,
                baslik=d_baslik,
                alt_baslik=d_h1,
                aciklama=d_aciklama,
                geri_link=f"./{il_dosya}",
                geri_metin=f"← {il}",
                ilce_serit_html=ilce_serit_d,
                yerler_ham=d_yerler,
                gp_veri=gp_veri,
                tarih=tarih,
                is_il=False,
                ilce_meta_listesi=None,
            )
            atomik_yaz(os.path.join(CIKTI_KLASOR, ilce_dosya), d_html)
            sitemap_urls.append(f"{CANLI_KOK}/rehberler/{ilce_dosya}")
            toplam_ilce_sayfa += 1

        il_ozetleri.append({
            "il": il,
            "dosya": il_dosya,
            "n": len(il_yerler),
            "p": sum(1 for y in il_yerler if y.get("google_puan")),
            "mz": sum(1 for y in il_yerler if y.get("muzekart") == "evet"),
            "ilceler": ilce_meta,
        })

    # Dizin index.html yaz
    toplam_yer = len(yerler)
    toplam_puanli = sum(1 for y in yerler if y.get("google_puan"))
    toplam_mzk = sum(1 for y in yerler if y.get("muzekart") == "evet")
    atomik_yaz(
        os.path.join(CIKTI_KLASOR, "index.html"),
        dizin_html_uret(il_ozetleri, toplam_yer, toplam_puanli, toplam_mzk, toplam_ilce_sayfa, tarih),
    )

    # Sitemap & robots.txt yaz
    bugun_iso = time.strftime("%Y-%m-%d")
    sm_satirlari = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">',
    ]
    for u in sitemap_urls:
        sm_satirlari.append(f"  <url><loc>{html_esc(u)}</loc><lastmod>{bugun_iso}</lastmod></url>")
    sm_satirlari.append("</urlset>\n")
    atomik_yaz(SITEMAP_YOL, "\n".join(sm_satirlari))
    atomik_yaz(ROBOTS_YOL, f"User-agent: *\nAllow: /\n\nSitemap: {CANLI_KOK}/sitemap.xml\n")

    boyut_mb = sum(
        os.path.getsize(os.path.join(CIKTI_KLASOR, f))
        for f in os.listdir(CIKTI_KLASOR)
        if os.path.isfile(os.path.join(CIKTI_KLASOR, f))
    ) / 1048576
    print(
        f"Rehberler üretildi: {len(il_ozetleri)} il + {toplam_ilce_sayfa} ilçe + 1 dizin = "
        f"{len(il_ozetleri) + toplam_ilce_sayfa + 1} HTML ({boyut_mb:.2f} MB) | sitemap: {len(sitemap_urls)} URL"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
