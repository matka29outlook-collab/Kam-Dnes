"""Hlavný skript: stiahne podujatia zo všetkých zdrojov, zlúči, ohodnotí a uloží docs/data/events.json.

Spustenie:  python scraper/run.py
"""
import json
import os
import sys
import time
import traceback

sys.path.insert(0, os.path.dirname(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "sources"))

from common import norm, slug_key, now, iso  # noqa: E402
import scoring  # noqa: E402
import ai_rerank  # noqa: E402
import goout, kina, citylife, eventland, bkis  # noqa: E402

ROOT = os.path.join(os.path.dirname(__file__), "..")
OUT = os.path.join(ROOT, "docs", "data", "events.json")
PREFS = os.path.join(ROOT, "config", "preferencie.json")

KEYWORD_CAT = [
    ("standup", ["stand-up", "standup", "stand up", "open mic"]),
    ("trh", ["trh", "market", "blšák", "bleší", "burza", "jarmok", "burzoblšák"]),
    ("food", ["street food", "food", "gastro", "degust", "ochutnávk"]),
    ("diskusia", ["diskusia", "beseda", "prednáška", "debata", "talk", "rozhovor"]),
    ("vystava", ["výstava", "vernisáž", "expozícia"]),
    ("koncert", ["koncert", "jazz", "recitál", "kvartet"]),
    ("workshop", ["workshop", "dielň", "dielničk"]),
    ("deti", ["pre deti", "detsk", "rozprávk"]),
    ("festival", ["festival"]),
]


def refine_category(ev):
    if ev["category"] not in ("ine", "festival"):
        return
    t = norm(ev["title"])
    for cat, words in KEYWORD_CAT:
        if any(norm(w) in t for w in words):
            ev["category"] = cat
            return


def merge(events):
    """Zlúči duplicity z rôznych webov (rovnaký názov + deň). GoOut/ČSFD majú prednosť."""
    priority = {"CityLife kiná": 0, "ČSFD": 0, "GoOut": 1, "BKIS": 2, "CityLife": 3, "bratislava.sk": 4, "Eventland": 5}
    events.sort(key=lambda e: priority.get(e["sources"][0]["name"], 9))
    by_key = {}
    for ev in events:
        if not ev.get("start") or not ev.get("title"):
            continue
        k = slug_key(ev["title"], ev["start"][:10])
        if k in by_key:
            base = by_key[k]
            names = {s["name"] for s in base["sources"]}
            base["sources"] += [s for s in ev["sources"] if s["name"] not in names]
            for f in ("image", "venue", "description", "price", "links", "end"):
                if not base.get(f) and ev.get(f):
                    base[f] = ev[f]
            if base["category"] == "ine" and ev["category"] != "ine":
                base["category"] = ev["category"]
            base["tags"] = list(dict.fromkeys(base.get("tags", []) + ev.get("tags", [])))
        else:
            by_key[k] = ev
    return list(by_key.values())


KEEP = ["id", "title", "category", "start", "end", "all_day", "venue", "address", "city", "out_of_town", "url",
        "image", "price", "description", "genres", "rating", "origin", "versions", "followers", "sessions", "links",
        "sources", "score", "why", "long_running"]


def main():
    with open(PREFS, encoding="utf-8") as f:
        P = json.load(f)
    days = P.get("dni_dopredu", 21)

    jobs = [
        ("GoOut", lambda: goout.fetch(days)),
        ("Kiná", lambda: kina.fetch(min(days, 10))),
        ("BKIS", bkis.fetch_bkis),
        ("bratislava.sk", bkis.fetch_bratislava_sk),
        ("CityLife", lambda: citylife.fetch(10)),
        ("Eventland", lambda: eventland.fetch(days)),
    ]
    all_events, status = [], {}
    for name, fn in jobs:
        t0 = time.time()
        try:
            evs = fn()
            all_events += evs
            status[name] = {"ok": True, "count": len(evs)}
            print(f"✓ {name}: {len(evs)} podujatí ({time.time() - t0:.0f}s)")
        except Exception as e:
            status[name] = {"ok": False, "error": str(e)[:200]}
            print(f"✗ {name} zlyhal: {e}")
            traceback.print_exc()

    for ev in all_events:
        refine_category(ev)
    events = merge(all_events)
    scoring.apply(events, P)
    events, ai_used = ai_rerank.rerank(events)

    # pre vybrané podujatia z BKIS dotiahni oficiálne odkazy (web / FB / IG) a koniec
    th = P.get("prah_pre_mna", 5)
    picks = [e for e in events if e.get("score", 0) >= th and e["sources"][0]["name"] == "BKIS"][:120]
    for e in picks:
        bkis.enrich(e)
    print(f"✓ Odkazy doplnené pre {len(picks)} podujatí z BKIS")

    events.sort(key=lambda e: (e["start"], -e.get("score", 0)))
    clean = [{k: e.get(k) for k in KEEP if e.get(k) not in (None, "", [], False)} for e in events]

    # ak všetko zlyhalo, neprepíš staré dáta prázdnymi
    if not clean and os.path.exists(OUT):
        print("Žiadne dáta – nechávam predchádzajúci súbor.")
        return

    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump({
            "generated": iso(now()),
            "threshold": P.get("prah_pre_mna", 5),
            "trip_min_score": P.get("vylety", {}).get("min_skore", 8),
            "ai": ai_used,
            "sources": status,
            "markets": P.get("trhy_facebook", []),
            "events": clean,
        }, f, ensure_ascii=False, separators=(",", ":"))
    picks = sum(1 for e in clean if e.get("score", 0) >= P.get("prah_pre_mna", 5))
    print(f"\nHotovo: {len(clean)} podujatí, z toho {picks} pre teba → {OUT}")


if __name__ == "__main__":
    main()
