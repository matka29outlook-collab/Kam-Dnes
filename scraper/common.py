"""Spoločné pomôcky pre všetky zdroje."""
import re
import time
import unicodedata
from datetime import datetime, date, timedelta
from zoneinfo import ZoneInfo

import requests

TZ = ZoneInfo("Europe/Bratislava")

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/124.0 Safari/537.36"
    ),
    "Accept-Language": "sk-SK,sk;q=0.9,cs;q=0.8,en;q=0.7",
    "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
}

session = requests.Session()
session.headers.update(HEADERS)


def get(url, *, params=None, data=None, method="GET", retries=2, pause=0.6, **kw):
    """HTTP požiadavka s opakovaním a slušnou pauzou (aby sme weby nezaťažovali)."""
    last = None
    for attempt in range(retries + 1):
        try:
            r = session.request(method, url, params=params, data=data, timeout=30, **kw)
            time.sleep(pause)
            if r.status_code == 200:
                return r
            last = RuntimeError(f"HTTP {r.status_code} pre {url}")
        except requests.RequestException as e:  # sieťová chyba
            last = e
        time.sleep(2 * (attempt + 1))
    raise last


def now():
    return datetime.now(TZ)


def today():
    return now().date()


def norm(text):
    """Malé písmená bez diakritiky – na porovnávanie slov."""
    if not text:
        return ""
    t = unicodedata.normalize("NFKD", text)
    t = "".join(c for c in t if not unicodedata.combining(c))
    return t.lower()


def slug_key(title, day):
    t = re.sub(r"[^a-z0-9]+", "", norm(title))[:40]
    return f"{t}|{day}"


def clean_text(text, limit=420):
    if not text:
        return ""
    t = re.sub(r"<[^>]+>", " ", text)              # html tagy
    t = re.sub(r"[*_#>`]+", "", t)                 # markdown
    t = re.sub(r"\s+", " ", t).strip()
    if len(t) > limit:
        t = t[: limit].rsplit(" ", 1)[0] + "…"
    return t


def iso(dt):
    if dt is None:
        return None
    if isinstance(dt, date) and not isinstance(dt, datetime):
        return dt.isoformat()
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=TZ)
    return dt.astimezone(TZ).isoformat(timespec="minutes")


def parse_sk_date(text):
    """'28.11.2026' alebo '28. 11. 2026' -> date"""
    m = re.search(r"(\d{1,2})\.\s*(\d{1,2})\.\s*(\d{4})", text or "")
    if not m:
        return None
    d, mth, y = map(int, m.groups())
    try:
        return date(y, mth, d)
    except ValueError:
        return None


def parse_time(text):
    m = re.search(r"(?<![\d.])(\d{1,2}):(\d{2})", text or "")
    if not m:
        return None
    h, mi = map(int, m.groups())
    if h > 23 or mi > 59:
        return None
    return h, mi


def combine(day, hm):
    if day is None:
        return None
    if hm is None:
        return datetime(day.year, day.month, day.day, tzinfo=TZ)
    return datetime(day.year, day.month, day.day, hm[0], hm[1], tzinfo=TZ)


def daterange(start, days):
    for i in range(days):
        yield start + timedelta(days=i)


def classify_links(urls, skip=()):
    """Zoradí odkazy na web / facebook / instagram / lístky (bez duplicít)."""
    out, seen = [], set()
    for u in urls:
        if not u:
            continue
        u = u.strip()
        if not u.startswith("http"):
            u = "https://" + u.lstrip("/")
        low = u.lower()
        if any(x in low for x in skip) or low in seen:
            continue
        seen.add(low)
        if "facebook.com" in low or "fb.me" in low:
            kind = "fb"
        elif "instagram.com" in low:
            kind = "ig"
        elif any(x in low for x in ("ticket", "vstupenk", "listk", "goout.net/sk/listky", "predpredaj")):
            kind = "tickets"
        else:
            kind = "web"
        out.append({"type": kind, "url": u})
    return out[:6]


def make_event(**kw):
    """Jednotný tvar podujatia."""
    ev = {
        "id": None,
        "title": "",
        "category": "ine",
        "start": None,          # ISO dátum/čas
        "end": None,
        "all_day": False,
        "venue": "",
        "address": "",
        "city": "Bratislava",
        "out_of_town": False,
        "url": "",
        "image": "",
        "price": "",
        "description": "",
        "tags": [],
        "genres": [],
        "rating": None,          # ČSFD %
        "followers": None,       # popularita z GoOut
        "sessions": [],          # pre filmy: [{venue, time, url}]
        "links": [],             # oficiálne odkazy [{type: web|fb|ig|tickets, url}]
        "sources": [],
    }
    ev.update({k: v for k, v in kw.items() if v is not None})
    return ev
