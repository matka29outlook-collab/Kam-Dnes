"""Hodnotenie podujatí podľa tvojho vkusu (config/preferencie.json).

Každé podujatie dostane skóre 0–10 a krátke dôvody („prečo“), ktoré vidíš v appke.
"""
import re

from common import norm


def _has(text, words):
    t = norm(text)
    return [w for w in words if norm(w) in t]


def _price_eur(price):
    nums = [float(x.replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)?", price or "")]
    return min(nums) if nums else None


def score_film(ev, P):
    F = P["filmy"]
    reasons = []
    title_text = ev["title"]
    genres = [g.capitalize() for g in (ev.get("genres") or [])]
    if _has(title_text, F["zakazane_slova_v_nazve"]) and not any(v in ("Titulky", "Originálna verzia") for v in ev.get("versions", [])):
        return 0, ["dabing / blockbuster"]
    if any(g in F["zakazane_zanre"] for g in genres):
        return 0, ["animák / detské"]
    for combo in F["zakazane_ak_spolu"]:
        if all(g in genres for g in combo):
            return 0, ["akčný " + "/".join(combo)]

    venues = " ".join(s["venue"] for s in ev.get("sessions", [])) or ev.get("venue", "")
    art = bool(_has(venues, F["art_kina"]))
    only_multiplex = not art and bool(_has(venues, F["multikina"]))

    r = ev.get("rating")
    if r is None:
        s = 5 if (art and F.get("bez_hodnotenia_povolit_ak_art_kino", True)) else 4
    elif r >= 85:
        s = 9; reasons.append(f"ČSFD {r} %")
    elif r >= 78:
        s = 8; reasons.append(f"ČSFD {r} %")
    elif r >= F["min_hodnotenie_csfd"]:
        s = 6; reasons.append(f"ČSFD {r} %")
    else:
        return 1, [f"slabé hodnotenie {r} %"]

    liked = [g for g in genres if g in F["oblubene_zanre"]]
    if liked:
        s += 1; reasons.append(", ".join(liked[:2]).lower())
    if art:
        s += 1; reasons.append("art kino")
    if "citylife_tip" in (ev.get("tags") or []):
        s += 1; reasons.append("tip redakcie")
    if only_multiplex and not liked:
        s -= 2
    if _has(ev.get("description", "") + " " + title_text, ["festival", "premiéra", "beseda", "diskusia", "ozveny", "cannes", "berlinale", "benátk"]):
        s += 1; reasons.append("festival / beseda")
    return max(0, min(10, s)), reasons


def score_event(ev, P):
    if ev["category"] == "film" and (ev.get("sessions") or ev.get("rating") is not None):
        return score_film(ev, P)

    H, D, W = P["hudba"], P["divadlo"], P["workshopy"]
    text = " ".join([ev["title"], ev.get("description", ""), " ".join(ev.get("tags", []))])
    venue = ev.get("venue", "") + " " + ev.get("address", "")
    tags = set(ev.get("tags", []))
    cat = ev["category"]
    reasons = []
    s = 3.0

    if cat in ("deti", "sport"):
        return 0, ["pre deti / šport"]
    boring = _has(ev["title"] + " " + " ".join(ev.get("tags", [])), P["nudne_slova"])
    if boring:
        return 1, ["nudné: " + boring[0]]
    if _has(ev.get("description", ""), P["nudne_slova"]):
        s -= 2

    if cat == "koncert" or cat == "party":
        if tags & set(H["zakazane_tagy"]) or _has(text, H["zakazane_slova"]):
            return 0, ["hip-hop / metal / punk"]
        lt = tags & set(H["oblubene_tagy"])
        lw = _has(text, H["oblubene_slova"])
        if lt or lw:
            s += 3; reasons.append((list(lt) + lw)[0].replace("_", " ").replace("concert ", ""))
        if _has(venue, H["velke_haly"]):
            s -= 3; reasons.append("veľká hala")
        if cat == "party":
            s -= 1

    elif cat == "divadlo":
        s = 1
        special = _has(text, D["vynimocne_slova"])
        if special:
            s += 5; reasons.append(special[0])
        if (ev.get("followers") or 0) >= D["min_sledovatelov_goout"]:
            s += 4; reasons.append("veľmi populárne")
        if _has(venue, D.get("nezavisle_sceny", [])):
            s += 3; reasons.append("nezávislá scéna")
        if "play_stand_up_comedy" in tags:
            cat = ev["category"] = "standup"

    elif cat == "vystava":
        if tags & {"exhibitions_design", "exhibitions_photography", "exhibitions_installations", "exhibitions_mixed_media", "in_city_art_and_design", "festivals_art_design", "architecture"}:
            s += 3; reasons.append("dizajn / foto / súčasné")
        if "exhibitions_history" in tags:
            s -= 3
        if tags & {"exhibitions_classic", "exhibitions_permanent"}:
            s -= 2
        top = _has(venue, P.get("top_galerie", []))
        if top:
            s += 2; reasons.append(top[0])
        if ev.get("long_running"):
            s -= 1  # dlhodobá výstava – netreba hneď

    elif cat in ("diskusia", "standup"):
        s += 3; reasons.append("diskusia" if cat == "diskusia" else "stand-up")

    elif cat in ("trh", "food"):
        s += 4; reasons.append("trh" if cat == "trh" else "food")

    elif cat == "festival":
        s += 2; reasons.append("festival")

    elif cat == "workshop":
        p = _price_eur(ev.get("price"))
        if _has(text, W["nudne_slova"]):
            return 1, ["dielnička"]
        if p is not None and p > W["max_cena_eur"]:
            return 1, [f"drahý workshop ({p:.0f} €)"]
        s += 1; reasons.append("lacný workshop" if p is not None else "workshop")

    p = _price_eur(ev.get("price"))
    if p is not None and p > P.get("max_cena_eur_drahe", 60):
        s -= 4; reasons.append("drahé")

    fav = _has(venue, P["oblubene_miesta"])
    if fav:
        s += 2; reasons.append(fav[0])
    hits = _has(text, P["zaujimave_slova"])
    if hits:
        s += min(3, len(hits)); reasons.append(hits[0])
    f = ev.get("followers") or 0
    if f >= 300:
        s += 2; reasons.append("hype")
    elif f >= 100:
        s += 1; reasons.append("populárne")

    if ev.get("out_of_town"):
        reasons.append("mimo BA")

    # unikátne dôvody, max 3
    reasons = list(dict.fromkeys(r for r in reasons if r))[:3]
    return max(0, min(10, round(s))), reasons


def apply(events, P):
    for ev in events:
        s, r = score_event(ev, P)
        ev["score"] = s
        ev["why"] = r
    return events
