/* Kam – osobný kultúrny program pre Bratislavu.
   Dáta: data/events.json (aktualizuje GitHub Actions 2× denne). */
(() => {
  "use strict";

  // ---------- kategórie ----------
  const CATS = [
    { key: "film", label: "Kino", l: "K", c: "--c-film", match: ["film"] },
    { key: "music", label: "Hudba", l: "H", c: "--c-koncert", match: ["koncert"] },
    { key: "art", label: "Výstavy", l: "V", c: "--c-vystava", match: ["vystava"] },
    { key: "talk", label: "Diskusie & stand-up", l: "D", c: "--c-talk", match: ["diskusia", "standup"] },
    { key: "market", label: "Trhy & food", l: "T", c: "--c-market", match: ["trh", "food"] },
    { key: "fest", label: "Festivaly", l: "F", c: "--c-festival", match: ["festival"] },
    { key: "stage", label: "Divadlo", l: "Dv", c: "--c-divadlo", match: ["divadlo"] },
    { key: "club", label: "Kluby", l: "C", c: "--c-party", match: ["party"] },
    { key: "work", label: "Workshopy", l: "W", c: "--c-workshop", match: ["workshop"] },
    { key: "other", label: "Iné", l: "?", c: "--c-ine", match: ["ine", "vylet", "deti", "sport"] },
  ];
  const CAT_OF = {};
  CATS.forEach((c) => c.match.forEach((m) => (CAT_OF[m] = c)));
  const SUB = { film: "Kino", koncert: "Koncert", vystava: "Výstava", diskusia: "Diskusia", standup: "Stand-up", trh: "Trh",
    food: "Food", festival: "Festival", divadlo: "Divadlo", party: "Klub", workshop: "Workshop", ine: "Iné", vylet: "Výlet", deti: "Deti", sport: "Šport" };
  const catOf = (e) => CAT_OF[e.category] || CATS[CATS.length - 1];

  const DAYS = ["nedeľa", "pondelok", "utorok", "streda", "štvrtok", "piatok", "sobota"];
  const DAYS_S = ["ne", "po", "ut", "st", "št", "pi", "so"];
  const MONTHS = ["januára", "februára", "marca", "apríla", "mája", "júna", "júla", "augusta", "septembra", "októbra", "novembra", "decembra"];
  const MONTHS_N = ["Január", "Február", "Marec", "Apríl", "Máj", "Jún", "Júl", "August", "September", "Október", "November", "December"];

  // ---------- úložisko ----------
  const store = {
    mem: {},
    get(k, d) { try { const v = localStorage.getItem(k); return v ? JSON.parse(v) : d; } catch { return this.mem[k] ?? d; } },
    set(k, v) { try { localStorage.setItem(k, JSON.stringify(v)); } catch { this.mem[k] = v; } },
  };

  const $ = (s, el = document) => el.querySelector(s);
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const norm = (s) => String(s || "").normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
  const sod = (d) => new Date(d.getFullYear(), d.getMonth(), d.getDate());
  const addDays = (d, n) => new Date(d.getFullYear(), d.getMonth(), d.getDate() + n);
  const key = (d) => `${d.getFullYear()}-${d.getMonth() + 1}-${d.getDate()}`;
  const hhmm = (d) => `${String(d.getHours()).padStart(2, "0")}:${String(d.getMinutes()).padStart(2, "0")}`;
  const sameDay = (a, b) => key(a) === key(b);

  const S = {
    data: null, events: [],
    day: sod(new Date()),
    mode: store.get("mode", "pick"),     // pick | all
    fav: false,                          // zobrazenie „Chcem ísť“
    cat: null, q: "",
    favs: store.get("favs", {}),
    showAllRunning: false,
  };

  // ---------- pomocné ----------
  const th = () => S.data?.threshold ?? 5;
  const isPick = (e) => (e.score || 0) >= th() && !(e.out_of_town && (!isWeekendDay(e._s) || (e.score || 0) < (S.data.trip_min_score ?? 8)));
  function isWeekendDay(d) { const w = d.getDay(); return w === 0 || w === 6 || (w === 5 && d.getHours() >= 16); }

  function timeRange(e) {
    if (e.long_running) return e._e ? `do ${e._e.getDate()}. ${e._e.getMonth() + 1}.` : "prebieha";
    if (e.sessions?.length) return e.sessions.map((s) => s.time).filter((v, i, a) => a.indexOf(v) === i).slice(0, 4).join(" · ");
    if (e.all_day) {
      if (e._e && !sameDay(e._s, e._e)) return `celý deň · do ${e._e.getDate()}. ${e._e.getMonth() + 1}.`;
      return "celý deň";
    }
    const a = hhmm(e._s);
    if (e._e && e._e > e._s) {
      if (sameDay(e._s, e._e) || e._e - e._s < 14 * 3600e3) return `${a} – ${hhmm(e._e)}`;
      return `${a} – ${e._e.getDate()}. ${e._e.getMonth() + 1}.`;
    }
    return `od ${a}`;
  }

  function matches(e) {
    if (S.cat && !CATS.find((c) => c.key === S.cat).match.includes(e.category)) return false;
    if (S.q) {
      const hay = norm([e.title, e.venue, e.description, (e.genres || []).join(" ")].join(" "));
      if (!S.q.split(/\s+/).every((w) => hay.includes(w))) return false;
    }
    if (S.mode === "pick" && !isPick(e)) return false;
    return true;
  }

  function endedAlready(e) {
    const now = new Date();
    if (e.long_running || e.all_day || e._s > now) return false;
    if (e.sessions?.length) {
      return !e.sessions.some((x) => { const [h, m] = x.time.split(":").map(Number); return new Date(e._s.getFullYear(), e._s.getMonth(), e._s.getDate(), h, m) > now; });
    }
    const until = e._e && e._e > e._s ? e._e : new Date(e._s.getTime() + 2.5 * 3600e3);
    return until < now;
  }

  function dayEvents(d) {
    const from = sod(d), to = addDays(from, 1);
    const main = [], running = [];
    for (const e of S.events) {
      if (!matches(e)) continue;
      if (e.long_running) {
        if (e._s < to && (e._e || e._s) >= from) running.push(e);
      } else if (e._s >= from && e._s < to) {
        if (!endedAlready(e)) main.push(e);
      } else if (e.all_day && e._e && e._s < from && e._e >= from) {
        main.push(e); // viacdňová akcia (napr. trh 2 dni)
      }
    }
    main.sort((a, b) => (!!a.all_day - !!b.all_day) || (a._s - b._s) || ((b.score || 0) - (a.score || 0)));
    running.sort((a, b) => (b.score || 0) - (a.score || 0));
    return { main, running };
  }

  // ---------- karty ----------
  function bigTime(e) {
    if (e.long_running) return `<div class="c-big small">${esc(timeRange(e))}</div>`;
    if (e.all_day) return `<div class="c-big small">celý deň</div>`;
    return `<div class="c-big">${hhmm(e._s)}</div>`;
  }

  function cardHTML(e) {
    const c = catOf(e);
    const fav = !!S.favs[e.id];
    const tags = [];
    if (e.rating != null) tags.push(`<span class="hot">ČSFD ${e.rating} %</span>`);
    else if ((e.score || 0) >= 8) tags.push(`<span class="hot">top tip</span>`);
    const genres = (e.genres || []).map((g) => g.toLowerCase());
    (e.why || []).filter((w) => !/^ČSFD/.test(w) && !genres.some((g) => w.includes(g)) && !norm(e.venue).includes(norm(w))).slice(0, 2).forEach((w) => tags.push(`<span>${esc(w)}</span>`));
    (e.genres || []).slice(0, 2).forEach((g) => tags.push(`<span>${esc(g)}</span>`));
    if (S.mode === "all") tags.push(`<span>${e.score || 0}/10</span>`);
    const sub = e.sessions?.length ? "" : [e.venue, timeRange(e), e.price].filter(Boolean).map(esc).join(" · ");
    const sess = e.sessions?.length
      ? `<div class="sess">${e.sessions.slice(0, 8).map((x) => `<span><b>${esc(x.time)}</b> ${esc(short(x.venue))}</span>`).join("")}${e.sessions.length > 8 ? `<span>+${e.sessions.length - 8}</span>` : ""}</div>` : "";
    return `<article class="card" style="--cc:var(${c.c})" data-id="${esc(e.id)}">
      <div class="c-row"><span class="badge">${c.l}</span><span class="c-cat">${SUB[e.category] || c.label}</span>
        <button class="bm ${fav ? "on" : ""}" data-fav="${esc(e.id)}" aria-label="Chcem ísť">${bmIcon(fav)}</button></div>
      <div class="c-main"><div class="c-title">${esc(e.title)}</div>${bigTime(e)}</div>
      ${sub ? `<div class="c-sub">${sub}</div>` : ""}
      ${sess}
      ${tags.length ? `<div class="c-tags">${tags.join("")}</div>` : ""}
    </article>`;
  }
  const bmIcon = (on) => `<svg viewBox="0 0 24 24" width="16" height="16"><path d="M6.5 3.5h11v17l-5.5-4-5.5 4z" fill="${on ? "currentColor" : "none"}" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/></svg>`;
  const short = (v) => String(v || "").replace(/^Kino\s+/, "").replace(/Cinema City\s*/, "CC ").replace(/\s*\(.*\)$/, "");

  function runHTML(e) {
    const c = catOf(e);
    return `<button class="run" style="--cc:var(${c.c})" data-id="${esc(e.id)}"><i></i><span class="r-t">${esc(e.title)}</span><span class="r-s">${esc(short(e.venue))}${e._e ? ` · do ${e._e.getDate()}. ${e._e.getMonth() + 1}.` : ""}</span></button>`;
  }

  function marketsHTML() {
    const m = S.data.markets || [];
    if (!m.length) return "";
    return `<div class="markets"><h4>Trhy na Facebooku</h4><p>Časy trhov často spresňujú len na FB.</p>
      ${m.map((x) => `<a href="${esc(x.facebook || x.web)}" target="_blank" rel="noopener">${esc(x.nazov)}</a>`).join("")}</div>`;
  }

  // ---------- vykreslenie ----------
  function renderHead() {
    const t = sod(new Date());
    const diff = Math.round((S.day - t) / 864e5);
    if (S.fav) { $("#t1").textContent = "Chcem ísť"; $("#t2").textContent = `${Object.keys(S.favs).length} uložených`; }
    else {
      $("#t1").textContent = diff === 0 ? "Dnes" : diff === 1 ? "Zajtra" : cap(DAYS[S.day.getDay()]);
      $("#t2").textContent = `${S.day.getDate()}. ${MONTHS[S.day.getMonth()]}`;
    }
    $("#modeLbl").textContent = S.mode === "pick" ? "Pre mňa" : "Všetko";
    $("#favBtn").classList.toggle("on", S.fav);
    const n = Object.keys(S.favs).length;
    $("#favN").textContent = n ? n : "";
    $("#cats").innerHTML = `<button class="cat all ${!S.cat ? "on" : ""}" data-cat="">Všetko</button>` +
      CATS.map((c) => `<button class="cat ${S.cat === c.key ? "on" : ""}" data-cat="${c.key}"><i style="background:var(${c.c})">${c.l}</i>${c.label}</button>`).join("");
  }
  const cap = (s) => s[0].toUpperCase() + s.slice(1);

  function render() {
    renderHead();
    renderDial();
    const list = $("#list");
    if (S.fav) return renderFavs(list);

    const { main, running } = dayEvents(S.day);
    let html = "";
    if (S.cat === "market") html += marketsHTML();
    if (main.length) {
      html += `<div class="sec"><h3>${sameDay(S.day, new Date()) ? "Dnes sa deje" : "V tento deň"}</h3><span>${main.length}</span></div>`;
      html += `<div class="stack">${main.map(cardHTML).join("")}</div>`;
    } else {
      html += S.mode === "pick"
        ? `<p class="empty">V tento deň nič pre teba.<small>Skús iný deň dole alebo prepni na „Všetko“.</small></p>`
        : `<p class="empty">Nič sa nenašlo.</p>`;
    }
    if (running.length) {
      const lim = S.showAllRunning ? running.length : 6;
      html += `<div class="sec"><h3>Prebieha</h3><span>výstavy a dlhodobé · ${running.length}</span></div>`;
      html += running.slice(0, lim).map(runHTML).join("");
      if (running.length > lim) html += `<button class="more" id="moreRun">Zobraziť všetky (${running.length})</button>`;
    }
    list.innerHTML = html;
    const mr = $("#moreRun"); if (mr) mr.onclick = () => { S.showAllRunning = true; render(); };
  }

  function renderFavs(list) {
    const now = sod(new Date());
    const items = Object.values(S.favs).map(prep).filter((e) => (e._e || e._s) >= now).sort((a, b) => a._s - b._s);
    if (!items.length) { list.innerHTML = `<p class="empty">Zatiaľ nič uložené.<small>Ťukni na záložku pri podujatí.</small></p>`; return; }
    let html = "", last = "";
    for (const e of items) {
      const k = key(e._s);
      if (k !== last) { html += `${last ? "</div>" : ""}<div class="sec"><h3>${cap(DAYS[e._s.getDay()])} ${e._s.getDate()}. ${e._s.getMonth() + 1}.</h3></div><div class="stack">`; last = k; }
      html += cardHTML(e);
    }
    list.innerHTML = html + "</div>";
  }

  function picksCount(d) {
    const from = sod(d), to = addDays(from, 1);
    const out = [];
    for (const e of S.events) if (!e.long_running && e._s >= from && e._s < to && isPick(e)) out.push(e);
    return out;
  }

  function renderDial() {
    const t = sod(new Date());
    let html = "";
    for (let i = 0; i < 21; i++) {
      const d = addDays(t, i);
      const n = Math.min(3, Math.ceil(picksCount(d).length / 4));
      const we = d.getDay() === 0 || d.getDay() === 6;
      html += `<button class="day ${!S.fav && sameDay(d, S.day) ? "on" : ""} ${we ? "we" : ""}" data-day="${i}"><small>${i === 0 ? "dnes" : DAYS_S[d.getDay()]}</small><b>${d.getDate()}</b><span class="dots">${"<i></i>".repeat(n)}</span></button>`;
    }
    const dial = $("#dial");
    const sl = dial.scrollLeft;
    dial.innerHTML = html;
    dial.scrollLeft = sl;
  }
  function scrollDialToDay() {
    const on = $("#dial .day.on");
    if (on) on.scrollIntoView({ inline: "center", block: "nearest", behavior: "smooth" });
  }

  function renderFoot() {
    const d = S.data, gen = d.generated ? new Date(d.generated) : null;
    const src = Object.entries(d.sources || {}).map(([n, s]) => `<span class="${s.ok ? "" : "bad"}">${s.ok ? "✓" : "✗"} ${esc(n)}</span>`).join(" · ");
    $("#foot").innerHTML = `Aktualizované ${gen ? `${gen.getDate()}. ${gen.getMonth() + 1}. ${hhmm(gen)}` : "?"}${d.ai ? " · doladené AI" : ""}<br>${src}`;
  }

  // ---------- kalendár ----------
  function openCalendar() {
    const t = sod(new Date());
    const last = S.events.reduce((m, e) => (e._s > m ? e._s : m), addDays(t, 20));
    const months = [];
    for (let m = new Date(t.getFullYear(), t.getMonth(), 1); m <= last && months.length < 3; m = new Date(m.getFullYear(), m.getMonth() + 1, 1)) months.push(m);
    let html = `<div class="cal"><div class="cal-h"><h2>Kalendár</h2><button class="x" data-close>×</button></div>
      <div class="cal-quick"><button class="btn" data-jump="0">Dnes</button><button class="btn" data-jump="1">Zajtra</button><button class="btn" data-jump="we">Víkend</button></div>`;
    for (const m of months) {
      html += `<div class="month">${MONTHS_N[m.getMonth()]} ${m.getFullYear()}</div><div class="grid">${["po", "ut", "st", "št", "pi", "so", "ne"].map((w) => `<div class="wd">${w}</div>`).join("")}`;
      const pad = (m.getDay() + 6) % 7;
      const dim = new Date(m.getFullYear(), m.getMonth() + 1, 0).getDate();
      // v aktuálnom mesiaci preskoč týždne, ktoré už prešli
      let first = 1;
      if (m.getMonth() === t.getMonth() && m.getFullYear() === t.getFullYear()) first = Math.max(1, t.getDate() - ((t.getDay() + 6) % 7));
      const lead = first === 1 ? pad : 0;
      for (let i = 0; i < lead; i++) html += "<div></div>";
      for (let dd = first; dd <= dim; dd++) {
        const d = new Date(m.getFullYear(), m.getMonth(), dd);
        const past = d < t;
        const picks = past ? [] : picksCount(d);
        const cols = [...new Set(picks.sort((a, b) => (b.score || 0) - (a.score || 0)).map((e) => catOf(e).c))].slice(0, 3);
        html += `<button class="cell ${past ? "off" : ""} ${sameDay(d, t) ? "today" : ""} ${sameDay(d, S.day) ? "on" : ""}" ${past ? "disabled" : `data-date="${d.getTime()}"`}>${dd}<span class="dots">${cols.map((c) => `<i style="background:var(${c})"></i>`).join("")}</span></button>`;
      }
      html += "</div>";
    }
    html += `<p class="srcs">Bodky = farby toho najlepšieho pre teba v daný deň.</p></div>`;
    showSheet(html);
    const sh = $("#sheet");
    sh.querySelectorAll("[data-date]").forEach((b) => b.onclick = () => { setDay(new Date(+b.dataset.date)); closeSheet(); });
    sh.querySelectorAll("[data-jump]").forEach((b) => b.onclick = () => {
      const j = b.dataset.jump; let d = sod(new Date());
      if (j === "1") d = addDays(d, 1);
      if (j === "we") { const w = d.getDay(); d = w === 6 || w === 0 ? d : addDays(d, 6 - w); }
      setDay(d); closeSheet();
    });
  }

  // ---------- detail ----------
  const LINK_LABEL = { web: ["W", "Web"], fb: ["f", "Facebook"], ig: ["IG", "Instagram"], tickets: ["€", "Lístky"] };
  function linksHTML(e) {
    const ls = [...(e.links || [])];
    const has = (t) => ls.some((l) => l.type === t);
    const q = encodeURIComponent(e.title);
    const items = ls.map((l) => `<a class="lnk ${l.type}" href="${esc(l.url)}" target="_blank" rel="noopener"><i>${LINK_LABEL[l.type][0]}</i>${LINK_LABEL[l.type][1]}<small>${esc(host(l.url))}</small></a>`);
    if (!has("fb")) items.push(`<a class="lnk fb" href="https://www.facebook.com/search/events?q=${q}" target="_blank" rel="noopener"><i>f</i>Facebook<small>hľadať udalosť</small></a>`);
    if (!has("ig")) items.push(`<a class="lnk ig" href="https://www.google.com/search?q=${encodeURIComponent(`site:instagram.com ${e.title}`)}" target="_blank" rel="noopener"><i>IG</i>Instagram<small>hľadať</small></a>`);
    if (e.url) items.push(`<a class="lnk" href="${esc(e.url)}" target="_blank" rel="noopener"><i>↗</i>${esc(e.sources?.[0]?.name || "Zdroj")}<small>detail</small></a>`);
    const mapQ = encodeURIComponent(`${e.venue || ""} ${e.address || ""} Bratislava`.trim());
    if (e.venue && !e.sessions?.length) items.push(`<a class="lnk" href="https://maps.apple.com/?q=${mapQ}" target="_blank" rel="noopener"><i>⌖</i>Mapa<small>${esc(short(e.venue).slice(0, 18))}</small></a>`);
    return `<div class="links">${items.join("")}</div>`;
  }
  const host = (u) => { try { return new URL(u).hostname.replace(/^www\./, ""); } catch { return ""; } };

  function openDetail(e) {
    const c = catOf(e);
    const fav = !!S.favs[e.id];
    const dayTxt = `${cap(DAYS[e._s.getDay()])} ${e._s.getDate()}. ${e._s.getMonth() + 1}.`;
    const info = [];
    info.push(["Kedy", e.long_running ? `${e._s.getDate()}. ${e._s.getMonth() + 1}. – ${e._e ? `${e._e.getDate()}. ${e._e.getMonth() + 1}.` : "?"}` : `${dayTxt}, ${timeRange(e)}`]);
    if (e.venue && !e.sessions?.length) info.push(["Kde", e.venue + (e.address ? `, ${e.address}` : "")]);
    if (e.price) info.push(["Cena", e.price]);
    if (e.genres?.length) info.push(["Žáner", e.genres.join(", ")]);
    if (e.rating != null) info.push(["ČSFD", `${e.rating} %`]);
    if (e.why?.length) info.push(["Prečo", e.why.join(", ")]);
    const big = e.sessions?.length ? e.sessions[0].time : e.long_running || e.all_day ? "" : hhmm(e._s);
    const end = !e.sessions?.length && !e.long_running && e._e && e._e > e._s && e._e - e._s < 14 * 3600e3 ? `<span style="opacity:.45">–${hhmm(e._e)}</span>` : "";
    const sessions = e.sessions?.length ? `<div class="s-list">${e.sessions.map((x) => `<div><span>${esc(x.venue)}${x.version ? ` · ${esc(x.version)}` : ""}</span><b>${esc(x.time)}</b></div>`).join("")}</div>` : "";
    showSheet(`<div class="d-head" style="--cc:var(${c.c})">
        <div class="c-row"><span class="badge">${c.l}</span><span class="c-cat">${SUB[e.category] || c.label}</span><button class="x" data-close>×</button></div>
        ${e.image ? `<img src="${esc(e.image)}" alt="" onerror="this.remove()">` : ""}
        <h2>${esc(e.title)}</h2>
        <div class="d-when"><div class="big">${big}${end}</div><div class="day-l">${esc(dayTxt)}</div></div>
      </div>
      <div class="d-body">
        <dl class="info">${info.map(([a, b]) => `<dt>${a}</dt><dd>${esc(b)}</dd>`).join("")}</dl>
        ${sessions}
        ${e.description ? `<p class="d-desc">${esc(e.description)}</p>` : ""}
        ${linksHTML(e)}
        <div class="acts">
          <button class="btn ${fav ? "on" : "dark"}" id="dFav">${bmIcon(fav)} ${fav ? "Uložené" : "Chcem ísť"}</button>
          <button class="btn" id="dIcs">＋ Kalendár</button>
          <a class="btn" href="${gcal(e)}" target="_blank" rel="noopener">Google Kal.</a>
        </div>
        <div class="srcs">Zdroj: ${(e.sources || []).map((s) => `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.name)}</a>`).join(", ")}</div>
      </div>`);
    $("#dFav").onclick = () => { toggleFav(e); openDetail(e); render(); };
    $("#dIcs").onclick = () => ics(e);
  }

  function showSheet(html) {
    const sh = $("#sheet");
    sh.innerHTML = html; sh.hidden = false; $("#backdrop").hidden = false; sh.scrollTop = 0;
    sh.querySelectorAll("[data-close]").forEach((b) => b.onclick = closeSheet);
  }
  function closeSheet() { $("#sheet").hidden = true; $("#backdrop").hidden = true; }

  function toggleFav(e) {
    if (S.favs[e.id]) delete S.favs[e.id];
    else { const { _s, _e, ...snap } = e; S.favs[e.id] = snap; }
    store.set("favs", S.favs);
  }

  // ---------- kalendár (export) ----------
  const icsD = (d) => d.toISOString().replace(/[-:]/g, "").replace(/\.\d{3}/, "");
  function times(e) {
    let start = e._s;
    if (e.sessions?.length) { const [h, m] = e.sessions[0].time.split(":").map(Number); start = new Date(e._s.getFullYear(), e._s.getMonth(), e._s.getDate(), h, m); }
    const end = e._e && e._e > start && !e.long_running ? e._e : new Date(start.getTime() + 2 * 3600e3);
    return [start, end];
  }
  function gcal(e) {
    const [a, b] = times(e);
    return "https://calendar.google.com/calendar/render?" + new URLSearchParams({ action: "TEMPLATE", text: e.title, dates: `${icsD(a)}/${icsD(b)}`,
      details: `${e.url || ""}\n\n${(e.description || "").slice(0, 400)}`, location: e.venue || "" });
  }
  function ics(e) {
    const [a, b] = times(e);
    const x = (s) => String(s || "").replace(/[\\;,]/g, (c) => "\\" + c).replace(/\n/g, "\\n");
    const body = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//kam//SK", "BEGIN:VEVENT", `UID:${e.id}@kam`, `DTSTAMP:${icsD(new Date())}`,
      `DTSTART:${icsD(a)}`, `DTEND:${icsD(b)}`, `SUMMARY:${x(e.title)}`, `LOCATION:${x(e.venue)}`, `URL:${e.url || ""}`,
      `DESCRIPTION:${x((e.url || "") + "\n" + (e.description || "").slice(0, 300))}`,
      "BEGIN:VALARM", "TRIGGER:-PT2H", "ACTION:DISPLAY", "DESCRIPTION:Pripomienka", "END:VALARM", "END:VEVENT", "END:VCALENDAR"].join("\r\n");
    const url = URL.createObjectURL(new Blob([body], { type: "text/calendar" }));
    const l = document.createElement("a"); l.href = url; l.download = `${e.title.replace(/[^\w\- ]+/g, "").slice(0, 40) || "kam"}.ics`;
    document.body.appendChild(l); l.click(); l.remove(); setTimeout(() => URL.revokeObjectURL(url), 4000);
  }

  // ---------- udalosti ----------
  function setDay(d) { S.day = sod(d); S.fav = false; S.showAllRunning = false; render(); scrollTo(0, 0); setTimeout(scrollDialToDay, 50); }
  const findEv = (id) => S.events.find((x) => x.id === id) || (S.favs[id] && prep({ ...S.favs[id] }));

  function bind() {
    $("#modeBtn").onclick = () => { S.mode = S.mode === "pick" ? "all" : "pick"; store.set("mode", S.mode); render(); };
    $("#searchBtn").onclick = () => { const w = $("#searchWrap"); w.hidden = !w.hidden; if (!w.hidden) $("#search").focus(); else { S.q = ""; $("#search").value = ""; render(); } };
    $("#search").oninput = (ev) => { S.q = norm(ev.target.value.trim()); render(); };
    $("#cats").onclick = (ev) => { const b = ev.target.closest(".cat"); if (!b) return; S.cat = b.dataset.cat || null; render(); };
    $("#dial").onclick = (ev) => { const b = ev.target.closest(".day"); if (!b) return; setDay(addDays(sod(new Date()), +b.dataset.day)); };
    $("#calBtn").onclick = openCalendar;
    $("#titleBtn").onclick = openCalendar;
    $("#favBtn").onclick = () => { S.fav = !S.fav; render(); scrollTo(0, 0); };
    $("#list").onclick = (ev) => {
      const fb = ev.target.closest("[data-fav]");
      if (fb) { const e = findEv(fb.dataset.fav); if (e) { toggleFav(e); render(); } return; }
      const c = ev.target.closest("[data-id]"); if (!c) return;
      const e = findEv(c.dataset.id); if (e) openDetail(e);
    };
    $("#backdrop").onclick = closeSheet;
    document.addEventListener("keydown", (ev) => { if (ev.key === "Escape") closeSheet(); });
  }

  function prep(e) {
    e._s = new Date(e.start); e._e = e.end ? new Date(e.end) : null;
    if (e._e && e._e - e._s > 2 * 864e5) e.long_running = true; // viacdňové (vianočné trhy…) → „Prebieha“
    return e;
  }

  async function load() {
    bind();
    try {
      S.data = await (await fetch(`data/events.json?v=${Math.floor(Date.now() / 36e5)}`)).json();
    } catch (err) {
      $("#list").innerHTML = `<p class="empty">Nepodarilo sa načítať dáta.<small>${esc(err.message)}</small></p>`; return;
    }
    S.events = (S.data.events || []).map(prep).sort((a, b) => a._s - b._s);
    render(); renderFoot();
    // večer, keď už dnes nič nie je, skoč na zajtra
    if (S.mode === "pick" && !dayEvents(S.day).main.length) setDay(addDays(S.day, 1));
  }

  if ("serviceWorker" in navigator) navigator.serviceWorker.register("sw.js").catch(() => {});
  load();
})();
