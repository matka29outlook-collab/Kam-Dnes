"""GoOut.net – hlavný zdroj (koncerty, výstavy, diskusie, stand-up, trhy, divadlo…).

Používa rovnaké verejné dáta, aké si načíta web goout.net/sk/bratislava/akcie/.
"""
from datetime import datetime, timedelta, timezone

from common import get, clean_text, iso, make_event, today, TZ, classify_links

API = "https://goout.net/services/entities/v1/schedules"
BRATISLAVA_CITY_ID = "1108800123"

CATEGORY_MAP = {
    "concerts": "koncert",
    "film": "film",
    "play": "divadlo",
    "exhibitions": "vystava",
    "festivals": "festival",
    "clubbing": "party",
    "for_children": "deti",
    "sport": "sport",
    "in_city": "ine",
    "event": "ine",
    "gastronomy": "food",
}

TAG_CATEGORY = {
    "play_stand_up_comedy": "standup",
    "talk": "diskusia",
    "discussion": "diskusia",
    "conference": "diskusia",
    "in_city_literature": "diskusia",
    "in_city_city_markets": "trh",
    "in_city_fair": "trh",
    "gastronomy_market": "trh",
    "festivals_food": "food",
    "gastronomy_dinner": "food",
    "gastronomy_tasting": "food",
    "workshop": "workshop",
    "projection": "film",
}


def _params(after, before, scroll=None):
    p = [
        ("languages[]", "sk"),
        ("after", after),
        ("before", before),
        ("sort", "popularity:desc"),
        ("notScheduleTags[]", "online"),
        ("grouped", "true"),
        ("limit", "100"),
        ("cityIds[]", BRATISLAVA_CITY_ID),
        ("countryIsos[]", "sk"),
        ("include", "events,venues,images"),
    ]
    if scroll:
        p.append(("scrollId", scroll))
    return p


def _dt(s):
    if not s:
        return None
    return datetime.fromisoformat(s).astimezone(TZ)


def _links(s, ven):
    """Oficiálne odkazy: web organizátora, lístky, FB/IG/web miesta."""
    out = []
    sa, va = s.get("attributes", {}), (ven.get("attributes") or {})
    for u in (sa.get("sourceUrls") or []):
        out.append(u)
    for u in (sa.get("externalTicketsUrl"), va.get("urlFacebook"), va.get("urlInstagram"), va.get("sourceUrl")):
        if u:
            out.append(u)
    return classify_links(out)


def fetch(days=21, max_pages=25):
    start = today()
    after = datetime(start.year, start.month, start.day, tzinfo=TZ).astimezone(timezone.utc)
    before = after + timedelta(days=days)
    fmt = lambda d: d.strftime("%Y-%m-%dT%H:%M:%S.000Z")

    schedules, events, venues, images = [], {}, {}, {}
    scroll = None
    for _ in range(max_pages):
        j = get(API, params=_params(fmt(after), fmt(before), scroll)).json()
        schedules += j.get("schedules", [])
        inc = j.get("included", {}) or {}
        for e in inc.get("events", []) or []:
            events[e["id"]] = e
        for v in inc.get("venues", []) or []:
            venues[v["id"]] = v
        for im in inc.get("images", []) or []:
            images[im["id"]] = im
        scroll = (j.get("meta") or {}).get("nextScrollId")
        if not scroll or not j.get("schedules"):
            break

    out = []
    for s in schedules:
        rel = s.get("relationships", {})
        ev = events.get((rel.get("event") or {}).get("id"))
        if not ev:
            continue
        ven = venues.get((rel.get("venue") or {}).get("id"), {})
        ea, sa = ev.get("attributes", {}), s.get("attributes", {})
        loc = (ev.get("locales") or {}).get("sk") or next(iter((ev.get("locales") or {}).values()), {})
        vloc = (ven.get("locales") or {}).get("sk") or {}
        sloc = (s.get("locales") or {}).get("sk") or {}

        tags = list(dict.fromkeys((ea.get("tags") or []) + (ea.get("categories") or [])))
        cat = CATEGORY_MAP.get(ea.get("mainCategory"), "ine")
        for t in tags:
            if t in TAG_CATEGORY:
                cat = TAG_CATEGORY[t]
                break
        if "for_children" in (ea.get("categories") or []) and ea.get("mainCategory") == "for_children":
            cat = "deti"

        img_ids = [i["id"] for i in (ev.get("relationships", {}).get("images") or [])]
        image = images.get(img_ids[0], {}).get("attributes", {}).get("url", "") if img_ids else ""

        start_dt = _dt(sa.get("startAt"))
        end_dt = _dt(sa.get("endAt"))
        orig_start = _dt(sa.get("startAt"))
        # GoOut dáva 23:59:59 keď koniec nepozná – vtedy koniec nezobrazuj
        if end_dt and orig_start and not sa.get("hasTimeEnd") and end_dt.date() == orig_start.date():
            end_dt = None
        # dlhodobé výstavy: ukáž ich od dneška
        if start_dt and start_dt.date() < today():
            start_dt = datetime(today().year, today().month, today().day, 10, 0, tzinfo=TZ)
        city = (ven.get("attributes") or {}).get("city") or "Bratislava"

        fm = ea.get("filmMeta") or {}
        out.append(make_event(
            id=f"goout-{s['id']}",
            title=loc.get("name", "").strip(),
            category=cat,
            start=iso(start_dt),
            end=iso(end_dt),
            all_day=not sa.get("hasTime", True),
            venue=vloc.get("name", ""),
            address=(ven.get("attributes") or {}).get("address", ""),
            city=city,
            out_of_town="bratislava" not in city.lower(),
            url=sloc.get("siteUrl") or s.get("url", ""),
            image=image,
            price=(sa.get("pricing") or "") + (" €" if sa.get("pricing") else ""),
            description=clean_text(loc.get("description", "")),
            tags=tags,
            followers=(sa.get("counts") or {}).get("followers"),
            csfd_url=fm.get("csfd"),
            long_running=bool(end_dt and orig_start and (end_dt - orig_start).days > 2),
            links=_links(s, ven),
            sources=[{"name": "GoOut", "url": sloc.get("siteUrl") or s.get("url", "")}],
        ))
    return out
