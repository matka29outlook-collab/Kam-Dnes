"""Offline test: spustí celý pipeline na uložených ukážkach HTML (bez internetu).

python tests/run_offline.py
"""
import os
import sys
from datetime import date

HERE = os.path.dirname(__file__)
sys.path.insert(0, os.path.join(HERE, "..", "scraper"))
sys.path.insert(0, os.path.join(HERE, "..", "scraper", "sources"))

import common  # noqa: E402

FIX = os.path.join(HERE, "fixtures")


class Resp:
    def __init__(self, text):
        self.text = text
        self.status_code = 200

    def json(self):
        import json
        return json.loads(self.text)


def fake_get(url, params=None, data=None, method="GET", **kw):
    routes = [
        ("goout.net/services", "goout.json"),
        ("csfd.sk/kino/94-bratislava/522", "csfd_lumiere.html"),
        ("csfd.sk/kino/94-bratislava/524", "csfd_eurovea.html"),
        ("csfd.sk/kino/94-bratislava/", "csfd_city.html"),
        ("1899627-uvidis", "csfd_film_uvidis.html"),
        ("1816292-hlavicka", "csfd_film_hlavicka.html"),
        ("999-avengers", "csfd_film_avengers.html"),
        ("citylife.sk/kalendar/2026-11-28", "citylife_day.html"),
        ("eventland.eu/sk/bratislava-sk/page/", None),
        ("eventland.eu", "eventland.html"),
        ("bkis.sk/podujatia", "bkis_page.html"),
        ("admin-ajax", "bkis_ajax0.html" if (data or {}).get("page_id") == "0" else None),
        ("bratislava.sk", "bsk.html"),
    ]
    for frag, f in routes:
        if frag in url:
            if f is None:
                return Resp("<html></html>")
            with open(os.path.join(FIX, f), encoding="utf-8") as fh:
                return Resp(fh.read())
    return Resp("<html></html>")


FROZEN = date(2026, 11, 28)
common.get = fake_get
common.today = lambda: FROZEN

import goout, csfd, citylife, eventland, bkis  # noqa: E402

for m in (goout, csfd, citylife, eventland, bkis):
    if hasattr(m, "get"):
        m.get = fake_get
    if hasattr(m, "today"):
        m.today = lambda: FROZEN
csfd.CACHE_FILE = "/tmp/csfd_cache_test.json"
if os.path.exists(csfd.CACHE_FILE):
    os.remove(csfd.CACHE_FILE)

import run  # noqa: E402

if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else "/tmp/events_test.json"
    run.OUT = out
    run.main()
    import json
    d = json.load(open(out, encoding="utf-8"))
    for e in d["events"]:
        print(f"{e.get('score', 0):>2}  {e['category']:<9} {e['start'][:16]}  {e['title'][:45]:<45} {', '.join(e.get('why', []))}")
