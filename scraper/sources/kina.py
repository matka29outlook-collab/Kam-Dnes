"""Kiná v Bratislave – program z CityLife (všetky kiná), žánre z CityLife, hodnotenie z ČSFD ak to ide.

ČSFD blokuje roboty z GitHubu („nejste robot“), preto je program z CityLife
a ČSFD hodnotenie sa skúša len doplnkovo (pri blokovaní sa preskočí).
"""
import json
import os
import re
from datetime import datetime, timedelta

from bs4 import BeautifulSoup

from common import get, clean_text, iso, make_event, parse_sk_date, parse_time, combine, today, daterange

BASE = "https://www.citylife.sk"
CACHE_FILE = os.path.join(os.path.dirname(__file__), "..", "..", "docs", "data", "kina_cache.json")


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


def film_links(days):
    links = {}
    for day in daterange(today(), days):
        try:
            soup = BeautifulSoup(get(f"{BASE}/kalendar/{day.isoformat()}", pause=0.3).text, "html.parser")
        except Exception as e:
            print(f"  Kiná {day}: {e}")
            continue
        for a in soup.select(".view-grouping caption a, .view-grouping-header a"):
            href = a.get("href", "")
            if href.startswith("/film/") and a.get_text(strip=True):
                links.setdefault(href, a.get_text(strip=True))
    return links


_csfd_blocked = False


def csfd_rating(url):
    """Skúsi ČSFD hodnotenie. Pri ochrane proti robotom prestane skúšať."""
    global _csfd_blocked
    if _csfd_blocked or not url:
        return None
    try:
        html = get(url, pause=0.5, retries=0).text
    except Exception:
        return None
    if "nejste robot" in html or "not a robot" in html.lower():
        _csfd_blocked = True
        print("  Kiná: ČSFD blokuje roboty – hodnotenia vynechávam")
        return None
    m = re.search(r'class="film-rating-average[^"]*"[^>]*>\s*(\d+)\s*%', html)
    return int(m.group(1)) if m else None


def film_page(href):
    soup = BeautifulSoup(get(BASE + href, pause=0.3).text, "html.parser")
    title = soup.select_one("h1")
    genres = list(dict.fromkeys(g.get_text(strip=True).capitalize()
                                for g in soup.select(".field-name-field-tag-obsah .field-item, .field-name-field-tag-obsah a")
                                if g.get_text(strip=True)))
    body = soup.select_one(".field-name-body")
    img = soup.select_one(".field-name-field-plagat img, .field-name-field-obrazok img")
    csfd = next((a["href"] for a in soup.select('a[href*="csfd."]')), "")
    tip = bool(soup.select_one(".field-name-field-tip"))
    schedule = []  # (date, cinema, time)
    for g in soup.select(".view-grouping"):
        head = g.select_one(".view-grouping-header")
        day = parse_sk_date(head.get_text(" ", strip=True)) if head else None
        if not day:
            continue
        for tb in g.select("table"):
            cap = tb.select_one("caption")
            cinema = cap.get_text(" ", strip=True) if cap else ""
            for sp in tb.select(".datedisplaysingle, .date-display-single"):
                t = parse_time(sp.get_text())
                if t:
                    schedule.append((day, cinema, f"{t[0]:02d}:{t[1]:02d}"))
    return {
        "title": title.get_text(" ", strip=True) if title else "",
        "genres": genres,
        "description": clean_text(body.get_text(" ", strip=True) if body else "", 380),
        "image": img.get("src", "") if img else "",
        "csfd": csfd,
        "tip": tip,
        "schedule": schedule,
    }


def fetch(days=10):
    cache = _load_cache()
    limit = today() + timedelta(days=days)
    out = []
    for href, name in film_links(min(days, 7)).items():
        try:
            f = film_page(href)
        except Exception as e:
            print(f"  Kiná: {href} zlyhalo: {e}")
            continue
        c = cache.get(href) or {}
        if "rating" not in c or c.get("_ts", "") < (datetime.now() - timedelta(days=5)).isoformat():
            r = csfd_rating(f["csfd"])
            if r is not None or "rating" not in c:
                c = {"rating": r, "_ts": datetime.now().isoformat()}
                cache[href] = c
        by_day = {}
        for day, cinema, t in f["schedule"]:
            if today() <= day <= limit:
                by_day.setdefault(day, []).append({"venue": cinema, "time": t, "url": BASE + href})
        title = name or f["title"]
        for day, sessions in by_day.items():
            sessions.sort(key=lambda s: s["time"])
            out.append(make_event(
                id=f"kino-{href.strip('/').split('/')[-1]}-{day.isoformat()}",
                title=title,
                category="film",
                start=iso(combine(day, parse_time(sessions[0]["time"]))),
                venue=", ".join(dict.fromkeys(s["venue"] for s in sessions)),
                url=BASE + href,
                image=f["image"],
                description=f["description"],
                genres=f["genres"],
                rating=c.get("rating"),
                sessions=sessions,
                tags=["citylife_tip"] if f["tip"] else [],
                sources=[{"name": "CityLife kiná", "url": BASE + href}] + ([{"name": "ČSFD", "url": f["csfd"]}] if f["csfd"] else []),
            ))
    _save_cache(cache)
    return out
