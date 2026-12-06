(() => {
  "use strict";

  const STORAGE_KEYS = {
    VOTES: "gezi_votes_v1",
    NAME: "gezi_user_name_v1",
    FRIENDS: "gezi_friends_v1",
  };

  const GROUP_META = {
    "Arkeoloji": { color: "#D55E00", icon: "🏛️" },
    "Kale ve Savunma": { color: "#0072B2", icon: "🏰" },
    "Müze": { color: "#CC79A7", icon: "🏺" },
    "Dini ve Mezar": { color: "#009E73", icon: "🕌" },
    "Tarihi Yapı ve Çarşı": { color: "#E69F00", icon: "🏪" },
    "Doğa": { color: "#56B4E9", icon: "🌿" },
    "Diğer": { color: "#6B7280", icon: "📍" },
  };

  const PERIOD_ORDER = [
    "Neolitik / Kalkolitik",
    "Tunç Çağı",
    "Demir Çağı / Hitit-Asur",
    "Helenistik / Roma",
    "Bizans / Erken İslam",
    "Selçuklu / Beylikler",
    "Osmanlı",
    "Cumhuriyet",
  ];

  // Bellek içi yedek depo (localStorage erişimi engellenirse çökmeyi önler)
  const memoryStore = {};
  function storageGet(key, fallback) {
    try {
      const raw = window.localStorage.getItem(key);
      return raw !== null ? JSON.parse(raw) : fallback;
    } catch {
      return Object.prototype.hasOwnProperty.call(memoryStore, key)
        ? memoryStore[key]
        : fallback;
    }
  }

  function storageSet(key, value) {
    memoryStore[key] = value;
    try {
      window.localStorage.setItem(key, JSON.stringify(value));
    } catch {
      // Sessizce bellek içi depoda tutmaya devam et
    }
  }

  function foldTr(text) {
    return String(text || "")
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

  function escapeHtml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&#39;");
  }

  function escapeXml(str) {
    return String(str || "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;")
      .replace(/'/g, "&apos;");
  }

  // UTF-8 uyumlu URL-güvenli Base64
  function encodeShareCode(payload) {
    const json = JSON.stringify(payload);
    const bytes = new TextEncoder().encode(json);
    let bin = "";
    for (let i = 0; i < bytes.length; i++) {
      bin += String.fromCharCode(bytes[i]);
    }
    return btoa(bin).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
  }

  function decodeShareCode(input) {
    let code = String(input || "").trim();
    const hashIdx = code.indexOf("#k=");
    if (hashIdx !== -1) {
      code = code.slice(hashIdx + 3);
    } else if (code.startsWith("k=")) {
      code = code.slice(2);
    }
    code = code.split("&")[0].trim();
    if (!code) throw new Error("Boş kod");

    let b64 = code.replace(/-/g, "+").replace(/_/g, "/");
    while (b64.length % 4 !== 0) b64 += "=";
    const bin = atob(b64);
    const bytes = new Uint8Array(bin.length);
    for (let i = 0; i < bin.length; i++) {
      bytes[i] = bin.charCodeAt(i);
    }
    const json = new TextDecoder().decode(bytes);
    const obj = JSON.parse(json);
    if (!obj || obj.v !== 1 || typeof obj.n !== "string") {
      throw new Error("Geçersiz paylaşım kodu biçimi");
    }
    return {
      n: obj.n.trim() || "Arkadaş",
      g: Array.isArray(obj.g) ? obj.g.map(String) : [],
      b: Array.isArray(obj.b) ? obj.b.map(String) : [],
      x: Array.isArray(obj.x) ? obj.x.map(String) : [],
    };
  }

  function haversineKm(lat1, lon1, lat2, lon2) {
    const R = 6371;
    const toRad = (d) => (d * Math.PI) / 180;
    const dLat = toRad(lat2 - lat1);
    const dLon = toRad(lon2 - lon1);
    const a =
      Math.sin(dLat / 2) * Math.sin(dLat / 2) +
      Math.cos(toRad(lat1)) * Math.cos(toRad(lat2)) * Math.sin(dLon / 2) * Math.sin(dLon / 2);
    return R * 2 * Math.atan2(Math.sqrt(a), Math.sqrt(1 - a));
  }

  const GMAPS_NAME_OVERRIDES = {
    "1231": "Pişirici Kasteli",
    "1229": "İhsanbey Kasteli",
    "999": "On Gözlü Köprü",
    "28": "Reji Kilisesi",
    "224": "Büyük Buğday Hanı",
    "225": "Büyük Buğday Hanı",
    "1060": "Halfeti Batık Minare",
    "779": "Beşikli Mağara",
    "2862": "Hemite Kaya Kabartması",
  };

  function cleanNameForMapsSearch(place) {
    if (GMAPS_NAME_OVERRIDES[place.id]) {
      return `${GMAPS_NAME_OVERRIDES[place.id]} ${place.city}`;
    }
    const base = String(place.name || "")
      .replace(/,/g, " ")
      .replace(/\s*\([^)]*\)\s*/g, " ")
      .replace(/\s+/g, " ")
      .trim();
    const clean = base || place.name;
    if (foldTr(clean).includes(foldTr(place.city))) {
      return clean;
    }
    return `${clean} ${place.city}`;
  }

  function buildGoogleMapsPlaceUrl(place) {
    const q = encodeURIComponent(cleanNameForMapsSearch(place));
    return `https://www.google.com/maps/search/${q}/@${place.lat},${place.lon},19z`;
  }

  function buildGoogleMapsCoordUrl(place) {
    return `https://www.google.com/maps/search/?api=1&query=${place.lat},${place.lon}`;
  }

  function formatDuration(mins) {
    if (mins < 60) return `~${mins} dk`;
    const h = Math.floor(mins / 60);
    const m = mins % 60;
    return m > 0 ? `~${h} sa ${m} dk` : `~${h} sa`;
  }

  // Uygulama Durumu
  const state = {
    places: [],
    placesById: new Map(),
    votes: storageGet(STORAGE_KEYS.VOTES, {}),
    userName: storageGet(STORAGE_KEYS.NAME, ""),
    friends: storageGet(STORAGE_KEYS.FRIENDS, []),
    filters: {
      search: "",
      status: "all",
      cities: new Set(),
      districts: new Set(),
      groups: new Set(),
      types: new Set(),
      durations: new Set(),
      periods: new Set(),
      together: "",
      showUnimportantMounds: false,
      showHidden: false,
      onlyMuzekart: false,
    },
    nearby: {
      active: false,
      lat: null,
      lon: null,
      radiusKm: 30,
    },
    planStartByCity: {},
    activeTab: "kesfet",
    filteredPlaces: [],
  };

  let map = null;
  let clusterGroup = null;
  let userLocMarker = null;
  let toastTimer = null;

  function showToast(msg) {
    const el = document.getElementById("toast");
    el.textContent = msg;
    el.classList.remove("hidden");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.add("hidden"), 2800);
  }

  function isDefaultHidden(place) {
    if (place.gizli === "evet" && !state.filters.showHidden) return true;
    if (place.gizli !== "evet" && !state.filters.showUnimportantMounds) {
      if (place.onem === "dusuk") return true;
      if (place.onem === undefined) {
        const isMoundOrHill = place.tur === "Höyük" || place.tur === "Tepe / Dağ";
        if (isMoundOrHill && !place.wikipedia_tr && !place.image_url) return true;
      }
    }
    return false;
  }

  function getDurationBucket(dk) {
    if (dk <= 25) return "kisa";
    if (dk <= 75) return "orta";
    return "uzun";
  }

  function getPlaceVoteStats(placeId) {
    const myVote = state.votes[placeId] || "";
    const stars = myVote === "g" ? [state.userName || "Ben"] : [];
    const maybes = myVote === "b" ? [state.userName || "Ben"] : [];
    const nos = myVote === "x" ? [state.userName || "Ben"] : [];

    for (const f of state.friends) {
      if (f.g.includes(placeId)) stars.push(f.n);
      else if (f.b.includes(placeId)) maybes.push(f.n);
      else if (f.x.includes(placeId)) nos.push(f.n);
    }

    return {
      myVote,
      stars,
      maybes,
      nos,
      totalPeople: 1 + state.friends.length,
    };
  }

  function matchesBaseFilters(place, ignoreKey = "") {
    if (isDefaultHidden(place)) return false;

    const f = state.filters;
    if (state.kumeSet && !state.kumeSet.has(place.id)) return false;
    if (f.onlyMuzekart && place.muzekart !== "evet") return false;
    if (f.search) {
      const q = foldTr(f.search);
      if (!place._foldedName.includes(q) && !place._foldedCity.includes(q)) return false;
    }

    const myVote = state.votes[place.id] || "";
    if (f.status === "new" && myVote !== "") return false;
    if (f.status === "g" && myVote !== "g") return false;
    if (f.status === "b" && myVote !== "b") return false;
    if (f.status === "x" && myVote !== "x") return false;

    if (ignoreKey !== "cities" && f.cities.size > 0 && !f.cities.has(place.city)) return false;
    if (ignoreKey !== "districts" && f.districts.size > 0 && !f.districts.has(place.district)) return false;
    if (ignoreKey !== "groups" && f.groups.size > 0 && !f.groups.has(place.grup)) return false;
    if (ignoreKey !== "types" && f.types.size > 0 && !f.types.has(place.tur)) return false;
    if (ignoreKey !== "durations" && f.durations.size > 0 && !f.durations.has(getDurationBucket(place.ziyaret_dk))) {
      return false;
    }
    if (ignoreKey !== "periods" && f.periods.size > 0 && !f.periods.has(place.donem)) return false;

    if (f.together && state.friends.length > 0) {
      const stats = getPlaceVoteStats(place.id);
      if (f.together === "all_star" && stats.stars.length < stats.totalPeople) return false;
      if (f.together === "min2_star" && stats.stars.length < 2) return false;
      if (f.together === "no_x" && stats.nos.length > 0) return false;
    }

    if (state.nearby.active && state.nearby.lat !== null) {
      const dist = haversineKm(state.nearby.lat, state.nearby.lon, place.lat, place.lon);
      place._distKm = dist;
      if (state.nearby.radiusKm > 0 && dist > state.nearby.radiusKm) return false;
    } else {
      place._distKm = null;
    }

    return true;
  }

  function applyFiltersAndRender() {
    const filtered = state.places.filter((p) => matchesBaseFilters(p));
    if (state.nearby.active && state.nearby.lat !== null) {
      filtered.sort((a, b) => (a._distKm ?? 99999) - (b._distKm ?? 99999));
    }
    else filtered.sort((x, y) => y._w - x._w || x.name.localeCompare(y.name, "tr"));
    state.filteredPlaces = filtered;

    syncIlSelect();
    renderStatusCounts();
    renderFilterChips();
    renderPlaceList();
    renderMapMarkers();
    updateFilterBadge();

    if (state.activeTab === "ortak") renderOrtakTab();
    if (state.activeTab === "plan") renderPlanTab();
  }

  function renderStatusCounts() {
    let g = 0;
    let b = 0;
    let x = 0;
    for (const p of state.places) {
      const v = state.votes[p.id];
      if (v === "g") g++;
      else if (v === "b") b++;
      else if (v === "x") x++;
    }
    document.getElementById("cntG").textContent = g;
    document.getElementById("cntB").textContent = b;
    document.getElementById("cntX").textContent = x;
    document.getElementById("countBadge").textContent = state.filteredPlaces.length;
    document.getElementById("sheetSummaryText").textContent =
      `${state.filteredPlaces.length} yer • ⭐ ${g} • Yukarı çek`;
  }

  function updateFilterBadge() {
    const f = state.filters;
    let count = 0;
    if (f.cities.size) count++;
    if (f.districts.size) count++;
    if (f.groups.size) count++;
    if (f.types.size) count++;
    if (f.durations.size) count++;
    if (f.periods.size) count++;
    if (f.together) count++;
    if (f.showUnimportantMounds) count++;
    if (f.showHidden) count++;
    if (f.onlyMuzekart) count++;

    const badge = document.getElementById("activeFilterBadge");
    const clearInline = document.getElementById("clearFiltersInlineBtn");
    if (count > 0) {
      badge.textContent = count;
      badge.classList.remove("hidden");
      clearInline.classList.remove("hidden");
    } else {
      badge.classList.add("hidden");
      clearInline.classList.add("hidden");
    }
  }

  function renderChipGroup(containerId, itemsMap, selectedSet, onToggle) {
    const container = document.getElementById(containerId);
    container.innerHTML = "";
    for (const [label, count] of itemsMap.entries()) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chip" + (selectedSet.has(label) ? " active" : "");
      btn.innerHTML = `${escapeHtml(label)} <span class="chip-cnt">${count}</span>`;
      btn.addEventListener("click", () => onToggle(label));
      container.appendChild(btn);
    }
  }

  function renderFilterChips() {
    // İller
    const cityCounts = new Map();
    for (const p of state.places) {
      if (matchesBaseFilters(p, "cities")) {
        cityCounts.set(p.city, (cityCounts.get(p.city) || 0) + 1);
      }
    }
    const sortedCities = new Map([...cityCounts.entries()].sort((a, b) => a[0].localeCompare(b[0], "tr")));
    renderChipGroup("cityChips", sortedCities, state.filters.cities, (city) => {
      if (state.filters.cities.has(city)) state.filters.cities.delete(city);
      else state.filters.cities.add(city);
      // Seçili ilçelerden artık geçerli olmayanları temizle
      if (state.filters.cities.size > 0) {
        const validDistricts = new Set(
          state.places.filter((p) => state.filters.cities.has(p.city)).map((p) => p.district)
        );
        for (const d of [...state.filters.districts]) {
          if (!validDistricts.has(d)) state.filters.districts.delete(d);
        }
      }
      applyFiltersAndRender();
    });

    // İlçeler (seçili illere bağlı)
    const distCounts = new Map();
    for (const p of state.places) {
      if (!p.district) continue;
      if (state.filters.cities.size > 0 && !state.filters.cities.has(p.city)) continue;
      if (matchesBaseFilters(p, "districts")) {
        distCounts.set(p.district, (distCounts.get(p.district) || 0) + 1);
      }
    }
    const sortedDist = new Map([...distCounts.entries()].sort((a, b) => a[0].localeCompare(b[0], "tr")));
    renderChipGroup("districtChips", sortedDist, state.filters.districts, (dist) => {
      if (state.filters.districts.has(dist)) state.filters.districts.delete(dist);
      else state.filters.districts.add(dist);
      applyFiltersAndRender();
    });

    // Gruplar
    const groupCounts = new Map();
    for (const p of state.places) {
      if (matchesBaseFilters(p, "groups")) {
        groupCounts.set(p.grup, (groupCounts.get(p.grup) || 0) + 1);
      }
    }
    const sortedGroups = new Map(
      Object.keys(GROUP_META)
        .filter((g) => groupCounts.has(g) || state.filters.groups.has(g))
        .map((g) => [g, groupCounts.get(g) || 0])
    );
    renderChipGroup("groupChips", sortedGroups, state.filters.groups, (grup) => {
      if (state.filters.groups.has(grup)) state.filters.groups.delete(grup);
      else state.filters.groups.add(grup);
      applyFiltersAndRender();
    });

    // Türler
    const typeCounts = new Map();
    for (const p of state.places) {
      if (state.filters.groups.size > 0 && !state.filters.groups.has(p.grup)) continue;
      if (matchesBaseFilters(p, "types")) {
        typeCounts.set(p.tur, (typeCounts.get(p.tur) || 0) + 1);
      }
    }
    const sortedTypes = new Map([...typeCounts.entries()].sort((a, b) => a[0].localeCompare(b[0], "tr")));
    renderChipGroup("typeChips", sortedTypes, state.filters.types, (tur) => {
      if (state.filters.types.has(tur)) state.filters.types.delete(tur);
      else state.filters.types.add(tur);
      applyFiltersAndRender();
    });

    // Süre sayaçları
    const durCounts = { kisa: 0, orta: 0, uzun: 0 };
    for (const p of state.places) {
      if (matchesBaseFilters(p, "durations")) {
        durCounts[getDurationBucket(p.ziyaret_dk)]++;
      }
    }
    document.querySelectorAll("#durationChips .chip").forEach((btn) => {
      const key = btn.dataset.dur;
      btn.classList.toggle("active", state.filters.durations.has(key));
      btn.querySelector("[data-dur-cnt]").textContent = durCounts[key] || 0;
    });
    document.querySelectorAll("#quickDur .pill").forEach((b) => {
      b.classList.toggle("active", state.filters.durations.has(b.dataset.qdur));
    });

    // Dönemler
    const periodCounts = new Map();
    for (const p of state.places) {
      if (!p.donem) continue;
      if (matchesBaseFilters(p, "periods")) {
        periodCounts.set(p.donem, (periodCounts.get(p.donem) || 0) + 1);
      }
    }
    const sortedPeriods = new Map(
      PERIOD_ORDER.filter((d) => periodCounts.has(d) || state.filters.periods.has(d)).map((d) => [
        d,
        periodCounts.get(d) || 0,
      ])
    );
    renderChipGroup("periodChips", sortedPeriods, state.filters.periods, (per) => {
      if (state.filters.periods.has(per)) state.filters.periods.delete(per);
      else state.filters.periods.add(per);
      applyFiltersAndRender();
    });

    // Birlikte süzgeç görünürlüğü
    const tgWrap = document.getElementById("togetherFiltersGroup");
    if (state.friends.length > 0) {
      tgWrap.classList.remove("hidden");
      tgWrap.querySelectorAll(".chip").forEach((btn) => {
        btn.classList.toggle("active", state.filters.together === btn.dataset.together);
      });
    } else {
      tgWrap.classList.add("hidden");
    }
  }

  function createPlaceListItem(place, showShared = false) {
    const li = document.createElement("li");
    const myVote = state.votes[place.id] || "";
    li.className = "place-item" + (myVote === "x" ? " is-x" : "");
    const meta = GROUP_META[place.grup] || GROUP_META["Diğer"];

    const locText = place.district ? `${place.city} / ${place.district}` : place.city;
    const stats = state.friends.length > 0 ? getPlaceVoteStats(place.id) : null;

    let voteBadge = "";
    if (myVote === "g") voteBadge = `<span class="vote-tag g">⭐ Gidelim</span>`;
    else if (myVote === "b") voteBadge = `<span class="vote-tag b">🤔 Belki</span>`;
    else if (myVote === "x") voteBadge = `<span class="vote-tag x">✖ İstemiyoruz</span>`;

    const sharedBadge =
      stats && (showShared || stats.stars.length > 0)
        ? `<span class="shared-tag">${stats.stars.length}/${stats.totalPeople} ⭐</span>`
        : "";

    const hiddenTag =
      place.gizli === "evet" && place.gizli_sebep
        ? `<span class="hidden-reason-tag">${escapeHtml(place.gizli_sebep)}</span>`
        : "";

    const mzTag = place.muzekart === "evet" ? `<span class="mzk-tag" title="Müzekart ile girilebilir">🎫 Müzekart</span>` : "";

    const distTag =
      place._distKm !== null && place._distKm !== undefined
        ? `<span class="dist-tag">${place._distKm.toFixed(1)} km</span>`
        : "";

    li.innerHTML = `
      <div class="place-item-main">
        <div class="place-item-title">
          <span>${meta.icon}</span>
          <span>${escapeHtml(place.name)}</span>
          ${mzTag}
          ${hiddenTag}
        </div>
        <div class="place-item-sub">
          <span>${escapeHtml(locText)}</span>
          <span>•</span>
          <span>${escapeHtml(place.tur)}</span>
          <span>•</span>
          <span>${escapeHtml(place.ziyaret_suresi)}</span>
          ${distTag}
        </div>
      </div>
      <div class="place-item-right">
        ${sharedBadge}
        ${myVote === "g" ? "" : voteBadge}
        <button type="button" class="star-btn ${myVote === "g" ? "on" : ""}" aria-label="Gideceğim yerlere ekle / çıkar" title="Gideceğim">${myVote === "g" ? "⭐" : "☆"}</button>
      </div>
    `;
    li.querySelector(".star-btn").addEventListener("click", (ev) => {
      ev.stopPropagation();
      const btn = ev.currentTarget;
      if (state.votes[place.id] === "g") delete state.votes[place.id];
      else state.votes[place.id] = "g";
      storageSet(STORAGE_KEYS.VOTES, state.votes);
      const on = state.votes[place.id] === "g";
      btn.classList.toggle("on", on);
      btn.textContent = on ? "⭐" : "☆";
      renderStatusCounts();
    });

    li.addEventListener("click", () => {
      openPlaceDetail(place.id);
      if (map) {
        map.setView([place.lat, place.lon], Math.max(map.getZoom(), 12), { animate: true });
      }
    });
    return li;
  }

  let listShown = 100;
  function renderPlaceList(resetPaging = true) {
    if (resetPaging) listShown = 100;
    const listEl = document.getElementById("placeList");
    const summaryEl = document.getElementById("listSummary");
    const total = state.filteredPlaces.length;
    summaryEl.textContent = `${total} yer gösteriliyor` + (total > listShown ? ` (ilk ${listShown} listede)` : "");
    listEl.innerHTML = "";

    if (total === 0) {
      listEl.innerHTML = `<li class="empty-hint">Seçili süzgeçlere uyan yer bulunamadı.</li>`;
      return;
    }

    const frag = document.createDocumentFragment();
    const n = Math.min(total, listShown);
    for (let k = 0; k < n; k++) {
      frag.appendChild(createPlaceListItem(state.filteredPlaces[k]));
    }
    if (total > n) {
      const li = document.createElement("li");
      li.className = "more-row";
      li.innerHTML = `<button type="button" class="btn btn-outline more-btn">Daha fazla göster (+100, kalan ${total - n})</button>`;
      li.querySelector("button").addEventListener("click", () => {
        listShown += 100;
        renderPlaceList(false);
      });
      frag.appendChild(li);
    }
    listEl.appendChild(frag);
  }

  function initMap() {
    map = L.map("map", { zoomControl: true }).fitBounds([[35.8, 26.0], [42.1, 44.8]]);
    L.tileLayer("https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 19,
      attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> katkıcıları',
    }).addTo(map);

    clusterGroup = L.markerClusterGroup({
      chunkedLoading: true,
      maxClusterRadius: 45,
      disableClusteringAtZoom: 14,
    });
    map.addLayer(clusterGroup);
  }

  function renderMapMarkers() {
    if (!clusterGroup) return;
    clusterGroup.clearLayers();
    const markers = [];
    const hasFriends = state.friends.length > 0;

    for (const p of state.filteredPlaces) {
      if (typeof p.lat !== "number" || typeof p.lon !== "number") continue;
      const meta = GROUP_META[p.grup] || GROUP_META["Diğer"];
      const myVote = state.votes[p.id] || "";
      const stats = hasFriends ? getPlaceVoteStats(p.id) : null;

      let voteClass = "";
      let badgeHtml = "";
      if (myVote === "g") {
        voteClass = "vote-g";
        badgeHtml = `<span class="marker-badge">⭐</span>`;
      } else if (myVote === "b") {
        voteClass = "vote-b";
        badgeHtml = `<span class="marker-badge">🤔</span>`;
      } else if (myVote === "x") {
        voteClass = "vote-x";
        badgeHtml = `<span class="marker-badge">✖</span>`;
      }

      if (stats && stats.stars.length >= 2) {
        voteClass += " shared-hot";
        badgeHtml = `<span class="marker-badge">${stats.stars.length}⭐</span>`;
      }

      const icon = L.divIcon({
        className: "custom-marker-wrap",
        iconSize: [34, 34],
        iconAnchor: [17, 17],
        html: `<div class="marker-pin ${voteClass}" style="background:${meta.color}">${meta.icon}${badgeHtml}</div>`,
      });

      const marker = L.marker([p.lat, p.lon], { icon });
      marker.on("click", () => openPlaceDetail(p.id));
      markers.push(marker);
    }

    clusterGroup.addLayers(markers);
  }

  function setVote(placeId, vote) {
    if (state.votes[placeId] === vote) {
      delete state.votes[placeId];
    } else {
      state.votes[placeId] = vote;
    }
    storageSet(STORAGE_KEYS.VOTES, state.votes);
    applyFiltersAndRender();
  }

  function openPlaceDetail(placeId) {
    const place = state.placesById.get(placeId);
    if (!place) return;
    const meta = GROUP_META[place.grup] || GROUP_META["Diğer"];
    const myVote = state.votes[place.id] || "";
    const locText = place.district ? `${place.city} / ${place.district}` : place.city;

    const DEPREM_YUMUSAK = ["Kahramanmaraş", "Adıyaman", "Gaziantep", "Osmaniye", "Malatya", "Kilis", "Adana", "Diyarbakır", "Şanlıurfa", "Elazığ"];
    const hatayWarn =
      place.city === "Hatay"
        ? `<div class="hatay-warning">⚠️ Şubat 2023 depremlerinden sonra bu bölgede birçok tarihi yapı hasar gördü veya kapalı. Gitmeden önce güncel durumu kontrol edin.</div>`
        : DEPREM_YUMUSAK.includes(place.city)
        ? `<div class="hatay-warning">⚠️ Bu bölge Şubat 2023 depremlerinden etkilendi; bazı tarihi yapılar hasarlı veya kapalı olabilir. Gitmeden önce güncel durumu kontrol edin.</div>`
        : "";

    const hiddenNote =
      place.gizli === "evet" && place.gizli_sebep
        ? `<div class="hidden-reason-tag" style="margin-bottom:8px;display:inline-block;">Gizli kayıt sebebi: ${escapeHtml(place.gizli_sebep)}</div>`
        : "";

    const photoHtml = place.image_url
      ? `<div class="detail-photo-wrap" id="detailPhotoWrap">
           <img src="${escapeHtml(place.image_url)}" alt="${escapeHtml(place.name)}" loading="lazy" referrerpolicy="no-referrer" onerror="document.getElementById('detailPhotoWrap').style.display='none'">
         </div>`
      : "";

    const donemText = place.donem
      ? place.donem_kaynagi === "metin tahmini"
        ? `${place.donem} (tahmini)`
        : place.donem
      : "";

    let friendsHtml = "";
    if (state.friends.length > 0) {
      const stats = getPlaceVoteStats(place.id);
      friendsHtml = `
        <div class="friends-votes-box">
          <strong>Ortak Durum (${stats.stars.length}/${stats.totalPeople} ⭐)</strong>
          ${stats.stars.length ? `<div>⭐ Gidelim: ${escapeHtml(stats.stars.join(", "))}</div>` : ""}
          ${stats.maybes.length ? `<div>🤔 Belki: ${escapeHtml(stats.maybes.join(", "))}</div>` : ""}
          ${stats.nos.length ? `<div>✖ İstemiyoruz: ${escapeHtml(stats.nos.join(", "))}</div>` : ""}
        </div>
      `;
    }

    const gmapsOpen = buildGoogleMapsPlaceUrl(place);
    const gmapsCoord = buildGoogleMapsCoordUrl(place);
    const gmapsDir = `https://www.google.com/maps/dir/?api=1&destination=${place.lat},${place.lon}`;
    const wikiBtn = place.wikipedia_tr
      ? `<a href="${escapeHtml(place.wikipedia_tr)}" target="_blank" rel="noopener noreferrer" class="btn btn-outline btn-sm">📖 Vikipedi'de oku</a>`
      : "";
    const wikidataBtn = place.wikidata_id
      ? `<a href="https://www.wikidata.org/wiki/${escapeHtml(place.wikidata_id)}" target="_blank" rel="noopener noreferrer" class="btn btn-outline btn-sm">🔗 Wikidata</a>`
      : "";

    const body = document.getElementById("detailBody");
    body.innerHTML = `
      ${hatayWarn}
      ${hiddenNote}
      <h2 id="detailTitle" class="modal-title">${meta.icon} ${escapeHtml(place.name)}</h2>
      <div class="detail-meta">
        <span class="meta-chip">📍 ${escapeHtml(locText)}</span>
        <span class="meta-chip">${escapeHtml(place.grup)} • ${escapeHtml(place.tur)}</span>
        <span class="meta-chip">⏱️ ${escapeHtml(place.ziyaret_suresi)} (~${place.ziyaret_dk} dk)</span>
        ${donemText ? `<span class="meta-chip">🏛️ ${escapeHtml(donemText)}</span>` : ""}
      </div>
      ${photoHtml}
      <div class="vote-actions">
        <button type="button" class="vote-btn ${myVote === "g" ? "active-g" : ""}" data-vote="g">⭐ Gidelim</button>
        <button type="button" class="vote-btn ${myVote === "b" ? "active-b" : ""}" data-vote="b">🤔 Belki</button>
        <button type="button" class="vote-btn ${myVote === "x" ? "active-x" : ""}" data-vote="x">✖ İstemiyoruz</button>
      </div>
      ${friendsHtml}
      <div class="detail-links">
        <a href="${gmapsOpen}" target="_blank" rel="noopener noreferrer" class="btn btn-primary btn-sm">🗺️ Google Haritalar'da aç</a>
        <a href="${gmapsDir}" target="_blank" rel="noopener noreferrer" class="btn btn-outline btn-sm">🧭 Yol tarifi</a>
        <a href="${gmapsCoord}" target="_blank" rel="noopener noreferrer" class="btn btn-outline btn-sm">📍 Ham koordinat</a>
        ${wikiBtn}
        ${wikidataBtn}
      </div>
      <p class="detail-note">Saat ve ücret için Google Haritalar'a bak.</p>
    `;

    body.querySelectorAll(".vote-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        setVote(place.id, btn.dataset.vote);
        openPlaceDetail(place.id);
      });
    });

    document.getElementById("detailModal").classList.remove("hidden");
  }

  // Paylaşım & İçe Aktarma
  function buildShareCode() {
    const g = [];
    const b = [];
    const x = [];
    for (const [id, v] of Object.entries(state.votes)) {
      const compactId = /^\d+$/.test(id) ? Number(id) : id;
      if (v === "g") g.push(compactId);
      else if (v === "b") b.push(compactId);
      else if (v === "x") x.push(compactId);
    }
    return encodeShareCode({
      v: 1,
      n: state.userName || "Gezgin",
      g,
      b,
      x,
    });
  }

  function openShareModal() {
    const code = buildShareCode();
    const link = `${location.origin}${location.pathname}#k=${code}`;
    const gCount = Object.values(state.votes).filter((v) => v === "g").length;
    const bCount = Object.values(state.votes).filter((v) => v === "b").length;

    document.getElementById("shareStats").textContent =
      `Gönderen: ${state.userName || "Gezgin"} • ⭐ ${gCount} Gidelim, 🤔 ${bCount} Belki`;
    document.getElementById("shareLinkBox").value = link;

    const nativeBtn = document.getElementById("nativeShareBtn");
    if (navigator.share) {
      nativeBtn.classList.remove("hidden");
      nativeBtn.onclick = async () => {
        try {
          await navigator.share({
            title: "Türkiye Gezi Seçimlerim",
            text: `${state.userName || "Gezgin"} gezi seçimlerini paylaştı:`,
            url: link,
          });
        } catch {
          // Kullanıcı iptal etti
        }
      };
    } else {
      nativeBtn.classList.add("hidden");
    }

    document.getElementById("copyLinkBtn").onclick = () => copyText(link, "Bağlantı panoya kopyalandı!");
    document.getElementById("copyCodeBtn").onclick = () => copyText(code, "Kod panoya kopyalandı!");
    document.getElementById("shareModal").classList.remove("hidden");
  }

  function upsertFriend(friendData) {
    let idx = state.friends.findIndex((f) => foldTr(f.n) === foldTr(friendData.n));
    if (idx !== -1) {
      const guncelle = window.confirm(
        `"${friendData.n}" adlı biri zaten listede.\n\nTamam: o kişinin seçimlerini güncelle.\nİptal: farklı bir kişi olarak ekle (adın yanına (2) eklenir).`
      );
      if (!guncelle) {
        const base = friendData.n;
        let k = 2;
        while (state.friends.some((f) => foldTr(f.n) === foldTr(`${base} (${k})`))) k++;
        friendData.n = `${base} (${k})`;
        idx = -1;
      }
    }
    if (idx !== -1) {
      state.friends[idx] = friendData;
    } else {
      state.friends.push(friendData);
    }
    storageSet(STORAGE_KEYS.FRIENDS, state.friends);
    updateFriendsUI();
    applyFiltersAndRender();
  }

  function updateFriendsUI() {
    const count = state.friends.length;
    const badge = document.getElementById("friendsBadge");
    if (count > 0) {
      badge.textContent = count;
      badge.classList.remove("hidden");
    } else {
      badge.classList.add("hidden");
    }
    document.getElementById("totalPeopleCount").textContent = count;

    const ortakOpt = document.querySelector('#planSource option[value="ortak"]');
    ortakOpt.disabled = count === 0;
    ortakOpt.textContent = count > 0 ? "Ortak liste" : "Ortak liste (arkadaş ekleyince)";
  }

  function getOrtakPlaces(excludeAnyX = true) {
    const list = [];
    for (const p of state.places) {
      if (isDefaultHidden(p)) continue;
      const stats = getPlaceVoteStats(p.id);
      if (stats.stars.length === 0) continue;
      if (excludeAnyX && stats.nos.length > 0) continue;
      list.push({ place: p, starsCount: stats.stars.length });
    }
    list.sort((a, b) => b.starsCount - a.starsCount || a.place.name.localeCompare(b.place.name, "tr"));
    return list.map((item) => item.place);
  }

  function renderOrtakTab() {
    const listEl = document.getElementById("friendsList");
    const controlsEl = document.getElementById("ortakControls");
    const ortakListEl = document.getElementById("ortakList");

    if (state.friends.length === 0) {
      listEl.innerHTML = `<p class="empty-hint">Henüz arkadaş eklenmedi. Seçimlerini paylaş veya arkadaşından gelen kodu ekle.</p>`;
      controlsEl.classList.add("hidden");
      ortakListEl.innerHTML = "";
      return;
    }

    listEl.innerHTML = "";
    for (let i = 0; i < state.friends.length; i++) {
      const f = state.friends[i];
      const pill = document.createElement("div");
      pill.className = "friend-pill";
      pill.innerHTML = `
        <span>👤 ${escapeHtml(f.n)} (⭐ ${f.g.length})</span>
        <button type="button" class="friend-remove" aria-label="${escapeHtml(f.n)} kişisini kaldır">✕</button>
      `;
      pill.querySelector(".friend-remove").addEventListener("click", () => {
        state.friends.splice(i, 1);
        storageSet(STORAGE_KEYS.FRIENDS, state.friends);
        updateFriendsUI();
        applyFiltersAndRender();
      });
      listEl.appendChild(pill);
    }

    controlsEl.classList.remove("hidden");
    const excludeAnyX = document.getElementById("excludeAnyX").checked;
    const places = getOrtakPlaces(excludeAnyX);

    ortakListEl.innerHTML = "";
    if (places.length === 0) {
      ortakListEl.innerHTML = `<li class="empty-hint">Ortak ⭐ verilmiş yer henüz yok.</li>`;
      return;
    }
    const frag = document.createDocumentFragment();
    for (const p of places) {
      frag.appendChild(createPlaceListItem(p, true));
    }
    ortakListEl.appendChild(frag);
  }

  // PLAN VE DIŞA AKTARMA
  function getPlanSourcePlaces() {
    const source = document.getElementById("planSource").value;
    if (source === "ortak" && state.friends.length > 0) {
      const excludeAnyX = document.getElementById("excludeAnyX").checked;
      return getOrtakPlaces(excludeAnyX);
    }
    return state.places.filter((p) => state.votes[p.id] === "g");
  }

  function orderNearestNeighbor(places, startId) {
    if (places.length <= 1) return [...places];
    const remaining = [...places];
    let startIdx = remaining.findIndex((p) => p.id === startId);
    if (startIdx === -1) {
      // Varsayılan: en batıdaki nokta (en küçük lon)
      startIdx = 0;
      for (let i = 1; i < remaining.length; i++) {
        if (remaining[i].lon < remaining[startIdx].lon) startIdx = i;
      }
    }
    const ordered = [remaining.splice(startIdx, 1)[0]];
    while (remaining.length > 0) {
      const last = ordered[ordered.length - 1];
      let bestIdx = 0;
      let bestDist = Infinity;
      for (let i = 0; i < remaining.length; i++) {
        const d = haversineKm(last.lat, last.lon, remaining[i].lat, remaining[i].lon);
        if (d < bestDist) {
          bestDist = d;
          bestIdx = i;
        }
      }
      ordered.push(remaining.splice(bestIdx, 1)[0]);
    }
    return ordered;
  }

  function buildCityPlans() {
    const selected = getPlanSourcePlaces();
    const byCity = new Map();
    for (const p of selected) {
      if (!byCity.has(p.city)) byCity.set(p.city, []);
      byCity.get(p.city).push(p);
    }

    const maxDays = Math.max(1, parseInt(document.getElementById("planDays").value, 10) || 3);
    const dailyMinutes = Math.max(60, (parseInt(document.getElementById("planHours").value, 10) || 9) * 60);

    const cityPlans = [];
    for (const [city, items] of [...byCity.entries()].sort((a, b) => a[0].localeCompare(b[0], "tr"))) {
      const ordered = orderNearestNeighbor(items, state.planStartByCity[city]);
      const days = [];
      let currentDay = { stops: [], visitMin: 0, travelMin: 0 };

      for (let i = 0; i < ordered.length; i++) {
        const stop = ordered[i];
        let legTravel = 0;
        if (currentDay.stops.length > 0) {
          const prev = currentDay.stops[currentDay.stops.length - 1];
          const km = haversineKm(prev.lat, prev.lon, stop.lat, stop.lon);
          legTravel = Math.round(km * 1.3);
        }
        const wouldTotal = currentDay.visitMin + currentDay.travelMin + stop.ziyaret_dk + legTravel;
        if (currentDay.stops.length > 0 && wouldTotal > dailyMinutes && days.length + 1 < maxDays) {
          days.push(currentDay);
          currentDay = { stops: [stop], visitMin: stop.ziyaret_dk, travelMin: 0 };
        } else {
          currentDay.stops.push(stop);
          currentDay.visitMin += stop.ziyaret_dk;
          currentDay.travelMin += legTravel;
        }
      }
      if (currentDay.stops.length > 0) days.push(currentDay);

      const totalVisitMin = ordered.reduce((acc, p) => acc + p.ziyaret_dk, 0);
      cityPlans.push({ city, ordered, days, totalVisitMin });
    }
    return cityPlans;
  }

  function buildGoogleMapsLinks(stops) {
    if (!stops || stops.length === 0) return [];
    if (stops.length === 1) {
      const s = stops[0];
      return [{
        label: `Haritada aç (${s.name})`,
        url: buildGoogleMapsPlaceUrl(s),
      }];
    }

    const links = [];
    let startIdx = 0;
    let part = 1;
    while (startIdx < stops.length - 1) {
      const endIdx = Math.min(startIdx + 9, stops.length - 1);
      const chunk = stops.slice(startIdx, endIdx + 1);
      const origin = `${chunk[0].lat},${chunk[0].lon}`;
      const dest = `${chunk[chunk.length - 1].lat},${chunk[chunk.length - 1].lon}`;
      let url = `https://www.google.com/maps/dir/?api=1&origin=${origin}&destination=${dest}`;
      if (chunk.length > 2) {
        const wps = chunk.slice(1, -1).map((p) => `${p.lat},${p.lon}`).join("%7C");
        url += `&waypoints=${wps}`;
      }
      const label =
        stops.length <= 10
          ? `🗺️ Google Haritalar Rota (${stops.length} durak)`
          : `🗺️ ${part}. Bölüm (${startIdx + 1}–${endIdx + 1})`;
      links.push({ label, url });
      if (endIdx === stops.length - 1) break;
      startIdx = endIdx;
      part++;
    }
    return links;
  }

  function renderPlanTab() {
    const container = document.getElementById("planContent");
    const cityPlans = buildCityPlans();

    if (cityPlans.length === 0) {
      container.innerHTML = `<p class="empty-hint">Plan oluşturmak için en az bir yeri ⭐ Gidelim olarak işaretle.</p>`;
      return;
    }

    container.innerHTML = "";
    for (const cp of cityPlans) {
      const card = document.createElement("div");
      card.className = "plan-city-card";

      const optionsHtml = cp.ordered
        .map(
          (p) =>
            `<option value="${escapeHtml(p.id)}" ${p.id === cp.ordered[0].id ? "selected" : ""}>${escapeHtml(p.name)}</option>`
        )
        .join("");

      const daysHtml = cp.days
        .map((d, idx) => {
          const visitH = (d.visitMin / 60).toFixed(1).replace(".0", "");
          const stopsLi = d.stops
            .map((s) => `<li>${escapeHtml(s.name)} <span class="muted-hint">(${escapeHtml(s.ziyaret_suresi)})</span></li>`)
            .join("");
          return `
            <div class="plan-day-box">
              <div class="plan-day-title">${idx + 1}. Gün: ~${visitH} saat ziyaret + kabaca ~${d.travelMin} dk yol</div>
              <ol class="plan-stop-list">${stopsLi}</ol>
            </div>
          `;
        })
        .join("");

      const gmapsLinks = buildGoogleMapsLinks(cp.ordered)
        .map(
          (l) =>
            `<a href="${l.url}" target="_blank" rel="noopener noreferrer" class="btn btn-outline btn-sm">${escapeHtml(l.label)}</a>`
        )
        .join("");

      card.innerHTML = `
        <div class="plan-city-head">
          <h3 class="plan-city-title">${escapeHtml(cp.city)}</h3>
          <span class="plan-city-stats">${cp.ordered.length} yer • ${formatDuration(cp.totalVisitMin)}</span>
        </div>
        <div class="plan-start-row">
          <label>Başlangıç:</label>
          <select class="select-sm city-start-select">${optionsHtml}</select>
        </div>
        ${daysHtml}
        <div class="plan-gmaps-links">${gmapsLinks}</div>
      `;

      card.querySelector(".city-start-select").addEventListener("change", (e) => {
        state.planStartByCity[cp.city] = e.target.value;
        renderPlanTab();
      });

      container.appendChild(card);
    }
  }

  function downloadFile(filename, content, mimeType) {
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }

  function exportKml() {
    const cityPlans = buildCityPlans();
    if (cityPlans.length === 0) {
      showToast("Dışa aktarılacak ⭐ yer yok.");
      return;
    }

    const folders = cityPlans
      .map((cp) => {
        const placemarks = cp.ordered
          .map((p) => {
            const gmaps = buildGoogleMapsPlaceUrl(p);
            const desc = `${p.tur} | Süre: ${p.ziyaret_suresi} | Harita: ${gmaps}`;
            return `      <Placemark>
        <name>${escapeXml(p.name)}</name>
        <description>${escapeXml(desc)}</description>
        <Point><coordinates>${p.lon},${p.lat},0</coordinates></Point>
      </Placemark>`;
          })
          .join("\n");
        return `    <Folder>
      <name>${escapeXml(cp.city)}</name>
${placemarks}
    </Folder>`;
      })
      .join("\n");

    const kml = `<?xml version="1.0" encoding="UTF-8"?>
<kml xmlns="http://www.opengis.net/kml/2.2">
  <Document>
    <name>Türkiye Gezi Planı</name>
${folders}
  </Document>
</kml>`;

    downloadFile("guneydogu-gezi-plani.kml", kml, "application/vnd.google-earth.kml+xml;charset=utf-8");
    showToast("KML dosyası indirildi!");
  }

  function exportCsv() {
    const cityPlans = buildCityPlans();
    if (cityPlans.length === 0) {
      showToast("Dışa aktarılacak ⭐ yer yok.");
      return;
    }
    const csvCell = (val) => `"${String(val ?? "").replace(/"/g, '""')}"`;
    const rows = [["İl", "İlçe", "Ad", "Grup", "Tür", "Süre", "Dakika", "Enlem", "Boylam", "Google Haritalar"]];
    for (const cp of cityPlans) {
      for (const p of cp.ordered) {
        rows.push([
          p.city,
          p.district,
          p.name,
          p.grup,
          p.tur,
          p.ziyaret_suresi,
          p.ziyaret_dk,
          p.lat,
          p.lon,
          `https://www.google.com/maps/search/?api=1&query=${p.lat},${p.lon}`,
        ]);
      }
    }
    const csvContent = "\uFEFF" + rows.map((r) => r.map(csvCell).join(",")).join("\r\n");
    downloadFile("guneydogu-gezi-plani.csv", csvContent, "text/csv;charset=utf-8");
    showToast("CSV dosyası indirildi!");
  }

  function copyPlanText() {
    const cityPlans = buildCityPlans();
    if (cityPlans.length === 0) {
      showToast("Kopyalanacak ⭐ yer yok.");
      return;
    }
    const lines = [];
    for (const cp of cityPlans) {
      lines.push(`=== ${cp.city} (${cp.ordered.length} yer, ${formatDuration(cp.totalVisitMin)}) ===`);
      cp.ordered.forEach((p, idx) => {
        lines.push(
          `${idx + 1}. ${p.name} (${p.ziyaret_suresi}) - ${buildGoogleMapsPlaceUrl(p)}`
        );
      });
      lines.push("");
    }
    copyText(lines.join("\n"), "Gezi listesi panoya kopyalandı!");
  }

  async function copyText(text, successMsg) {
    try {
      await navigator.clipboard.writeText(text);
      showToast(successMsg);
    } catch {
      const ta = document.createElement("textarea");
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
      showToast(successMsg);
    }
  }

  function handleIncomingHash() {
    if (!location.hash || !location.hash.includes("k=")) return;
    try {
      const friend = decodeShareCode(location.hash);
      history.replaceState(null, "", location.pathname + location.search);
      const ok = window.confirm(
        `${friend.n}'in seçimlerini ekle? (${friend.g.length} Gidelim, ${friend.b.length} Belki)`
      );
      if (ok) {
        upsertFriend(friend);
        showToast(`${friend.n} eklendi!`);
      }
    } catch {
      history.replaceState(null, "", location.pathname + location.search);
      showToast("Paylaşım bağlantısı okunamadı.");
    }
  }

  function bindEvents() {
    // Sekmeler
    document.querySelectorAll(".tab-btn").forEach((btn) => {
      btn.addEventListener("click", () => {
        state.activeTab = btn.dataset.tab;
        document.querySelectorAll(".tab-btn").forEach((b) => {
          b.classList.toggle("active", b === btn);
          b.setAttribute("aria-selected", b === btn ? "true" : "false");
        });
        document.querySelectorAll(".tab-panel").forEach((p) => {
          p.classList.toggle("active", p.id === `tab-${state.activeTab}`);
        });
        if (state.activeTab === "ortak") renderOrtakTab();
        if (state.activeTab === "plan") renderPlanTab();
      });
    });

    // Mobil çekmece aç/kapat
    const handle = document.getElementById("sheetHandle");
    const panel = document.getElementById("panel");
    handle.addEventListener("click", () => panel.classList.toggle("sheet-open"));
    handle.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        panel.classList.toggle("sheet-open");
      }
    });

    // Arama
    const searchInput = document.getElementById("searchInput");
    const clearSearchBtn = document.getElementById("clearSearchBtn");
    searchInput.addEventListener("input", () => {
      state.filters.search = searchInput.value;
      clearSearchBtn.classList.toggle("hidden", !searchInput.value);
      applyFiltersAndRender();
    });
    clearSearchBtn.addEventListener("click", () => {
      searchInput.value = "";
      state.filters.search = "";
      clearSearchBtn.classList.add("hidden");
      applyFiltersAndRender();
    });

    // Süzgeç çekmecesi
    document.getElementById("toggleFiltersBtn").addEventListener("click", () => {
      document.getElementById("filtersDrawer").classList.toggle("hidden");
    });

    const resetAllFilters = () => {
      state.filters.cities.clear();
      state.filters.districts.clear();
      state.filters.groups.clear();
      state.filters.types.clear();
      state.filters.durations.clear();
      state.filters.periods.clear();
      state.filters.together = "";
      state.filters.showUnimportantMounds = false;
      state.filters.showHidden = false;
      state.filters.onlyMuzekart = false;
      if (state.kumeSet) kumeKapat(false);
      document.getElementById("onlyMuzekart").checked = false;
      document.getElementById("showUnimportantMounds").checked = false;
      document.getElementById("showHiddenRecords").checked = false;
      applyFiltersAndRender();
    };
    document.getElementById("resetFiltersBtn").addEventListener("click", resetAllFilters);
    document.getElementById("clearFiltersInlineBtn").addEventListener("click", resetAllFilters);

    // Durum hapları
    document.querySelectorAll(".status-pills .pill").forEach((pill) => {
      pill.addEventListener("click", () => {
        state.filters.status = pill.dataset.status;
        document.querySelectorAll(".status-pills .pill").forEach((p) => p.classList.toggle("active", p === pill));
        applyFiltersAndRender();
      });
    });

    // Süre chipleri
    document.querySelectorAll("#durationChips .chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        const k = btn.dataset.dur;
        if (state.filters.durations.has(k)) state.filters.durations.delete(k);
        else state.filters.durations.add(k);
        applyFiltersAndRender();
      });
    });

    // Birlikte süzgeçleri
    document.querySelectorAll("#togetherFiltersGroup .chip").forEach((btn) => {
      btn.addEventListener("click", () => {
        const val = btn.dataset.together;
        state.filters.together = state.filters.together === val ? "" : val;
        applyFiltersAndRender();
      });
    });

    // Anahtarlar
    document.getElementById("onlyMuzekart").addEventListener("change", (e) => {
      state.filters.onlyMuzekart = e.target.checked;
      applyFiltersAndRender();
    });
    document.getElementById("showUnimportantMounds").addEventListener("change", (e) => {
      state.filters.showUnimportantMounds = e.target.checked;
      applyFiltersAndRender();
    });
    document.getElementById("showHiddenRecords").addEventListener("change", (e) => {
      state.filters.showHidden = e.target.checked;
      applyFiltersAndRender();
    });

    // Bana yakın
    const nearbyBtn = document.getElementById("nearbyBtn");
    const radiusSelect = document.getElementById("radiusSelect");
    const clearNearbyBtn = document.getElementById("clearNearbyBtn");
    const nearbyMsg = document.getElementById("nearbyMsg");

    function startNearby(silent) {
      if (!navigator.geolocation) {
        nearbyMsg.textContent = "Tarayıcı konum özelliğini desteklemiyor.";
        return;
      }
      nearbyMsg.textContent = "Konum alınıyor...";
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          state.nearby.active = true;
          state.nearby.lat = pos.coords.latitude;
          state.nearby.lon = pos.coords.longitude;
          const istenen = parseInt(radiusSelect.value, 10) || 0;
          // Seçili yarıçapta hiç yer yoksa: 60 km, o da boşsa tüm Türkiye (yakından uzağa)
          const sayi = (km) => {
            state.nearby.radiusKm = km;
            return state.places.filter((p) => matchesBaseFilters(p)).length;
          };
          const adaylar =
            istenen === 0 ? [0] : [istenen, 60, 0].filter((c, n, arr) => arr.indexOf(c) === n && (c === 0 || c >= istenen));
          let secilen = adaylar[adaylar.length - 1];
          for (const c of adaylar) {
            if (sayi(c) > 0) {
              secilen = c;
              break;
            }
          }
          state.nearby.radiusKm = secilen;
          radiusSelect.value = String(secilen);
          radiusSelect.classList.remove("hidden");
          clearNearbyBtn.classList.remove("hidden");
          nearbyMsg.textContent =
            secilen === istenen
              ? "Uzaklığa göre sıralandı."
              : secilen === 0
              ? "Yakında yer çıkmadı; tüm Türkiye yakından uzağa sıralandı."
              : `Yakında yer çıkmadı; ${secilen} km'ye genişletildi.`;
          if (map) {
            if (userLocMarker) map.removeLayer(userLocMarker);
            userLocMarker = L.circleMarker([state.nearby.lat, state.nearby.lon], {
              radius: 8,
              color: "#0f766e",
              fillColor: "#14b8a6",
              fillOpacity: 0.9,
            }).addTo(map);
            map.setView([state.nearby.lat, state.nearby.lon], secilen === 0 ? 8 : 10);
          }
          applyFiltersAndRender();
        },
        () => {
          nearbyMsg.textContent = silent ? "" : "Konum izni verilmedi. Tüm yerler normal sırada gösteriliyor.";
        },
        { enableHighAccuracy: false, timeout: 8000 }
      );
    }
    nearbyBtn.addEventListener("click", () => startNearby(false));
    state.startNearby = startNearby;

    // Konum izni daha önce verildiyse site açılınca kendiliğinden yakındakileri göstersin
    try {
      if (navigator.permissions && navigator.permissions.query) {
        navigator.permissions
          .query({ name: "geolocation" })
          .then((r) => {
            if (r.state === "granted") {
              state.nearbyAutoWanted = true;
              if (state.places.length > 0) startNearby(true); // veri zaten yüklendiyse hemen, değilse init sonrası
            }
          })
          .catch(() => {});
      }
    } catch (e) {
      /* sessizce geç */
    }

    // Süre kısayolları (Kısa mola / ~1 saat / Yarım gün)
    document.querySelectorAll("#quickDur .pill").forEach((btn) => {
      btn.addEventListener("click", () => {
        const k = btn.dataset.qdur;
        if (state.filters.durations.has(k)) state.filters.durations.delete(k);
        else state.filters.durations.add(k);
        applyFiltersAndRender();
      });
    });

    radiusSelect.addEventListener("change", () => {
      state.nearby.radiusKm = parseInt(radiusSelect.value, 10) || 0;
      applyFiltersAndRender();
    });

    clearNearbyBtn.addEventListener("click", () => {
      state.nearby.active = false;
      state.nearby.lat = null;
      state.nearby.lon = null;
      radiusSelect.classList.add("hidden");
      clearNearbyBtn.classList.add("hidden");
      nearbyMsg.textContent = "";
      if (userLocMarker && map) {
        map.removeLayer(userLocMarker);
        userLocMarker = null;
      }
      applyFiltersAndRender();
    });

    // İsim düzenleme
    const openNameModal = () => {
      document.getElementById("nameInput").value = state.userName || "";
      document.getElementById("nameModal").classList.remove("hidden");
    };
    document.getElementById("editNameBtn").addEventListener("click", openNameModal);
    document.getElementById("saveNameBtn").addEventListener("click", () => {
      const val = document.getElementById("nameInput").value.trim() || "Gezgin";
      state.userName = val;
      storageSet(STORAGE_KEYS.NAME, val);
      document.getElementById("userNameDisplay").textContent = val;
      document.getElementById("nameModal").classList.add("hidden");
      showToast(`Adın "${val}" olarak kaydedildi.`);
    });
    document.getElementById("skipNameBtn").addEventListener("click", () => {
      if (!state.userName) {
        state.userName = "Gezgin";
        storageSet(STORAGE_KEYS.NAME, "Gezgin");
      }
      document.getElementById("nameModal").classList.add("hidden");
    });

    // Paylaş & İçe aktar
    document.getElementById("shareBtn").addEventListener("click", openShareModal);
    const openImport = () => {
      document.getElementById("importInput").value = "";
      document.getElementById("importError").classList.add("hidden");
      document.getElementById("importModal").classList.remove("hidden");
    };
    document.getElementById("importBtn").addEventListener("click", openImport);
    document.getElementById("importBtnInline").addEventListener("click", openImport);

    document.getElementById("importConfirmBtn").addEventListener("click", () => {
      const errEl = document.getElementById("importError");
      try {
        const friend = decodeShareCode(document.getElementById("importInput").value);
        const ok = window.confirm(
          `${friend.n}'in seçimlerini ekle? (${friend.g.length} Gidelim, ${friend.b.length} Belki)`
        );
        if (ok) {
          upsertFriend(friend);
          document.getElementById("importModal").classList.add("hidden");
          showToast(`${friend.n} eklendi!`);
        }
      } catch {
        errEl.textContent = "Kod geçersiz görünüyor. Lütfen eksiksiz yapıştırdığından emin ol.";
        errEl.classList.remove("hidden");
      }
    });

    // Ortak liste & Plan kontrolleri
    document.getElementById("excludeAnyX").addEventListener("change", renderOrtakTab);
    document.getElementById("ortakToPlanBtn").addEventListener("click", () => {
      document.getElementById("planSource").value = "ortak";
      document.querySelector('.tab-btn[data-tab="plan"]').click();
    });
    document.getElementById("planSource").addEventListener("change", renderPlanTab);
    document.getElementById("planDays").addEventListener("input", renderPlanTab);
    document.getElementById("planHours").addEventListener("input", renderPlanTab);
    document.getElementById("exportKmlBtn").addEventListener("click", exportKml);
    document.getElementById("exportCsvBtn").addEventListener("click", exportCsv);
    document.getElementById("copyTextBtn").addEventListener("click", copyPlanText);

    // Modal kapatma
    document.querySelectorAll("[data-close]").forEach((el) => {
      el.addEventListener("click", () => {
        document.getElementById(el.dataset.close).classList.add("hidden");
      });
    });
  }

  async function init() {
    initMap();
    bindEvents();

    if (state.userName) {
      document.getElementById("userNameDisplay").textContent = state.userName;
    } else {
      document.getElementById("nameModal").classList.remove("hidden");
    }

    updateFriendsUI();

    try {
      const res = await fetch("./data/yerler.json");
      if (!res.ok) throw new Error("Veri yüklenemedi");
      const raw = await res.json();
      state.places = raw.map((p) => ({
        ...p,
        _foldedName: foldTr(p.name),
        _foldedCity: foldTr(p.city),
        _w: 0.5 + (p.wikipedia_tr || p.wikidata_id ? 1.5 : 0) + (p.image_url ? 0.5 : 0) + (p.muzekart === "evet" ? 1.5 : 0),
      }));
      for (const p of state.places) {
        state.placesById.set(p.id, p);
      }
      initIlSelect();
      initMoreMenu();
      applyFiltersAndRender();
      initKume();
      handleIncomingHash();
      if (state.nearbyAutoWanted && state.startNearby) state.startNearby(true);
    } catch (err) {
      document.getElementById("listSummary").textContent = "Veri yüklenirken hata oluştu.";
      showToast("yerler.json yüklenemedi. Sayfayı yenileyin.");
    }

    if ("serviceWorker" in navigator) {
      navigator.serviceWorker.register("./sw.js").catch(() => {});
    }
  }

  // ---------- Hızlı il seçici ----------
  function initIlSelect() {
    const sel = document.getElementById("ilSelect");
    const sayac = new Map();
    for (const p of state.places) {
      if (isDefaultHidden(p)) continue;
      sayac.set(p.city, (sayac.get(p.city) || 0) + 1);
    }
    const iller = [...sayac.entries()].sort((x, y) => x[0].localeCompare(y[0], "tr"));
    sel.innerHTML = '<option value="">🗺️ Tüm Türkiye</option>' + '<option value="__coklu" hidden>Birden çok il</option>' +
      iller.map(([il, n]) => `<option value="${escapeHtml(il)}">${escapeHtml(il)} (${n})</option>`).join("");
    sel.addEventListener("change", () => {
      const v = sel.value;
      state.filters.cities.clear();
      if (v && v !== "__coklu") state.filters.cities.add(v);
      if (state.kumeSet) kumeKapat(false);
      applyFiltersAndRender();
      if (v && map && state.filteredPlaces.length) {
        const pts = state.filteredPlaces.slice(0, 400).map((p) => [p.lat, p.lon]);
        map.fitBounds(L.latLngBounds(pts), { padding: [30, 30], maxZoom: 12 });
      }
    });
  }

  function syncIlSelect() {
    const sel = document.getElementById("ilSelect");
    if (!sel) return;
    const c = state.filters.cities;
    sel.value = c.size === 0 ? "" : c.size === 1 ? [...c][0] : "__coklu";
  }

  // ---------- Yürünebilir gezi kümeleri ----------
  let kumeCircle = null;

  function kumeKapat(yenile = true) {
    state.kumeSet = null;
    state.kumeInfo = null;
    document.getElementById("kumeBanner").classList.add("hidden");
    if (kumeCircle && map) { map.removeLayer(kumeCircle); kumeCircle = null; }
    if (yenile) applyFiltersAndRender();
  }

  function kumeSec(c) {
    state.kumeSet = new Set(c.ids);
    state.kumeInfo = c;
    document.getElementById("kumePanel").classList.add("hidden");
    document.getElementById("kumeBannerText").textContent =
      `🚶 ${c.ad} · ${c.n} yer · yürüyüş ${formatDuration(c.yuruyus_dk)}`;
    document.getElementById("kumeBanner").classList.remove("hidden");
    applyFiltersAndRender();
    if (map) {
      if (kumeCircle) map.removeLayer(kumeCircle);
      kumeCircle = L.circle([c.lat, c.lon], { radius: c.r, color: "#e08a00", weight: 2, fillOpacity: 0.08 }).addTo(map);
      map.fitBounds(kumeCircle.getBounds(), { padding: [30, 30], maxZoom: 17 });
    }
  }

  function kumeListele() {
    const ul = document.getElementById("kumeList");
    const q = foldTr(document.getElementById("kumeSearch").value || "");
    let liste = state.kumeler.map((c) => {
      let d = null;
      if (state.nearby.active && state.nearby.lat !== null) d = haversineKm(state.nearby.lat, state.nearby.lon, c.lat, c.lon);
      return { c, d };
    });
    if (state.filters.cities.size) liste = liste.filter((x) => state.filters.cities.has(x.c.city));
    if (q) liste = liste.filter((x) => foldTr(x.c.ad + " " + x.c.city + " " + (x.c.district || "")).includes(q));
    if (state.nearby.active && state.nearby.lat !== null) {
      if (state.nearby.radiusKm > 0) liste = liste.filter((x) => x.d <= state.nearby.radiusKm);
      liste.sort((a, b) => a.d - b.d);
    } else {
      liste.sort((a, b) => b.c.skor - a.c.skor);
    }
    const toplam = liste.length;
    liste = liste.slice(0, 80);
    if (!liste.length) {
      ul.innerHTML = '<li class="kume-sub" style="padding:10px">Bu süzgeçle küme bulunamadı.</li>';
      return;
    }
    ul.innerHTML = liste.map((x, i) => {
      const c = x.c;
      const mz = c.mzk ? ` · 🎫 ${c.mzk}` : "";
      const dist = x.d !== null ? ` · ${x.d.toFixed(1)} km` : "";
      const yer = c.district ? `${c.city} / ${c.district}` : c.city;
      return `<li class="kume-item" data-i="${i}"><div class="kume-title">${escapeHtml(c.ad)}</div>
        <div class="kume-sub">${escapeHtml(yer)} · ${c.n} yer · yürüyüş ${formatDuration(c.yuruyus_dk)} · önemli yerler ${formatDuration(c.ziyaret_dk)}${mz}${dist}</div></li>`;
    }).join("") + (toplam > 80 ? `<li class="kume-sub" style="padding:10px">+${toplam - 80} küme daha var, aramayı daralt.</li>` : "");
    ul.querySelectorAll(".kume-item").forEach((li) => {
      li.addEventListener("click", () => kumeSec(liste[Number(li.dataset.i)].c));
    });
  }

  function initMoreMenu() {
    const b = document.getElementById("moreBtn"), m = document.getElementById("moreMenu");
    if (!b || !m) return;
    b.addEventListener("click", (e) => { e.stopPropagation(); m.classList.toggle("hidden"); });
    m.addEventListener("click", () => m.classList.add("hidden"));
    document.addEventListener("click", () => m.classList.add("hidden"));
  }

  async function initKume() {
    state.kumeler = [];
    state.kumeSet = null;
    const btn = document.getElementById("kumeBtn");
    try {
      const res = await fetch("./data/kumeler.json");
      if (!res.ok) throw new Error("yok");
      state.kumeler = await res.json();
    } catch (e) {
      btn.classList.add("hidden");
      return;
    }
    btn.addEventListener("click", () => {
      const p = document.getElementById("kumePanel");
      p.classList.toggle("hidden");
      if (!p.classList.contains("hidden")) {
        kumeListele();
        p.scrollIntoView({ behavior: "smooth", block: "start" });
      }
    });
    document.getElementById("kumeSearch").addEventListener("input", kumeListele);
    document.getElementById("kumeClearBtn").addEventListener("click", () => kumeKapat(true));
  }

  // Test ve hata ayıklama için salt okunur yardımcı
  window.__GEZI_APP__ = {
    foldTr,
    encodeShareCode,
    decodeShareCode,
    getState: () => state,
  };

  document.addEventListener("DOMContentLoaded", init);
})();
