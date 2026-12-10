"""Kültür Portalı'nın gezilecek yerler dizinini kaynak bağlantılarıyla kaydeder."""

import argparse
import json
import math
import re
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import Request, urlopen


TEMEL = "https://www.kulturportali.gov.tr"
LISTE = TEMEL + "/turkiye/genel/gezilecekyer"
ADRES = TEMEL + "/Moduller/GezilecekYerler.aspx/GezilecekYerleriFilitreliGetir"
SAYFA_BOYUTU = 100
VARSAYILAN_CIKTI = Path(__file__).resolve().parent.parent / "veri" / "kultur_portali_yerler.json"
DETAY_YOLU = re.compile(r"/turkiye/([^/]+)/gezilecekyer/[^/]+/?")


def sayfa_oku(numara, boyut=SAYFA_BOYUTU):
    sorgu = {
        "sira": numara, "sayi": str(boyut), "TurKod": "0",
        "TurizmTurKod": "0", "ilID": 0, "gorsel": False, "nearest": False,
        "aramaText": "", "etiket": "", "HariciEtiket": "", "lat": "0", "lang": "0",
    }
    istek = Request(ADRES, data=json.dumps(sorgu).encode(), headers={
        "Content-Type": "application/json; charset=utf-8",
        "Referer": LISTE,
        "User-Agent": "GeziPlanlayici/1.0 (+https://github.com/cisey/gezi-planlayici)",
    })
    for deneme in range(3):
        try:
            with urlopen(istek, timeout=25) as yanit:
                veri = json.load(yanit)["d"]
            return json.loads(veri) if isinstance(veri, str) else veri
        except (URLError, TimeoutError) as hata:
            if deneme == 2 or (isinstance(hata, HTTPError) and hata.code not in {408, 429, 500, 502, 503, 504}):
                raise
            bekle = hata.headers.get("Retry-After", "") if isinstance(hata, HTTPError) else ""
            time.sleep(int(bekle) if bekle.isdecimal() else 3 * (deneme + 1))


def kaydet(yol, veri):
    yol.parent.mkdir(parents=True, exist_ok=True)
    gecici = yol.with_suffix(".tmp")
    gecici.write_text(json.dumps(veri, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    gecici.replace(yol)


def satirlari_duzenle(satirlar, sayfa, toplam, boyut=SAYFA_BOYUTU):
    beklenen = min(boyut, toplam - (sayfa - 1) * boyut)
    if len(satirlar) != beklenen or any(int(r["KayitSayisi"]) != toplam for r in satirlar):
        raise ValueError(f"Sayfa {sayfa}: toplam veya sayfa boyutu değişti.")
    sonuc = []
    for satir in satirlar:
        adres = urlsplit(urljoin(TEMEL, satir["Url"]))
        eslesme = DETAY_YOLU.fullmatch(adres.path)
        ad = satir["Baslik"].strip()
        if adres.netloc != urlsplit(TEMEL).netloc or not eslesme or not ad:
            raise ValueError(f"Sayfa {sayfa}: geçersiz portal kaydı: {satir['Url']}")
        sonuc.append({"ad": ad, "il_slug": eslesme[1], "url": TEMEL + adres.path.rstrip("/")})
    return sonuc


def yinelenen_sayfalar(sayfalar):
    konumlar = defaultdict(list)
    for sayfa, satirlar in sayfalar.items():
        for satir in satirlar:
            konumlar[satir["url"]].append(int(sayfa))
    return sorted({sayfa for grup in konumlar.values() if len(grup) > 1 for sayfa in grup})


def sayfa_sinirini_duzelt(yerler, toplam):
    """Ardışık sayfalardaki tekrarları farklı sayfa boyutuyla kontrol eder."""
    tekrarlar = {i for i in range(SAYFA_BOYUTU, len(yerler), SAYFA_BOYUTU)
                 if yerler[i - 1]["url"] == yerler[i]["url"]}
    benzersiz = len({yer["url"] for yer in yerler})
    for sinir in sorted(tekrarlar):
        for boyut in (96, 84):
            if sinir % boyut == 0:
                continue
            sayfa = sinir // boyut + 1
            baslangic = (sayfa - 1) * boyut
            satirlar = satirlari_duzenle(sayfa_oku(sayfa, boyut), sayfa, toplam, boyut)
            aday = yerler[:baslangic] + satirlar + yerler[baslangic + boyut:]
            aday_benzersiz = len({yer["url"] for yer in aday})
            if aday_benzersiz > benzersiz:
                yerler, benzersiz = aday, aday_benzersiz
                break
    return yerler


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cikti", type=Path, default=VARSAYILAN_CIKTI)
    parser.add_argument("--yenile", action="store_true", help="Önceki sayfa kaydını kullanma.")
    args = parser.parse_args()
    kontrol = args.cikti.with_suffix(".sayfalar.json")
    ilk = sayfa_oku(1)
    toplam = int(ilk[0]["KayitSayisi"])
    ilk_sayfa = satirlari_duzenle(ilk, 1, toplam)
    sayfa_sayisi = math.ceil(toplam / SAYFA_BOYUTU)
    durum = {"toplam": toplam, "sayfalar": {"1": ilk_sayfa}}
    if kontrol.is_file() and not args.yenile:
        onceki = json.loads(kontrol.read_text(encoding="utf-8"))
        if onceki["toplam"] == toplam and onceki["sayfalar"].get("1") == ilk_sayfa:
            durum = onceki
    sayfalar = durum["sayfalar"]
    kaydet(kontrol, durum)
    print(f"Portal toplamı: {toplam} | Sayfa: {sayfa_sayisi} | Kayıtlı sayfa: {len(sayfalar)}", flush=True)
    eksik = []
    with ThreadPoolExecutor(max_workers=3) as havuz:
        isler = {havuz.submit(sayfa_oku, s): s for s in range(2, sayfa_sayisi + 1) if str(s) not in sayfalar}
        for is_ in as_completed(isler):
            sayfa = isler[is_]
            try:
                sayfalar[str(sayfa)] = satirlari_duzenle(is_.result(), sayfa, toplam)
            except (URLError, TimeoutError, ValueError, KeyError) as hata:
                eksik.append(sayfa)
                print(f"Sayfa {sayfa} alınamadı: {hata}", flush=True)
                continue
            kaydet(kontrol, durum)
            print(f"[{len(sayfalar)}/{sayfa_sayisi}] Sayfa {sayfa} kaydedildi.", flush=True)
    if eksik:
        raise SystemExit(f"Eksik sayfalar: {sorted(eksik)}. Aynı komut sonraki denemede eksikleri toplar.")
    tekrar = yinelenen_sayfalar(sayfalar)
    if tekrar:
        print(f"Tekrarlanan bağlantılar için yeniden okunacak sayfalar: {tekrar}", flush=True)
        with ThreadPoolExecutor(max_workers=3) as havuz:
            for sayfa, satirlar in zip(tekrar, havuz.map(sayfa_oku, tekrar)):
                sayfalar[str(sayfa)] = satirlari_duzenle(satirlar, sayfa, toplam)
        kaydet(kontrol, durum)
    yerler = [yer for s in range(1, sayfa_sayisi + 1) for yer in sayfalar[str(s)]]
    if yinelenen_sayfalar(sayfalar):
        yerler = sayfa_sinirini_duzelt(yerler, toplam)
    benzersiz = len({yer["url"] for yer in yerler})
    if len(yerler) != toplam or benzersiz != toplam:
        raise SystemExit(f"Eksik veya tekrar eden sayfa verisi: {len(yerler)} satır, {benzersiz} URL. --yenile ile deneyin.")
    durum["sayfalar"] = {
        str(s): yerler[(s - 1) * SAYFA_BOYUTU:s * SAYFA_BOYUTU]
        for s in range(1, sayfa_sayisi + 1)
    }
    kaydet(kontrol, durum)
    kaydet(args.cikti, {"kaynak": LISTE, "toplam": toplam, "yerler": yerler})
    print(f"{toplam} benzersiz portal bağlantısı kaydedildi: {args.cikti}")


if __name__ == "__main__":
    main()
