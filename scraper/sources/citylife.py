"""CityLife.sk – denný kalendár (/kalendar/RRRR-MM-DD). Filmy preskakujeme (tie berieme z ČSFD)."""
import re

from bs4 import BeautifulSoup

from common import get, iso, make_event, parse_time, combine, today, daterange

BASE = "https://www.citylife.sk"
PREFIX_CAT = {
    "koncert": "koncert",
    "vazna-hudba": "koncert",
    "divadlo": "divadlo",
    "vystava": "vystava",
    "festival": "festival",
    "prednaska-diskusia": "diskusia",
    "party": "party",
    "ina-akcia": "ine",
    "vylet": "vylet",
}


def fetch(days=21):
    out = []
    for day in daterange(today(), days):
        try:
            html = get(f"{BASE}/kalendar/{day.isoformat()}", pause=0.5).text
        except Exception as e:
            print(f"  CityLife {day}: {e}")
            continue
        soup = BeautifulSoup(html, "html.parser")
        for g in soup.select(".view-grouping"):
            a = g.select_one("caption a") or g.select_one(".view-grouping-header a")
            if not a:
                continue
            href = a.get("href", "")
            prefix = href.strip("/").split("/")[0]
            if prefix in ("film", "filmy") or prefix not in PREFIX_CAT:
                continue
            title = a.get_text(strip=True)
            if not title:
                continue
            row = g.select_one("tbody tr")
            t = parse_time(row.select_one(".date-display-single").get_text()) if row and row.select_one(".date-display-single") else None
            if t == (0, 0):
                t = None
            venue_el = row.select_one(".views-field-field-akcia-miesto") if row else None
            img = g.select_one(".view-grouping-header img")
            out.append(make_event(
                id=f"citylife-{prefix}-{href.split('/')[-1]}-{day.isoformat()}",
                title=title,
                category=PREFIX_CAT[prefix],
                start=iso(combine(day, t)),
                all_day=t is None,
                venue=venue_el.get_text(" ", strip=True) if venue_el else "",
                url=BASE + href,
                image=img.get("src", "") if img else "",
                sources=[{"name": "CityLife", "url": BASE + href}],
            ))
    return out
