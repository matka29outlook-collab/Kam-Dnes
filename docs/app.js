/* Kam dnes – osobný kultúrny program pre Bratislavu.
   Dáta: data/events.json (aktualizuje GitHub Actions každé ráno). */
(() => {
  "use strict";

  const CATS = [
    { key: "all", label: "Všetko" },
    { key: "film", label: "Kino", match: ["film"] },
    { key: "music", label: "Hudba", match: ["koncert"] },
    { key: "art", label: "Výstavy", match: ["vystava"] },
    { key: "talk", label: "Diskusie & stand-up", match: ["diskusia", "standup"] },
    { key: "market", label: "Trhy & food", match: ["trh", "food"] },
    { key: "fest", label: "Festivaly", match: ["festival"] },
    { key: "stage", label: "Divadlo", match: ["divadlo"] },
    { key: "club", label: "Kluby", match: ["party"] },
    { key: "work", label: "Workshopy", match: ["workshop"] },
    { key: "other", label: "Iné", match: ["ine", "vylet"] },
  ];
  const CAT_LABEL = { film: "Kino", koncert: "Hudba", vystava: "Výstava", diskusia: "Diskusia", standup: "Stand-up",
    trh: "Trh", food: "Food", festival: "Festival", divadlo: "Divadlo", party: "Klub", workshop: "Workshop",
    deti: "Deti", sport: "Šport", ine: "Iné", vylet: "Výlet" };
  const DAYS = ["nedeľa", "pondelok", "utorok", "streda", "štvrtok", "piatok", "sobota"];
  const PAGE = 120;

  // ---------- úložisko (obľúbené) ----------
  const store = {
    mem: {},
    get(k, d) { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch { return this.mem[k] ?? d; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { this.mem[k] = v; } },
  };

  const S = {
    data: null, events: [],
    mode: store.get("mode", "pick"), range: "today", cat: "all", q: "",
    favs: store.get("favs", {}),   // id -> snapshot podujatia
    limit: PAGE,
  };

  const $ = (s, el = document) => el.querySelector(s);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const norm = (s) => String(s || "").normalize("NFD").replace(/[̀-ͯ]/g, "").toLowerCase();

  // ---------- dátumy ----------
  const startOfDay = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
  const addDays = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
  const dayKey = (d) => `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
  const hhmm = (d) => `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;

  function rangeBounds(r) {
    const now = new Date(), t = startOfDay(now);
    switch (r) {
      case "today": return [t, addDays(t, 1)];
      case "tomorrow": return [addDays(t, 1), addDays(t, 2)];
      case "week": return [t, addDays(t, 7)];
      case "weekend": {
        const wd = now.getDay(); // 0 ne, 5 pi, 6 so
        if (wd === 6 || wd === 0) return [t, addDays(t, wd === 6 ? 2 : 1)];
        const fri = addDays(t, 5 - wd);
        return [new Date(fri.getFullYear(), fri.getMonth(), fri.getDate(), 17), addDays(fri, 3)];
      }
      default: return [t, addDays(t, 60)];
    }
  }

  function dayLabel(d) {
    const t = startOfDay(new Date());
    const diff = Math.round((startOfDay(d) - t) / 864e5);
    const name = DAYS[d.getDay()];
    const date = `${d.getDate()}. ${d.getMonth() + 1}.`;
    if (diff === 0) return ["Dnes", `${name} ${date}`];
    if (diff === 1) return ["Zajtra", `${name} ${date}`];
    return [name[0].toUpperCase() + name.slice(1), date];
  }

  // ---------- filtrovanie ----------
  function isWeekend(d) { const w = d.getDay(); return w === 0 || w === 6 || (w === 5 && d.getHours() >= 16); }

  function visible(e, from, to) {
    const s = e._s, end = e._e || e._s;
    const inRange = e.long_running ? (s < to && end >= from) : (s >= from && s < to);
    if (!inRange) return false;
    // dnešné, ktoré už skončili, skry
    const now = new Date();
    if (!e.long_running && !e.all_day && s < now) {
      const until = e._e && e._e > s ? e._e : new Date(s.getTime() + 2.5 * 3600e3);
      if (until < now && !(e.sessions && e.sessions.some((x) => toDate(e, x.time) > now))) return false;
    }
    if (S.cat !== "all") {
      const c = CATS.find((c) => c.key === S.cat);
      if (!c.match.includes(e.category)) return false;
    }
    if (S.q) {
      const hay = norm([e.title, e.venue, e.description, (e.genres || []).join(" "), (e.why || []).join(" ")].join(" "));
      if (!S.q.split(/\s+/).every((w) => hay.includes(w))) return false;
    }
    if (S.mode === "pick") {
      const th = S.data.threshold ?? 5;
      if ((e.score || 0) < th) return false;
      if (e.out_of_town && (!isWeekend(s) || (e.score || 0) < (S.data.trip_min_score ?? 8))) return false;
    }
    return true;
  }

  function toDate(e, time) {
    const [h, m] = time.split(":").map(Number);
    return new Date(e._s.getFullYear(), e._s.getMonth(), e._s.getDate(), h, m);
  }

  // ---------- vykresľovanie ----------
  function cardHTML(e) {
    const s = e._s;
    const time = e.all_day || e.long_running ? "" : hhmm(s);
    const fav = S.favs[e.id] ? '<span class="fav-dot">★</span>' : "";
    const tags = [];
    if (e.rating != null) tags.push(`<span class="tag rating ${e.rating < 70 ? "mid" : ""}">${e.rating} %</span>`);
    if ((e.score || 0) >= 8) tags.push('<span class="tag score">top tip</span>');
    (e.why || []).filter((w) => !/^ČSFD/.test(w) && !(e.genres || []).some((g) => w.includes(g.toLowerCase()))).slice(0, 3).forEach((w) => tags.push(`<span class="tag">${esc(w)}</span>`));
    if (S.mode === "all" && e.score != null) tags.push(`<span class="tag">${e.score}/10</span>`);
    let sessions = "";
    if (e.sessions && e.sessions.length) {
      const items = e.sessions.slice(0, 6).map((x) => `<span class="sess"><b>${esc(x.time)}</b> ${esc(short(x.venue))}</span>`).join("");
      sessions = `<div class="sessions">${items}${e.sessions.length > 6 ? `<span class="sess">+${e.sessions.length - 6}</span>` : ""}</div>`;
    }
    const venue = e.sessions && e.sessions.length ? (e.genres || []).slice(0, 2).join(" · ") : e.venue;
    const img = e.image ? `<img class="thumb" loading="lazy" src="${esc(e.image)}" alt="" onerror="this.parentNode.classList.add('noimg');this.remove()">` : "";
    return `<button class="card ${img ? "" : "noimg"}" data-id="${esc(e.id)}">
      ${img}
      <div>
        <div class="meta">${time ? `<span class="time">${time}</span>` : ""}<span class="cat">${CAT_LABEL[e.category] || ""}</span>${venue ? `<span>${esc(venue)}</span>` : ""}${e.price ? `<span>${esc(e.price)}</span>` : ""}</div>
        <div class="title">${esc(e.title)}${fav}</div>
        <div class="why">${tags.join("")}</div>
        ${sessions}
      </div></button>`;
  }

  const short = (v) => String(v || "").replace(/^Kino\s+/, "").replace(/Cinema City\s*/, "CC ").replace(/\s*\(.*\)$/, "");

  function marketsHTML() {
    const m = S.data.markets || [];
    if (!m.length) return "";
    return `<div class="markets"><h3>Trhy na Facebooku</h3>
      <p>Časy trhov často spresňujú len na FB – tu ich máš na jedno ťuknutie.</p>
      ${m.map((x) => `<a href="${esc(x.facebook || x.web)}" target="_blank" rel="noopener">${esc(x.nazov)}</a>`).join("")}</div>`;
  }

  function render() {
    const list = $("#list");
    document.querySelectorAll(".mode").forEach((b) => b.classList.toggle("active", b.dataset.mode === S.mode));
    document.querySelectorAll("#dateChips .chip").forEach((b) => b.classList.toggle("active", b.dataset.range === S.range));
    document.querySelectorAll("#catChips .chip").forEach((b) => b.classList.toggle("active", b.dataset.cat === S.cat));
    $("#dateChips").style.display = S.mode === "fav" ? "none" : "";
    const fc = Object.keys(S.favs).length;
    $("#favCount").textContent = fc ? fc : "";

    let items;
    if (S.mode === "fav") {
      const now = startOfDay(new Date());
      items = Object.values(S.favs).map(prep).filter((e) => (e._e || e._s) >= now).sort((a, b) => a._s - b._s);
      if (!items.length) { list.innerHTML = `<p class="empty">Zatiaľ nič.<small>Ťukni na podujatie a daj „Chcem ísť“.</small></p>`; return; }
    } else {
      const [from, to] = rangeBounds(S.range);
      items = S.events.filter((e) => visible(e, from, to));
    }

    const running = items.filter((e) => e.long_running);
    const dated = items.filter((e) => !e.long_running);
    let html = "";
    if (S.cat === "market" && S.mode !== "fav") html += marketsHTML();

    if (!items.length) {
      html += S.mode === "pick"
        ? `<p class="empty">Na tento čas nič pre teba.<small>Skús „Všetko“ alebo iný deň.</small></p>`
        : `<p class="empty">Nič sa nenašlo.</p>`;
      list.innerHTML = html; return;
    }

    let shown = 0, lastDay = "";
    for (const e of dated) {
      if (shown >= S.limit) break;
      const k = dayKey(e._s);
      if (k !== lastDay) {
        const [a, b] = dayLabel(e._s);
        html += `<div class="day-h"><h2>${a}</h2><span>${b}</span></div>`;
        lastDay = k;
      }
      html += cardHTML(e); shown++;
    }
    if (dated.length > S.limit) html += `<button class="more" id="more">Zobraziť ďalšie (${dated.length - S.limit})</button>`;
    if (running.length) {
      running.sort((a, b) => (b.score || 0) - (a.score || 0));
      html += `<div class="sub-h">Prebieha · výstavy a dlhodobé</div>` + running.slice(0, 40).map(cardHTML).join("");
    }
    list.innerHTML = html;
    const more = $("#more");
    if (more) more.onclick = () => { S.limit += PAGE; render(); };
  }

  function renderFoot() {
    const d = S.data;
    const gen = d.generated ? new Date(d.generated) : null;
    const src = Object.entries(d.sources || {}).map(([n, s]) =>
      `<span class="src ${s.ok ? "" : "bad"}">${s.ok ? "✓" : "✗"} ${esc(n)}${s.ok ? ` ${s.count}` : ""}</span>`).join("");
    $("#foot").innerHTML = `Aktualizované ${gen ? `${gen.getDate()}. ${gen.getMonth() + 1}. o ${hhmm(gen)}` : "?"}${d.ai ? " · výber doladený AI" : ""}<br>${src}`;
  }

  // ---------- detail ----------
  function openSheet(e) {
    const sheet = $("#sheet");
    const isFav = !!S.favs[e.id];
    const when = e.long_running
      ? `do ${e._e ? `${e._e.getDate()}. ${e._e.getMonth() + 1}.` : "?"}`
      : `${dayLabel(e._s).join(" ")}${e.all_day ? "" : " · " + hhmm(e._s)}`;
    const sessions = (e.sessions || []).length
      ? `<div class="sess-list">${e.sessions.map((x) => `<div><span>${esc(x.venue)}${x.version ? ` · <small>${esc(x.version)}</small>` : ""}</span><b>${esc(x.time)}</b></div>`).join("")}</div>` : "";
    const mapQ = encodeURIComponent(`${e.venue || ""} ${e.address || ""} ${e.city || "Bratislava"}`.trim());
    sheet.innerHTML = `<div class="grab"></div><button class="close" aria-label="Zavrieť">×</button>
      ${e.image ? `<img class="hero" src="${esc(e.image)}" alt="" onerror="this.remove()">` : ""}
      <div class="body">
        <div class="meta"><span class="cat">${CAT_LABEL[e.category] || ""}</span><span class="time">${esc(when)}</span>${e.price ? `<span>${esc(e.price)}</span>` : ""}</div>
        <h2>${esc(e.title)}</h2>
        <div class="why">${e.rating != null ? `<span class="tag rating">ČSFD ${e.rating} %</span>` : ""}${(e.genres || []).map((g) => `<span class="tag">${esc(g)}</span>`).join("")}${(e.why || []).filter((w) => !/^ČSFD/.test(w) && !(e.genres || []).some((g) => w.includes(g.toLowerCase()))).map((w) => `<span class="tag score">${esc(w)}</span>`).join("")}</div>
        ${!e.sessions?.length && e.venue ? `<p class="meta" style="margin-top:10px"><span>📍 ${esc(e.venue)}${e.address ? ", " + esc(e.address) : ""}</span></p>` : ""}
        ${e.origin ? `<p class="meta"><span>${esc(e.origin)}</span></p>` : ""}
        <p class="desc">${esc(e.description || "")}</p>
        ${sessions}
        <div class="row">
          <button class="btn ${isFav ? "on" : "primary"}" id="favBtn">${isFav ? "★ Idem" : "☆ Chcem ísť"}</button>
          <button class="btn" id="icsBtn">＋ Do kalendára</button>
          ${e.url ? `<a class="btn" href="${esc(e.url)}" target="_blank" rel="noopener">Viac / lístky ↗</a>` : ""}
          ${e.venue && !e.sessions?.length ? `<a class="btn" href="https://maps.google.com/?q=${mapQ}" target="_blank" rel="noopener">Mapa</a>` : ""}
          <a class="btn" href="${gcalLink(e)}" target="_blank" rel="noopener">Google Kalendár</a>
        </div>
        <div class="srcs">Zdroj: ${(e.sources || []).map((s) => `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.name)}</a>`).join(", ")}</div>
      </div>`;
    sheet.hidden = false; $("#backdrop").hidden = false;
    sheet.scrollTop = 0;
    $(".close", sheet).onclick = closeSheet;
    $("#favBtn").onclick = () => { toggleFav(e); openSheet(e); render(); };
    $("#icsBtn").onclick = () => downloadICS(e);
  }
  function closeSheet() { $("#sheet").hidden = true; $("#backdrop").hidden = true; }

  function toggleFav(e) {
    if (S.favs[e.id]) delete S.favs[e.id];
    else { const { _s, _e, ...snap } = e; S.favs[e.id] = snap; }
    store.set("favs", S.favs);
  }

  // ---------- kalendár ----------
  const icsDate = (d) => d.toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");
  function evTimes(e) {
    const start = e._s;
    const end = e._e && e._e > start && !e.long_running ? e._e : new Date(start.getTime() + 2 * 3600e3);
    return [start, end];
  }
  function gcalLink(e) {
    const [a, b] = evTimes(e);
    const p = new URLSearchParams({ action: "TEMPLATE", text: e.title, dates: `${icsDate(a)}/${icsDate(b)}`,
      details: `${e.url || ""}\n\n${(e.description || "").slice(0, 400)}`, location: e.venue || "" });
    return `https://calendar.google.com/calendar/render?${p}`;
  }
  function downloadICS(e) {
    const [a, b] = evTimes(e);
    const escI = (s) => String(s || "").replace(/[\\;,]/g, (c) => "\\" + c).replace(/\n/g, "\\n");
    const ics = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//kam-dnes//SK", "BEGIN:VEVENT",
      `UID:${e.id}@kam-dnes`, `DTSTAMP:${icsDate(new Date())}`, `DTSTART:${icsDate(a)}`, `DTEND:${icsDate(b)}`,
      `SUMMARY:${escI(e.title)}`, `LOCATION:${escI(e.venue)}`, `URL:${e.url || ""}`,
      `DESCRIPTION:${escI((e.url || "") + "\n" + (e.description || "").slice(0, 300))}`,
      "BEGIN:VALARM", "TRIGGER:-PT2H", "ACTION:DISPLAY", "DESCRIPTION:Pripomienka", "END:VALARM",
      "END:VEVENT", "END:VCALENDAR"].join("\r\n");
    const url = URL.createObjectURL(new Blob([ics], { type: "text/calendar" }));
    const a2 = document.createElement("a");
    a2.href = url; a2.download = `${e.title.replace(/[^\w\- ]+/g, "").slice(0, 40) || "podujatie"}.ics`;
    document.body.appendChild(a2); a2.click(); a2.remove();
    setTimeout(() => URL.revokeObjectURL(url), 4000);
  }

  // ---------- štart ----------
  function prep(e) {
    e._s = new Date(e.start);
    e._e = e.end ? new Date(e.end) : null;
    return e;
  }

  function bind() {
    $("#catChips").innerHTML = CATS.map((c) => `<button class="chip" data-cat="${c.key}">${c.label}</button>`).join("");
    document.querySelectorAll(".mode").forEach((b) => b.onclick = () => { S.mode = b.dataset.mode; store.set("mode", S.mode); S.limit = PAGE; render(); scrollTo(0, 0); });
    $("#dateChips").onclick = (ev) => { const b = ev.target.closest(".chip"); if (!b) return; S.range = b.dataset.range; S.limit = PAGE; render(); scrollTo(0, 0); };
    $("#catChips").onclick = (ev) => { const b = ev.target.closest(".chip"); if (!b) return; S.cat = b.dataset.cat; S.limit = PAGE; render(); };
    $("#searchBtn").onclick = () => { const w = $("#searchWrap"); w.hidden = !w.hidden; if (!w.hidden) $("#search").focus(); else { S.q = ""; $("#search").value = ""; render(); } };
    $("#search").oninput = (ev) => { S.q = norm(ev.target.value.trim()); render(); };
    $("#list").onclick = (ev) => {
      const c = ev.target.closest(".card"); if (!c) return;
      const id = c.dataset.id;
      const e = S.events.find((x) => x.id === id) || (S.favs[id] && prep({ ...S.favs[id] }));
      if (e) openSheet(e);
    };
    $("#backdrop").onclick = closeSheet;
    document.addEventListener("keydown", (ev) => { if (ev.key === "Escape") closeSheet(); });
  }

  async function load() {
    bind();
    try {
      const r = await fetch(`data/events.json?v=${Math.floor(Date.now() / 36e5)}`);
      S.data = await r.json();
    } catch (err) {
      $("#list").innerHTML = `<p class="empty">Nepodarilo sa načítať dáta.<small>${esc(err.message)}</small></p>`;
      return;
    }
    S.events = (S.data.events || []).map(prep).sort((a, b) => a._s - b._s);
    // ak dnes už nič zaujímavé nie je (večer), prepni na zajtra
    render();
    renderFoot();
    if (S.mode === "pick" && !$("#list .card")) { S.range = "tomorrow"; render(); }
  }

  if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
  load();
})();
