"""BKIS.sk (Bratislavské kultúrne a informačné stredisko) + bratislava.sk.

BKIS: kompletný kalendár (300+ podujatí) cez rovnaké volanie, aké robí ich web pri „načítať ďalšie“.
bratislava.sk: výber mesta z __NEXT_DATA__.
"""
import json
import re

from bs4 import BeautifulSoup

from common import get, iso, make_event, parse_sk_date, parse_time, combine, TZ, classify_links
from datetime import datetime

BKIS = "https://www.bkis.sk"
LABEL_CAT = {
    "kino": "film", "film": "film", "hudba": "koncert", "koncert": "koncert", "divadlo": "divadlo",
    "výstava": "vystava", "diskusia": "diskusia", "prednáška": "diskusia", "festival": "festival",
    "pre deti": "deti", "workshop": "workshop", "tanec": "divadlo", "stand-up": "standup",
    "trh": "trh", "gastro": "food",
}


def fetch_bkis(max_pages=80):
    page = BeautifulSoup(get(BKIS + "/podujatia/").text, "html.parser")
    form = {"action": "mpod_ttac_load_events"}
    for inp in page.select('input[type=hidden][name^="_"]'):
        form[inp["name"][1:]] = inp.get("value", "")
    form.update({"cat_ids": "", "mood_id": "", "miesto_id": "all"})

    out, total = [], None
    for p in range(max_pages):
        form["page_id"] = str(p)
        html = get(BKIS + "/wp-admin/admin-ajax.php", method="POST", data=form, pause=0.4).text
        soup = BeautifulSoup(html, "html.parser")
        if total is None:
            c = soup.select_one("#event_count")
            total = int(c.get("value", "0") or 0) if c else 0
        cards = soup.select("a.event")
        if not cards:
            break
        for a in cards:
            labels = [l.get_text(strip=True) for l in a.select(".event-label")]
            name = a.select_one(".event-name")
            fv = [p.get_text(" ", strip=True) for p in a.select("p.font-variation")]
            day = parse_sk_date(fv[0]) if fv else None
            if not name or not day:
                continue
            cat = "ine"
            for l in labels:
                if l.lower() in LABEL_CAT:
                    cat = LABEL_CAT[l.lower()]
                    break
            img = a.select_one("img.wp-block-cover__image-background")
            href = a.get("href", "")
            out.append(make_event(
                id="bkis-" + href.rstrip("/").split("/")[-2] + "-" + day.isoformat(),
                title=name.get_text(" ", strip=True),
                category=cat,
                start=iso(combine(day, parse_time(fv[0]))),
                venue=fv[1] if len(fv) > 1 else "",
                url=href,
                image=img.get("src", "") if img else "",
                tags=[l.lower() for l in labels],
                sources=[{"name": "BKIS", "url": href}],
            ))
        if total and len(out) >= total:
            break
    return out


def fetch_bratislava_sk():
    html = get("https://bratislava.sk/kultura-a-komunity/podujatia").text
    m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
    if not m:
        return []
    data = json.loads(m.group(1))
    out = []
    for q in data.get("props", {}).get("pageProps", {}).get("dehydratedState", {}).get("queries", []):
        if "TootootEvents" not in json.dumps(q.get("queryKey")):
            continue
        for e in q.get("state", {}).get("data", []) or []:
            start = datetime.fromisoformat(e["beginDate"].replace("Z", "+00:00")).astimezone(TZ)
            end = datetime.fromisoformat(e["endDate"].replace("Z", "+00:00")).astimezone(TZ) if e.get("endDate") else None
            out.append(make_event(
                id="bsk-" + e["id"],
                title=e.get("title", ""),
                start=iso(start),
                end=iso(end),
                venue=e.get("address", ""),
                url=e.get("url", ""),
                image=e.get("image", ""),
                sources=[{"name": "bratislava.sk", "url": e.get("url", "")}],
            ))
    return out


SKIP = ("bkis.sk", "tootoot", "google.", "e-bkis", "bratislava.sk", "gstatic", "youtube.com/embed", "sharer", "/share", "intent/", "wa.me", "mailto")


def enrich(ev):
    """Doplní oficiálne odkazy (web/FB/IG) a čas konca z detailu podujatia (len pre vybrané)."""
    try:
        soup = BeautifulSoup(get(ev["url"], pause=0.3).text, "html.parser")
    except Exception:
        return
    main = soup.select_one("main") or soup
    hrefs = [a.get("href", "") for a in main.select("a[href^=http]")]
    ev["links"] = classify_links(hrefs, skip=SKIP) or ev.get("links", [])
    txt = main.get_text(" ", strip=True)
    m = re.search(r"KONIEC:\s*(\d{1,2}\.\s*\d{1,2}\.\s*\d{4})\s*\|?\s*(\d{1,2}:\d{2})?", txt, re.I)
    if m:
        d = parse_sk_date(m.group(1))
        end = combine(d, parse_time(m.group(2) or ""))
        if end and iso(end) > (ev.get("start") or ""):
            ev["end"] = iso(end)
