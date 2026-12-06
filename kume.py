import math, collections

def agirlik(p):
    a = 0.5
    if p.get("wikipedia_tr") or p.get("wikidata_id"): a += 1.5
    if p.get("image_url"): a += 0.5
    if p.get("muzekart") == "evet": a += 1.5
    return a

def kumele(yerler, R=500, MIN_UYE=3, MIN_AGIRLIK=4.0):
    adaylar = [p for p in yerler if p["gizli"] != "evet" and p.get("onem") != "dusuk"]
    # ızgara (yaklaşık 0.005 derece = ~500m)
    H = 0.005
    izgara = collections.defaultdict(list)
    for i, p in enumerate(adaylar):
        izgara[(int(p["lat"] / H), int(p["lon"] / H))].append(i)
    def yakin(p, r):
        cx, cy = int(p["lat"] / H), int(p["lon"] / H)
        out = []
        for dx in (-2, -1, 0, 1, 2):
            for dy in (-2, -1, 0, 1, 2):
                for j in izgara.get((cx + dx, cy + dy), []):
                    q = adaylar[j]
                    d = mesafe_m(p["lat"], p["lon"], q["lat"], q["lon"])
                    if d <= r:
                        out.append((j, d))
        return out
    sira = sorted(range(len(adaylar)), key=lambda i: -agirlik(adaylar[i]))
    atandi, kumeler = set(), []
    for i in sira:
        if i in atandi:
            continue
        p = adaylar[i]
        uyeler = [j for j, d in yakin(p, R) if j not in atandi]
        if len(uyeler) < MIN_UYE:
            continue
        # merkezi üyelerin ağırlıklı ortalamasına kaydır, yeniden topla
        w = [agirlik(adaylar[j]) for j in uyeler]
        clat = sum(adaylar[j]["lat"] * x for j, x in zip(uyeler, w)) / sum(w)
        clon = sum(adaylar[j]["lon"] * x for j, x in zip(uyeler, w)) / sum(w)
        merkez = {"lat": clat, "lon": clon}
        uyeler = [j for j, d in yakin(merkez, R) if j not in atandi]
        if len(uyeler) < MIN_UYE:
            continue
        toplam_w = sum(agirlik(adaylar[j]) for j in uyeler)
        if toplam_w < MIN_AGIRLIK:
            continue
        atandi.update(uyeler)
        kumeler.append((merkez, [adaylar[j] for j in uyeler], toplam_w))
    return kumeler

def mesafe_m(lat1, lon1, lat2, lon2):
    dx = (lon1 - lon2) * 111320 * math.cos(math.radians(lat1))
    dy = (lat1 - lat2) * 110540
    return math.hypot(dx, dy)

def yuruyus_dk(uyeler):
    """En yakın komşu sırasıyla tahmini yürüyüş (4 km/s, yol kıvrımı x1.3)."""
    kalan = list(uyeler)
    kalan.sort(key=lambda p: (p["lat"], p["lon"]))
    cur = kalan.pop(0)
    toplam = 0.0
    while kalan:
        k = min(kalan, key=lambda q: mesafe_m(cur["lat"], cur["lon"], q["lat"], q["lon"]))
        toplam += mesafe_m(cur["lat"], cur["lon"], k["lat"], k["lon"])
        kalan.remove(k); cur = k
    return int(round(toplam * 1.3 / 1000 / 4 * 60))

def kume_kayitlari(yerler):
    cikti = []
    for n, (m, uyeler, w) in enumerate(sorted(kumele(yerler), key=lambda x: -x[2]), 1):
        uyeler.sort(key=lambda p: -agirlik(p))
        baslik = uyeler[0]
        ilce = collections.Counter(p["district"] for p in uyeler if p["district"]).most_common(1)
        gruplar = collections.Counter(p["grup"] for p in uyeler)
        cikti.append({
            "id": "k%d" % n, "ad": baslik["name"] + " çevresi", "city": baslik["city"],
            "district": ilce[0][0] if ilce else baslik["district"],
            "lat": round(m["lat"], 5), "lon": round(m["lon"], 5),
            "n": len(uyeler), "skor": round(w, 1), "mzk": sum(1 for p in uyeler if p.get("muzekart") == "evet"),
            "ziyaret_dk": sum(p.get("ziyaret_dk") or 20 for p in uyeler[:5]),
            "yuruyus_dk": yuruyus_dk(uyeler),
            "gruplar": dict(gruplar.most_common(4)),
            "ids": [p["id"] for p in uyeler],
            "r": int(max(mesafe_m(m["lat"], m["lon"], p["lat"], p["lon"]) for p in uyeler)) + 30,
        })
    return cikti
