# -*- coding: utf-8 -*-
"""
Siteyi arama motorlarından gizler (Google, Bing vb. sayfaları listelemesin).

KULLANIM (Windows):
1. Bu dosyayı gezi-planlayici klasörüne koy (index.html ile aynı yer).
2. Çift tıkla ya da: python gizle_arama_motoru.py
3. Sonra GitHub Desktop / git ile değişiklikleri gönder (commit + push).

Ne yapar:
- index.html ve rehberler/*.html içine <meta name="robots" content="noindex, nofollow"> ekler
- sitemap.xml dosyasını siler, robots.txt içindeki "Sitemap:" satırını kaldırır
- rehber_uret.py'yi yamar: rehberler yeniden üretilince noindex ve "sitemap yok" korunur
Tekrar çalıştırmak güvenlidir (yaptığını tekrar yapmaz).
Not: Zaten listelenmiş sayfaların Google'dan düşmesi birkaç hafta sürebilir.
"""
import os, re, sys

KOK = os.path.dirname(os.path.abspath(__file__))
META = '<meta name="robots" content="noindex, nofollow">'


def oku(p):
    with open(p, encoding="utf-8") as f:
        return f.read()


def yaz(p, t):
    with open(p, "w", encoding="utf-8", newline="") as f:
        f.write(t)


def meta_ekle(yol):
    t = oku(yol)
    if 'name="robots"' in t:
        return False
    yeni, n = re.subn(r'(<meta charset="[^"]*">)', r"\1\n" + META, t, count=1, flags=re.I)
    if n == 0:
        return False
    yaz(yol, yeni)
    return True


def main():
    degisen = 0
    ana = os.path.join(KOK, "index.html")
    if not os.path.exists(ana):
        print("HATA: index.html bulunamadı. Bu dosyayı gezi-planlayici klasörüne koy.")
        return 1
    degisen += meta_ekle(ana)
    rk = os.path.join(KOK, "rehberler")
    if os.path.isdir(rk):
        for fn in os.listdir(rk):
            if fn.endswith(".html"):
                degisen += meta_ekle(os.path.join(rk, fn))
    print("noindex eklenen sayfa:", degisen)

    sm = os.path.join(KOK, "sitemap.xml")
    if os.path.exists(sm):
        os.remove(sm)
        print("sitemap.xml silindi")
    yaz(os.path.join(KOK, "robots.txt"), "User-agent: *\nAllow: /\n")
    print("robots.txt güncellendi (Sitemap satırı kaldırıldı)")

    gen = os.path.join(KOK, "rehber_uret.py")
    if os.path.exists(gen):
        t = oku(gen)
        if "noindex" not in t:
            t = t.replace('<link rel="canonical" href="{html_esc(canon)}">',
                          '<meta name="robots" content="noindex, nofollow">\n<link rel="canonical" href="{html_esc(canon)}">')
            t = t.replace('<link rel="canonical" href="{CANLI_KOK}/rehberler/">',
                          '<meta name="robots" content="noindex, nofollow">\n<link rel="canonical" href="{CANLI_KOK}/rehberler/">')
            t = t.replace('    atomik_yaz(SITEMAP_YOL, "\\n".join(sm_satirlari))\n',
                          '    # sitemap kapalı (siteyi arama motorlarından gizli tutuyoruz)\n')
            t = t.replace('    atomik_yaz(ROBOTS_YOL, f"User-agent: *\\nAllow: /\\n\\nSitemap: {CANLI_KOK}/sitemap.xml\\n")\n',
                          '    atomik_yaz(ROBOTS_YOL, "User-agent: *\\nAllow: /\\n")\n')
            yaz(gen, t)
            print("rehber_uret.py yamandı")
    print("\nBitti. Şimdi değişiklikleri GitHub'a gönder (commit + push).")
    return 0


if __name__ == "__main__":
    kod = main()
    if sys.stdin and sys.stdin.isatty():
        input("Kapatmak için Enter'a bas...")
    sys.exit(kod)
