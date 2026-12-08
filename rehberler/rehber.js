(() => {
  "use strict";

  const dataEl = document.getElementById("veri");
  if (!dataEl) return;
  const V = JSON.parse(dataEl.textContent);
  const I = V.I || [];
  const IS_IL = Boolean(V.isIl);
  const ILCELER = V.D || [];

  const GRUP_META = {
    "Arkeoloji": { color: "#D55E00", icon: "🏛️" },
    "Kale ve Savunma": { color: "#0072B2", icon: "🏰" },
    "Müze": { color: "#CC79A7", icon: "🏺" },
    "Dini ve Mezar": { color: "#009E73", icon: "🕌" },
    "Tarihi Yapı ve Çarşı": { color: "#E69F00", icon: "🏪" },
    "Doğa": { color: "#56B4E9", icon: "🌿" },
    "Diğer": { color: "#6B7280", icon: "📍" },
  };
  const GRUP_SIRA = Object.keys(GRUP_META);
  const HARITA = "__MAP__";
  const LIM = 60;
  const ONIZ_N = 7;

  const $ = (id) => document.getElementById(id);
  const tabs = $("tabs");
  const chips = $("chips");
  const list = $("list");
  const mapEl = $("map");
  const yerSayisi = $("yerSayisi");
  const q = $("q");
  const ic = $("ic");
  const sirala = $("sirala");
  const mp = $("mp");
  const my = $("my");
  const donem = $("donem");
  const mzk = $("mzk");
  const nesecBox = $("nesecBox");

  let ana = "";
  let alt = "";
  let map = null;
  let katman = null;
  let konum = null;
  let ekstra = {};
  let sonImza = "";
  let qt = null;

  function esc(s) {
    return String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    }[c]));
  }

  function tl(s) {
    return String(s || "")
      .replace(/İ/g, "i")
      .replace(/I/g, "ı")
      .toLowerCase()
      .replace(/ş/g, "s")
      .replace(/ı/g, "i")
      .replace(/ğ/g, "g")
      .replace(/ü/g, "u")
      .replace(/ö/g, "o")
      .replace(/ç/g, "c")
      .replace(/â/g, "a")
      .replace(/î/g, "i")
      .replace(/û/g, "u");
  }

  function formatOy(n) {
    const num = Number(n || 0);
    if (num >= 10000) return `${Math.round(num / 100) / 10} B oy`.replace(".", ",");
    if (num >= 1000) return `${(num / 1000).toFixed(1).replace(".", ",")} B oy`;
    return `${num} oy`;
  }

  function formatPuan(p) {
    return Number(p).toFixed(1).replace(".", ",");
  }

  function km(lat1, lon1, lat2, lon2) {
    const rad = (d) => (d * Math.PI) / 180;
    const R = 6371;
    const dLat = rad(lat2 - lat1);
    const dLon = rad(lon2 - lon1);
    const a =
      Math.sin(dLat / 2) ** 2 +
      Math.cos(rad(lat1)) * Math.cos(rad(lat2)) * Math.sin(dLon / 2) ** 2;
    return 2 * R * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  }

  function uzak(x) {
    return konum && typeof x.la === "number" && typeof x.lo === "number"
      ? km(konum.lat, konum.lon, x.la, x.lo)
      : null;
  }

  function mesafeYazi(d) {
    return d < 1 ? `${Math.round(d * 1000)} m` : `${d.toFixed(1).replace(".", ",")} km`;
  }

  function konumAl(sonra) {
    if (!navigator.geolocation) {
      alert("Bu tarayıcıda konum özelliği desteklenmiyor.");
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) => {
        konum = { lat: pos.coords.latitude, lon: pos.coords.longitude };
        if (sonra) sonra();
      },
      () => {
        alert("Konum izni alınamadı.");
        if (sirala.value === "yakin") {
          sirala.value = "skor";
          draw();
        }
      },
      { enableHighAccuracy: false, timeout: 9000 }
    );
  }

  // Veri ön hazırlık
  const donemler = new Set();
  for (const x of I) {
    x._fn = tl(`${x.n} ${x.t} ${x.d || ""} ${x.dn || ""}`);
    if (x.dn) donemler.add(x.dn);
  }

  if (ic) {
    if (ILCELER.length >= 2) {
      ic.style.display = "";
      ic.innerHTML =
        `<option value="">Tüm ilçeler (${ILCELER.length})</option>` +
        ILCELER.map(([ad, slug, say]) => `<option value="${esc(ad)}">${esc(ad)} (${say})</option>`).join("");
    } else {
      ic.style.display = "none";
    }
  }

  if (donem) {
    const sortedDonem = [...donemler].sort((a, b) => a.localeCompare(b, "tr"));
    if (sortedDonem.length > 0) {
      donem.innerHTML =
        `<option value="">Tüm dönemler</option>` +
        sortedDonem.map((d) => `<option value="${esc(d)}">${esc(d)}</option>`).join("");
    } else {
      const lbl = donem.closest("label");
      if (lbl) lbl.style.display = "none";
    }
  }

  // Grup bazlı dinamik Bayesçi W değeri
  const WK = {};
  function yenileWK() {
    for (const k in WK) delete WK[k];
    const secIlce = ic && ic.style.display !== "none" ? ic.value : "";
    for (const x of I) {
      if (secIlce && x.d !== secIlce) continue;
      const g = x.g || "Diğer";
      if ((x.y || 0) > (WK[g] || 0)) WK[g] = x.y || 0;
    }
  }

  function sk(x) {
    if (!x.p || !x.y) return -1 + (x.wt || 0) * 0.01;
    const W = Math.max(50, Math.round((WK[x.g || "Diğer"] || 0) * 0.05));
    return (x.y / (x.y + W)) * x.p + (W / (x.y + W)) * 4.0;
  }

  function ok(x) {
    const txt = tl(q.value.trim());
    const p0 = parseFloat(String(mp.value || "").replace(",", ".")) || 0;
    const y0 = parseInt(my.value, 10) || 0;
    const ilceSec = ic && ic.style.display !== "none" ? ic.value : "";
    const donemSec = donem ? donem.value : "";
    if (ilceSec && x.d !== ilceSec) return false;
    if (donemSec && x.dn !== donemSec) return false;
    if (mzk && mzk.checked && !x.mz) return false;
    if (txt && !x._fn.includes(txt)) return false;
    if (p0 > 0 && (!x.p || x.p < p0)) return false;
    if (y0 > 0 && (!x.y || x.y < y0)) return false;
    return true;
  }

  function kiyas(a, b) {
    const s = sirala.value;
    if (s === "puan") {
      const ha = a.p ? 1 : 0;
      const hb = b.p ? 1 : 0;
      if (ha !== hb) return hb - ha;
      return (b.p || 0) - (a.p || 0) || (b.y || 0) - (a.y || 0) || (b.wt || 0) - (a.wt || 0) || a.n.localeCompare(b.n, "tr");
    }
    if (s === "yorum") {
      const ha = a.y ? 1 : 0;
      const hb = b.y ? 1 : 0;
      if (ha !== hb) return hb - ha;
      return (b.y || 0) - (a.y || 0) || (b.p || 0) - (a.p || 0) || (b.wt || 0) - (a.wt || 0) || a.n.localeCompare(b.n, "tr");
    }
    if (s === "onerilen") {
      const oa = (a.wt || 0) + (a.sc ? a.sc - 3.8 : 0);
      const ob = (b.wt || 0) + (b.sc ? b.sc - 3.8 : 0);
      return ob - oa || a.n.localeCompare(b.n, "tr");
    }
    if (s === "yakin") {
      if (!konum) return 0;
      return (uzak(a) ?? 1e9) - (uzak(b) ?? 1e9);
    }
    return sk(b) - sk(a) || (b.y || 0) - (a.y || 0) || a.n.localeCompare(b.n, "tr");
  }

  function satir(x) {
    const meta = GRUP_META[x.g] || GRUP_META["Diğer"];
    const puanHtml = x.p
      ? `<b>★ ${formatPuan(x.p)}</b><small>${esc(formatOy(x.y))}</small>`
      : `<b class="bos">—</b><small>puansız</small>`;

    const imgHtml = x.img
      ? `<img src="${esc(x.img)}" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()">`
      : "";

    const dm = uzak(x);
    const parcalar = [x.t];
    if (IS_IL && x.d) parcalar.push(x.d);
    if (x.s && x.s !== "değişken") parcalar.push(`⏱️ ${x.s}`);
    if (x.dn) parcalar.push(x.dn);
    if (dm != null) parcalar.push(`📍 ${mesafeYazi(dm)}`);

    const mzTag = x.mz ? `<span class="badge-mzk" title="Müzekart geçerli">🎫</span>` : "";
    const wikiBtn = x.w
      ? `<a class="wiki-btn" href="${esc(x.w)}" target="_blank" rel="noopener noreferrer" title="Vikipedi">📖</a>`
      : "";

    return `<div class="row">
      <div class="pt">${puanHtml}</div>
      <div class="thumb" style="background:${meta.color}22" aria-hidden="true"><span>${meta.icon}</span>${imgHtml}</div>
      <div class="body">
        <div class="nm">${esc(x.n)}${mzTag}</div>
        <div class="meta-tags">${esc(parcalar.filter(Boolean).join(" · "))}</div>
      </div>
      <div class="row-actions">
        ${wikiBtn}
        <a class="map-btn" href="${esc(x.l)}" target="_blank" rel="noopener noreferrer">${/[?&](query_place_id|cid)=/.test(x.l) ? "🗺️ Harita" : "📍 Konumu aç"}</a>
      </div>
    </div>`;
  }

  function enIyiKutusu(f, goster) {
    if (!goster) return "";
    let mxY = 0;
    for (const x of f) if ((x.y || 0) > mxY) mxY = x.y || 0;
    const WB = Math.max(250, Math.round(mxY * 0.05));
    const bs = (x) => {
      const y = x.y || 0;
      return (y / (y + WB)) * x.p + (WB / (y + WB)) * 4.0;
    };
    const NN = IS_IL ? 15 : 10;
    const CAP = IS_IL ? 4 : 3;
    const aday = f
      .filter((x) => x.p && x.p >= 4.3 && (x.y || 0) >= 10)
      .sort((a, b) => bs(b) - bs(a) || (b.y || 0) - (a.y || 0));

    if (aday.length < 3) return "";
    const sec = [];
    const yedek = [];
    const sc = {};
    for (const x of aday) {
      if (sec.length < NN && (sc[x.g] || 0) < CAP) {
        sc[x.g] = (sc[x.g] || 0) + 1;
        sec.push(x);
      } else {
        yedek.push(x);
      }
    }
    if (sec.length < NN) {
      sec.push(...yedek.slice(0, NN - sec.length));
      sec.sort((a, b) => bs(b) - bs(a) || (b.y || 0) - (a.y || 0));
    }

    return `<h2 class="eniyi-h">⭐ En İyi ${sec.length}</h2>
      <div class="card-group">${sec.map(satir).join("")}</div>
      <p class="eniyi-not"><b>Bu liste nasıl seçildi?</b> Google Haritalar puanı <b>4,3 ve üzeri</b>, yorumu en az <b>10</b> olan yerler arasından puan ve yorum sayısı birlikte tartılarak seçilir. Çeşitlilik için aynı kategoriden en fazla ${CAP} durak gösterilir.</p>`;
  }

  function haritaCiz(f) {
    list.style.display = "none";
    mapEl.style.display = "block";
    if (!map && typeof L !== "undefined") {
      map = L.map("map");
      L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
        maxZoom: 19,
        attribution: "© OpenStreetMap",
      }).addTo(map);
    }
    if (!map) return;
    setTimeout(() => map.invalidateSize(), 60);
    if (katman) map.removeLayer(katman);

    const pts = f.filter((x) => typeof x.la === "number" && typeof x.lo === "number");
    katman = L.markerClusterGroup
      ? L.markerClusterGroup({ chunkedLoading: true, maxClusterRadius: 48, disableClusteringAtZoom: 15 })
      : L.featureGroup();

    const isaretler = pts.map((x) => {
      const meta = GRUP_META[x.g] || GRUP_META["Diğer"];
      const puanStr = x.p ? `⭐ ${formatPuan(x.p)} · ${formatOy(x.y)}` : "Puan yok";
      const wikiStr = x.w ? ` · <a href="${esc(x.w)}" target="_blank" rel="noopener noreferrer">Vikipedi</a>` : "";
      return L.circleMarker([x.la, x.lo], {
        radius: 7,
        weight: 2,
        color: "#fff",
        fillColor: meta.color,
        fillOpacity: 0.92,
      }).bindPopup(
        `<b>${esc(x.n)}</b>${x.mz ? " 🎫" : ""}<br>${esc(puanStr)}<br><small>${esc(x.t)}${x.d ? " · " + esc(x.d) : ""}</small><br><a href="${esc(x.l)}" target="_blank" rel="noopener noreferrer">Google Haritalar'da aç</a>${wikiStr}`
      );
    });

    if (katman.addLayers) katman.addLayers(isaretler);
    else isaretler.forEach((m) => katman.addLayer(m));
    katman.addTo(map);

    if (pts.length) {
      const bounds = L.latLngBounds(pts.map((x) => [x.la, x.lo]));
      map.fitBounds(bounds, { padding: [24, 24], maxZoom: 14 });
    } else {
      map.setView([38.9, 35.2], 6);
    }
  }

  function bolumHtml(it, k, onizleme) {
    if (onizleme) {
      let s = `<div class="card-group">${it.slice(0, ONIZ_N).map(satir).join("")}</div>`;
      if (it.length > ONIZ_N) {
        s += `<button type="button" class="gec" data-gec="${esc(k)}">${esc(k)} bölümünün tamamını gör (${it.length}) →</button>`;
      }
      return s;
    }
    const n = LIM + (ekstra[k] || 0);
    let s = `<div class="card-group">${it.slice(0, n).map(satir).join("")}</div>`;
    if (it.length > n) {
      s += `<button type="button" class="daha" data-k="${esc(k)}">Daha fazla göster (${it.length - n} yer daha)</button>`;
    }
    return s;
  }

  function hashYaz() {
    try {
      const p = new URLSearchParams();
      if (q.value.trim()) p.set("q", q.value.trim());
      if (mp.value) p.set("mp", mp.value);
      if (my.value) p.set("my", my.value);
      if (ic && ic.value) p.set("ic", ic.value);
      if (donem && donem.value) p.set("dn", donem.value);
      if (mzk && mzk.checked) p.set("mz", "1");
      if (sirala.value !== "skor" && sirala.value !== "yakin") p.set("s", sirala.value);
      if (ana && ana !== HARITA) {
        p.set("a", ana);
        if (alt) p.set("t", alt);
      }
      const str = p.toString();
      history.replaceState(null, "", location.pathname + location.search + (str ? `#${str}` : ""));
    } catch {
      /* sessiz geç */
    }
  }

  function hashOku() {
    try {
      const p = new URLSearchParams(location.hash.slice(1));
      if (p.get("q")) q.value = p.get("q");
      if (p.get("mp")) mp.value = p.get("mp");
      if (p.get("my")) my.value = p.get("my");
      if (ic && p.get("ic") && [...ic.options].some((o) => o.value === p.get("ic"))) ic.value = p.get("ic");
      if (donem && p.get("dn") && [...donem.options].some((o) => o.value === p.get("dn"))) donem.value = p.get("dn");
      if (mzk && p.get("mz") === "1") mzk.checked = true;
      const s0 = p.get("s");
      if (s0 && ["puan", "yorum", "onerilen", "skor"].includes(s0)) sirala.value = s0;
      const a0 = p.get("a");
      if (a0 && GRUP_SIRA.includes(a0)) {
        ana = a0;
        alt = p.get("t") || "";
      }
    } catch {
      /* sessiz geç */
    }
  }

  function draw() {
    yenileWK();
    const imza = [q.value, mp.value, my.value, ic ? ic.value : "", donem ? donem.value : "", mzk && mzk.checked ? 1 : 0, sirala.value, ana, alt].join("|");
    if (imza !== sonImza) {
      ekstra = {};
      sonImza = imza;
    }
    hashYaz();

    const f = I.filter(ok);
    yerSayisi.textContent = f.length;

    const arama = q.value.trim() !== "" || Boolean(mp.value) || Boolean(my.value) || Boolean(donem && donem.value) || Boolean(mzk && mzk.checked);
    const grupluGorunum = ana === "" && !arama && sirala.value === "skor";

    // Kategori sekmeleri
    const gCounts = {};
    for (const x of f) gCounts[x.g] = (gCounts[x.g] || 0) + 1;
    tabs.innerHTML =
      `<button type="button" role="tab" aria-selected="${ana === ""}" data-a="">✨ Tümü (${f.length})</button>` +
      GRUP_SIRA.filter((g) => gCounts[g]).map((g) => {
        const icon = GRUP_META[g].icon;
        return `<button type="button" role="tab" aria-selected="${ana === g}" data-a="${esc(g)}">${icon} ${esc(g)} (${gCounts[g]})</button>`;
      }).join("") +
      `<button type="button" role="tab" aria-selected="${ana === HARITA}" data-a="${HARITA}">🗺️ Harita</button>`;

    // Alt tür çipleri
    if (ana && ana !== HARITA) {
      const tCounts = {};
      for (const x of f) if (x.g === ana) tCounts[x.t] = (tCounts[x.t] || 0) + 1;
      const tKeys = Object.keys(tCounts).sort((a, b) => a.localeCompare(b, "tr"));
      if (tKeys.length > 1) {
        chips.innerHTML =
          `<button type="button" aria-pressed="${alt === ""}" data-s="">Hepsi</button>` +
          tKeys.map((t) => `<button type="button" aria-pressed="${alt === t}" data-s="${esc(t)}">${esc(t)} (${tCounts[t]})</button>`).join("");
        chips.style.display = "";
      } else {
        chips.style.display = "none";
      }
    } else {
      chips.style.display = "none";
    }

    if (ana === HARITA) {
      const hSec = f;
      haritaCiz(hSec);
      return;
    }

    mapEl.style.display = "none";
    list.style.display = "";

    const sec = f.filter((x) => !ana || (x.g === ana && (!alt || x.t === alt)));
    if (sec.length === 0) {
      list.innerHTML = `<p class="none">Seçili filtrelere uyan yer bulunamadı.</p>`;
      return;
    }

    if (grupluGorunum) {
      let out = enIyiKutusu(f, true);
      for (const g of GRUP_SIRA) {
        const it = sec.filter((x) => x.g === g);
        if (!it.length) continue;
        it.sort(kiyas);
        out += `<h2>${GRUP_META[g].icon} ${esc(g)} (${it.length})</h2>` + bolumHtml(it, g, true);
      }
      list.innerHTML = out;
      return;
    }

    sec.sort(kiyas);
    const baslik = ana ? `${GRUP_META[ana].icon} ${ana}${alt ? " · " + alt : ""} (${sec.length})` : `Sıralı Liste (${sec.length})`;
    list.innerHTML = `<h2>${esc(baslik)}</h2>` + bolumHtml(sec, "liste", false);
  }

  // Rastgele öneri kutusu
  function rastgeleCek() {
    const f = I.filter(ok);
    let adaylar = f.filter((x) => x.p && x.p >= 4.4 && (x.y || 0) >= 20);
    if (adaylar.length < 3) adaylar = f.filter((x) => x.p && x.p >= 4.0);
    if (adaylar.length < 3) adaylar = f.slice();
    const havuz = adaylar.slice();
    for (let i = havuz.length - 1; i > 0; i--) {
      const j = Math.floor(Math.random() * (i + 1));
      [havuz[i], havuz[j]] = [havuz[j], havuz[i]];
    }
    const secilen = havuz.slice(0, 3);
    nesecBox.style.display = "block";
    nesecBox.innerHTML =
      `<h4>🎲 Şunlara göz at</h4>` +
      (secilen.length
        ? secilen
            .map((x) => {
              const pMetin = x.p ? ` · ⭐ ${formatPuan(x.p)} · ${formatOy(x.y)}` : "";
              return `<a class="ny" href="${esc(x.l)}" target="_blank" rel="noopener noreferrer">${esc(x.n)}${x.mz ? " 🎫" : ""}<small>${esc(x.t)}${x.d ? " · " + esc(x.d) : ""}${esc(pMetin)}</small></a>`;
            })
            .join("")
        : `<div style="font-size:13px;color:var(--muted)">Bu filtreyle uygun yer bulunamadı.</div>`) +
      `<button type="button" id="nyTekrar">🔄 Başka öner</button><button type="button" id="nyKapat">✕ Kapat</button>`;
    $("nyTekrar").onclick = rastgeleCek;
    $("nyKapat").onclick = () => {
      nesecBox.style.display = "none";
    };
  }

  // Olay bağları
  tabs.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    ana = b.dataset.a || "";
    alt = "";
    draw();
  });
  chips.addEventListener("click", (e) => {
    const b = e.target.closest("button");
    if (!b) return;
    alt = b.dataset.s || "";
    draw();
  });
  list.addEventListener("click", (e) => {
    const dBtn = e.target.closest(".daha");
    if (dBtn) {
      const scrollY = window.scrollY;
      const key = dBtn.dataset.k;
      ekstra[key] = (ekstra[key] || 0) + 60;
      draw();
      window.scrollTo(0, scrollY);
      return;
    }
    const gBtn = e.target.closest(".gec");
    if (gBtn) {
      ana = gBtn.dataset.gec;
      alt = "";
      draw();
      tabs.scrollIntoView({ behavior: "smooth", block: "start" });
    }
  });

  q.addEventListener("input", () => {
    clearTimeout(qt);
    qt = setTimeout(draw, 180);
  });
  mp.addEventListener("input", () => {
    clearTimeout(qt);
    qt = setTimeout(draw, 220);
  });
  my.addEventListener("input", () => {
    clearTimeout(qt);
    qt = setTimeout(draw, 220);
  });
  if (ic) ic.addEventListener("change", draw);
  if (donem) donem.addEventListener("change", draw);
  if (mzk) mzk.addEventListener("change", draw);
  sirala.addEventListener("change", () => {
    if (sirala.value === "yakin" && !konum) {
      konumAl(draw);
      return;
    }
    draw();
  });

  $("btnRastgele").addEventListener("click", rastgeleCek);
  $("btnPaylas").addEventListener("click", () => {
    hashYaz();
    const u = location.href;
    if (navigator.share) {
      navigator.share({ title: document.title, url: u }).catch(() => {});
    } else if (navigator.clipboard) {
      navigator.clipboard.writeText(u).then(() => {
        const b = $("btnPaylas");
        b.textContent = "✓ Link kopyalandı";
        setTimeout(() => {
          b.textContent = "🔗 Paylaş";
        }, 1800);
      });
    } else {
      prompt("Bağlantıyı kopyala:", u);
    }
  });
  $("btnWa").addEventListener("click", () => {
    hashYaz();
    window.open(`https://wa.me/?text=${encodeURIComponent(document.title + " " + location.href)}`, "_blank");
  });
  $("btnSifirla").addEventListener("click", () => {
    q.value = "";
    mp.value = "";
    my.value = "";
    if (ic) ic.value = "";
    if (donem) donem.value = "";
    if (mzk) mzk.checked = false;
    sirala.value = "skor";
    ana = "";
    alt = "";
    nesecBox.style.display = "none";
    draw();
  });

  // Açık / Koyu tema anahtarı
  const temaBtn = $("temaBtn");
  function syncTemaBtn() {
    const koyu = (document.documentElement.dataset.tema || "dark") === "dark";
    temaBtn.textContent = koyu ? "☀️ Açık" : "🌙 Koyu";
  }
  temaBtn.addEventListener("click", () => {
    const mevcut = document.documentElement.dataset.tema || "dark";
    const yeni = mevcut === "dark" ? "light" : "dark";
    document.documentElement.dataset.tema = yeni;
    try {
      localStorage.setItem("tema", yeni);
    } catch {
      /* sessiz geç */
    }
    syncTemaBtn();
  });
  syncTemaBtn();

  // Masaüstünde filtre çekmecesini açık başlat
  const fdr = $("fdr");
  if (fdr && window.innerWidth >= 700) fdr.open = true;

  hashOku();
  draw();
})();
