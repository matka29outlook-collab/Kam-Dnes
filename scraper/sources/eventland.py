"""Eventland.eu – trhy, festivaly, sezónne akcie v Bratislave a okolí."""
import re
from datetime import timedelta

from bs4 import BeautifulSoup

from common import get, iso, make_event, parse_sk_date, combine, today

BASE = "https://eventland.eu/sk/bratislava-sk/"


def _guess_cat(title):
    t = title.lower()
    if any(w in t for w in ("trh", "market", "blšák", "burza", "jarmok", "tržnica")):
        return "trh"
    if any(w in t for w in ("food", "gastro", "víno", "vino", "pivo", "degust", "burger", "street")):
        return "food"
    if "festival" in t or "fest" in t:
        return "festival"
    if any(w in t for w in ("koncert", "jazz")):
        return "koncert"
    if any(w in t for w in ("výstava", "galéria")):
        return "vystava"
    return "ine"


def fetch(days=21, max_pages=4):
    out, seen = [], set()
    limit = today() + timedelta(days=days)
    for page in range(1, max_pages + 1):
        url = BASE if page == 1 else f"{BASE}page/{page}/"
        try:
            soup = BeautifulSoup(get(url).text, "html.parser")
        except Exception:
            break
        items = [i for i in soup.select(".item-listing") if i.select_one(".item-listing--title a")]
        if not items:
            break
        for it in items:
            a = it.select_one(".item-listing--title a")
            href = a.get("href", "")
            if href in seen:
                continue
            seen.add(href)
            lis = [li.get_text(" ", strip=True) for li in it.select(".item-listing--data li")]
            dates = re.findall(r"\d{1,2}\.\d{1,2}\.\d{4}", " ".join(lis))
            if not dates:
                continue
            d1 = parse_sk_date(dates[0])
            d2 = parse_sk_date(dates[1]) if len(dates) > 1 else None
            if (d2 or d1) < today() or d1 > limit:
                continue
            start = max(d1, today())
            price = next((l for l in lis if "€" in l or l.strip() == "0"), "")
            if price.strip() == "0":
                price = "zadarmo"
            img = it.select_one("img")
            title = a.get_text(strip=True)
            out.append(make_event(
                id="eventland-" + href.rstrip("/").split("/")[-2],
                title=title,
                category=_guess_cat(title),
                start=iso(combine(start, None)),
                end=iso(combine(d2, None)) if d2 else None,
                all_day=True,
                url=href,
                image=img.get("src", "") if img else "",
                price=price,
                long_running=bool(d2 and (d2 - d1).days > 2),
                sources=[{"name": "Eventland", "url": href}],
            ))
    return out
