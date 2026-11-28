"""ČSFD.sk – program všetkých kín v Bratislave + hodnotenie a žánre filmov."""
import json
import os
import re
from datetime import datetime, timedelta

from bs4 import BeautifulSoup

from common import get, clean_text, iso, make_event, parse_sk_date, parse_time, combine, today

BASE = "https://www.csfd.sk"
CITY = BASE + "/kino/94-bratislava/"
CACHE_FILE = os.path.join(os.path.dirname(__file__), "..", "..", "docs", "data", "csfd_cache.json")


def _load_cache():
    try:
        with open(CACHE_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_cache(cache):
    os.makedirs(os.path.dirname(CACHE_FILE), exist_ok=True)
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, indent=0)


FALLBACK = {
    "457-artkino-za-zrkadlom": "Artkino za zrkadlom", "526-cinema-city-aupark": "Cinema City Aupark",
    "524-cinema-city-eurovea": "Cinema City Eurovea", "525-cinema-city-polus": "Cinema City Polus",
    "2049-cinemax-bratislava": "Cinemax Bratislava", "5798-edison-filmhub": "Edison Filmhub",
    "1764-kino-film-europe-pistoriho-palac": "Kino Film Europe (Pistoriho palác)", "462-kino-luky": "Kino Lúky",
    "522-kino-lumiere": "Kino Lumiere", "374-kino-mladost": "Kino Mladosť",
    "402-kino-nostalgia-nivy": "Kino Nostalgia Nivy", "2725-kino-sluk": "Kino SĽUK",
}


def cinema_links():
    links = {}
    try:
        r = get(CITY)
        t = BeautifulSoup(r.text, "html.parser").title
        print(f"  ČSFD: stránka mesta {len(r.text)} znakov, titulok: {t.get_text(strip=True) if t else '?'}")
        soup = BeautifulSoup(r.text, "html.parser")
    except Exception as e:
        print(f"  ČSFD: stránka mesta zlyhala: {e}")
        soup = BeautifulSoup("", "html.parser")
    for a in soup.select('a[href*="/kino/94-bratislava/"]'):
        href = a.get("href", "")
        if re.search(r"/kino/94-bratislava/\d+-", href):
            name = a.get_text(" ", strip=True).replace("Bratislava - ", "").strip()
            if name:
                links[BASE + href.split("?")[0]] = name
    if not links:
        print("  ČSFD: zoznam kín som nenašiel, používam záložný zoznam")
        links = {f"{CITY}{k}/": v for k, v in FALLBACK.items()}
    return links


def film_detail(path, cache):
    """Hodnotenie, žánre, krajina, popis – s cache (obnova po 5 dňoch)."""
    c = cache.get(path)
    if c and c.get("_ts", "") > (datetime.now() - timedelta(days=5)).isoformat():
        return c
    try:
        soup = BeautifulSoup(get(BASE + path, pause=0.8).text, "html.parser")
    except Exception:
        return c or {}
    rating = None
    r = soup.select_one(".film-rating-average")
    if r:
        m = re.search(r"(\d+)", r.get_text())
        rating = int(m.group(1)) if m else None
    genres = [g.strip() for g in (soup.select_one(".genres").get_text() if soup.select_one(".genres") else "").split("/") if g.strip()]
    origin = re.sub(r"\s+", " ", soup.select_one(".origin").get_text(" ", strip=True)) if soup.select_one(".origin") else ""
    plot = soup.select_one(".plot-full") or soup.select_one(".plot-preview")
    poster = soup.select_one(".film-posters img")
    poster_src = (poster.get("src") or "") if poster else ""
    if poster_src.startswith("//"):
        poster_src = "https:" + poster_src
    d = {
        "rating": rating,
        "genres": genres,
        "origin": origin,
        "plot": clean_text(plot.get_text(" ", strip=True) if plot else "", 380),
        "poster": poster_src,
        "_ts": datetime.now().isoformat(),
    }
    cache[path] = d
    return d


def fetch(days=21):
    cache = _load_cache()
    limit_day = today() + timedelta(days=days)
    films = {}  # (path, date) -> event

    for url, cinema in cinema_links().items():
        try:
            html = get(url, params={"period": "all"}).text
        except Exception as e:
            print(f"  ČSFD: {cinema} zlyhalo: {e}")
            continue
        soup = BeautifulSoup(html, "html.parser")
        n_tables = len(soup.select("table.cinema-table"))
        print(f"  ČSFD {cinema}: {len(html)} znakov, {n_tables} tabuliek")
        current_day = None
        # prechádzame v poradí: nadpis dňa -> tabuľka
        for el in soup.select(".update-box-sub-header, table.cinema-table"):
            if "update-box-sub-header" in (el.get("class") or []):
                current_day = parse_sk_date(el.get_text(" ", strip=True))
                continue
            if not current_day or current_day < today() or current_day > limit_day:
                continue
            for tr in el.select("tr"):
                a = tr.select_one("a.film-title-name")
                if not a:
                    continue
                path = a.get("href", "").split("?")[0]
                title = a.get_text(strip=True)
                icon = tr.select_one("i.icon")
                color = ""
                if icon:
                    color = next((c for c in icon.get("class", []) if c in ("red", "blue", "black", "lightgrey", "grey")), "")
                version = " ".join(s.get("title", "") for s in tr.select("td.td-title span"))
                times = [t.get_text(strip=True) for t in tr.select("td.td-time")]
                times = [t for t in times if parse_time(t)]
                if not times:
                    continue
                key = (path, current_day.isoformat())
                ev = films.get(key)
                if not ev:
                    first = combine(current_day, parse_time(sorted(times)[0]))
                    ev = make_event(
                        id=f"csfd-{re.sub(r'[^0-9]', '', path.split('-')[0])}-{current_day.isoformat()}",
                        title=title,
                        category="film",
                        start=iso(first),
                        url=BASE + path,
                        sources=[{"name": "ČSFD", "url": BASE + path}],
                        csfd_path=path,
                        csfd_color=color,
                        versions=set(),
                    )
                    films[key] = ev
                ev["versions"].add(version)
                for t in times:
                    ev["sessions"].append({"venue": cinema, "time": t, "version": version, "url": url})
                first = combine(current_day, parse_time(sorted(times)[0]))
                if iso(first) < ev["start"]:
                    ev["start"] = iso(first)

    # detaily filmov (raz na film)
    for ev in films.values():
        d = film_detail(ev["csfd_path"], cache)
        ev["rating"] = d.get("rating")
        ev["genres"] = d.get("genres", [])
        ev["description"] = d.get("plot", "")
        ev["image"] = d.get("poster", "")
        ev["origin"] = d.get("origin", "")
        ev["versions"] = sorted(v for v in ev["versions"] if v)
        ev["sessions"].sort(key=lambda s: s["time"])
        ev["venue"] = ", ".join(dict.fromkeys(s["venue"] for s in ev["sessions"]))
    _save_cache(cache)
    return list(films.values())
