"""CityLife.sk – denný kalendár (/kalendar/RRRR-MM-DD). Filmy preskakujeme (tie berieme z ČSFD)."""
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
    "trh-gastro": "trh",
    "kurz-workshop": "workshop",
    "vernisaz": "vystava",
}
# CityLife má kalendár rozdelený na karty (filmy berieme z ČSFD, preto chýbajú)
TABS = ["koncerty", "vazna-hudba", "divadla", "vystavy", "ine-akcie", "festivaly", "vernisaze", "premiery", "party"]


def fetch(days=10):
    out, seen, expo = [], set(), {}
    for day in daterange(today(), days):
      for tab in TABS:
        try:
            html = get(f"{BASE}/kalendar/{day.isoformat()}/{tab}", pause=0.3).text
        except Exception as e:
            print(f"  CityLife {day} {tab}: {e}")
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
            if not title or (href, day) in seen:
                continue
            seen.add((href, day))
            if tab == "vystavy" or prefix == "vystava":
                # výstava trvá viac dní – ukáž ju raz ako „prebieha“
                if href in expo:
                    expo[href]["end"] = iso(combine(day, (20, 0)))
                    expo[href]["long_running"] = True
                    continue
            row = g.select_one("tbody tr")
            t = parse_time(row.select_one(".date-display-single").get_text()) if row and row.select_one(".date-display-single") else None
            if t == (0, 0):
                t = None
            venue_el = row.select_one(".views-field-field-akcia-miesto") if row else None
            img = g.select_one(".view-grouping-header img")
            ev = make_event(
                id=f"citylife-{prefix}-{href.split('/')[-1]}-{day.isoformat()}",
                title=title,
                category=PREFIX_CAT[prefix],
                start=iso(combine(day, t)),
                all_day=t is None,
                venue=venue_el.get_text(" ", strip=True) if venue_el else "",
                url=BASE + href,
                image=img.get("src", "") if img else "",
                sources=[{"name": "CityLife", "url": BASE + href}],
            )
            if tab == "vystavy" or prefix == "vystava":
                expo[href] = ev
            out.append(ev)
    return out
