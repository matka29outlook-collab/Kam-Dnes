"""VOLITEĽNÉ: doladenie výberu pomocou Claude API.

Funguje iba ak je v GitHube nastavený secret ANTHROPIC_API_KEY.
Bez neho appka normálne funguje na pravidlách z preferencie.json (zadarmo).
Cena: pár centov denne (model Haiku).
"""
import json
import os

import requests

MODEL = os.environ.get("CLAUDE_MODEL", "claude-haiku-4-5")
VKUS = os.path.join(os.path.dirname(__file__), "..", "config", "vkus.md")


def rerank(events, batch=60):
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        return events, False
    with open(VKUS, encoding="utf-8") as f:
        taste = f.read()

    # posielame len kandidátov (nie úplné nuly) – šetrí to peniaze
    cand = [e for e in events if e.get("score", 0) >= 3]
    for i in range(0, len(cand), batch):
        chunk = cand[i: i + batch]
        items = [
            {
                "i": n,
                "nazov": e["title"],
                "typ": e["category"],
                "miesto": e.get("venue", "")[:80],
                "zanre": e.get("genres", [])[:4],
                "csfd": e.get("rating"),
                "tagy": [t for t in e.get("tags", []) if "_" in t][:5],
                "popis": e.get("description", "")[:260],
            }
            for n, e in enumerate(chunk)
        ]
        prompt = (
            "Toto je kultúrny vkus používateľky:\n\n" + taste +
            "\n\nOhodnoť každé podujatie číslom 0–10 (10 = musí ísť, 0 = vôbec ju nezaujíma) "
            "a pridaj max 6-slovný dôvod po slovensky. Odpovedz IBA JSON poľom "
            '[{"i":0,"s":7,"d":"komorný jazz v Nu Spirit"}].\n\n' + json.dumps(items, ensure_ascii=False)
        )
        try:
            r = requests.post(
                "https://api.anthropic.com/v1/messages",
                headers={"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                json={"model": MODEL, "max_tokens": 4000, "messages": [{"role": "user", "content": prompt}]},
                timeout=120,
            )
            r.raise_for_status()
            txt = r.json()["content"][0]["text"]
            data = json.loads(txt[txt.find("["): txt.rfind("]") + 1])
        except Exception as e:
            print("  AI doladenie zlyhalo (nevadí, idem bez neho):", e)
            return events, False
        for d in data:
            try:
                ev = chunk[int(d["i"])]
            except (KeyError, IndexError, ValueError):
                continue
            ai = max(0, min(10, int(d.get("s", ev["score"]))))
            ev["score"] = round((ev["score"] + ai * 2) / 3)   # AI má väčšiu váhu
            if d.get("d"):
                ev["why"] = [d["d"]] + [w for w in ev.get("why", []) if w != d["d"]][:2]
    return events, True
