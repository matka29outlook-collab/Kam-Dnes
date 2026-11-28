# Kontext projektu pre Claude

> Tento súbor je pre akýkoľvek Claude (claude.ai free/pro, Cowork, Claude Code). Prečítaj ho celý, než začneš meniť kód.

## Kto a čo
- **Majiteľka:** Martina – dizajnérka, fotografka, art directorka v Bratislave. Nie je programátorka → vysvetľuj po slovensky, jednoducho, krok za krokom, s klikaním v GitHub webe (nie terminál), pokiaľ nepovie inak.
- **Projekt:** „Kam dnes“ – osobná mobilná web appka (PWA) s kultúrnym programom Bratislavy, filtrovaným podľa jej vkusu.
- **Beží na:** jej osobnom GitHub účte. GitHub Actions 2× denne spustí Python scraper → zapíše `docs/data/events.json` → nasadí `docs/` na GitHub Pages. Žiadny server, žiadne platby (okrem voliteľného AI kľúča).

## Architektúra
```
scraper/run.py           hlavný skript: zdroje → zlúčenie duplicít → skóre → (AI) → docs/data/events.json
scraper/common.py        HTTP (requests, pauzy, opakovanie), dátumy (Europe/Bratislava), make_event() = jednotný tvar
scraper/sources/*.py     každý zdroj má fetch() → list[dict] cez make_event()
scraper/scoring.py       pravidlá 0–10 + krátke dôvody ("why"), číta config/preferencie.json
scraper/ai_rerank.py     voliteľné: ak je env ANTHROPIC_API_KEY, Claude Haiku prehodnotí kandidátov podľa config/vkus.md
docs/                    statická appka: index.html, app.js (vanilla JS), style.css, sw.js (offline), manifest
tests/run_offline.py     celý pipeline na fixtures bez internetu (fixtures v tests/fixtures/)
```

### Zdroje a ako fungujú (stav nov. 2026)
| Zdroj | Metóda |
|---|---|
| GoOut | verejné JSON `goout.net/services/entities/v1/schedules` (cityIds 1108800123 = Bratislava, `include=events,venues,images`, stránkovanie `scrollId`). Má tagy žánrov (`jazz_blues_swing`, `hip_hop`, `exhibitions_design`, `play_stand_up_comedy`, `in_city_city_markets`…). |
| ČSFD | HTML `csfd.sk/kino/94-bratislava/<id-kina>/?period=all`; poradie `.update-box-sub-header` (dátum) → `table.cinema-table` (riadky filmov, `td.td-time`). Detail filmu (hodnotenie `.film-rating-average`, žánre `.genres`) sa kešuje v `docs/data/csfd_cache.json` na 5 dní. |
| BKIS | WordPress AJAX `POST /wp-admin/admin-ajax.php` s `action=mpod_ttac_load_events` + skryté inputy `_*` zo stránky `/podujatia/`, stránkovanie `page_id` (6 na stranu). Karty `a.event`. |
| bratislava.sk | `__NEXT_DATA__` → `dehydratedState.queries[queryKey=TootootEvents]`. |
| CityLife | `/kalendar/RRRR-MM-DD`, bloky `.view-grouping` (caption a = názov, href prefix = kategória). Filmy preskakujeme. |
| Eventland | `/sk/bratislava-sk/` (+ `/page/N/`), `.item-listing`. |

Facebook sa scrapovať nedá (login wall) → trhy sú v `preferencie.json → trhy_facebook` ako odkazy.

### Tvar podujatia (events.json)
`id, title, category, start (ISO s offsetom), end, all_day, venue, address, city, out_of_town, url, image, price, description, tags[], genres[], rating (ČSFD %), followers (GoOut), sessions[{venue,time,version,url}] (filmy), sources[{name,url}], score 0–10, why[], long_running`

Kategórie: `film, koncert, vystava, diskusia, standup, trh, food, festival, divadlo, party, workshop, deti, sport, ine, vylet`.

## Jej vkus (skrátene – detail v config/vkus.md)
Áno: art/psychologické/thrillery/horory/drámy/festivalové filmy (ČSFD ≥ ~68 %), komorné koncerty (Zrkadlový háj, Nu Spirit), jazz, experiment, mladé kapely, rock, sólo nástroje, zvukové veci; besedy, politické diskusie, stand-up, progresívne/performatívne veci; urban markety, blšáky, trhy; dizajn a súčasné umenie (Danubiana top), foto; food akcie; premiéry/vernisáže. Mimo BA len cez víkend a len top.
Nie: Marvel/akčné/animované/detské filmy, hip-hop/rap/metal/punk, veľké haly, drahé workshopy a „dielničky“, staré/historické umenie, deti, šport. Divadlo väčšinou nie (len jedinečné/populárne alebo nezávislé scény).

## Pravidlá pri úpravách
1. **Vkus meníš v `config/preferencie.json` / `config/vkus.md`**, nie v kóde, ak to ide.
2. Nový zdroj = nový súbor `scraper/sources/<nazov>.py` s `fetch()` vracajúcim `make_event(...)`, pridať do `jobs` v `run.py` a do `priority` v `merge()`. Ideálne aj fixture + route v `tests/run_offline.py`.
3. Zdroj musí zlyhať bezpečne (výnimku chytá `run.py`, appka ide ďalej). Buď slušný k webom (pauzy v `get()`).
4. Po zmene: `python tests/run_offline.py` musí prejsť.
5. Martine daj **celý upravený súbor** na skopírovanie a presný návod, kam ho na GitHube vložiť (otvor súbor → ✏️ → nahradiť → Commit changes). Nedávaj jej „diffy“.
6. Ak niektorý zdroj v pätičke appky svieti ✗: v GitHube **Actions → posledný beh → log** ukáže chybu – popros ju, nech ti ju skopíruje.
7. Neukladaj do repozitára heslá ani kľúče. AI kľúč patrí len do GitHub Secrets (`ANTHROPIC_API_KEY`).

## Ďalšie appky
Martina si v budúcnosti môže pridávať ďalšie osobné appky/systémy rovnakým štýlom: samostatný GitHub repozitár, `README.md` s klikacím návodom, `CLAUDE.md` s kontextom a `PRE_CLAUDA.md` s promptom.
