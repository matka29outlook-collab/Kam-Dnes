# Kam dnes · Bratislava

Tvoja osobná appka do mobilu: **čo sa v Bratislave deje** – kino, koncerty, výstavy, diskusie, stand-up, trhy, food – **vyfiltrované podľa tvojho vkusu**.

- Každé ráno a poobede sa sama aktualizuje (robot na GitHube, zadarmo).
- Zdroje: GoOut, ČSFD (program všetkých kín + hodnotenia), BKIS, bratislava.sk, CityLife, Eventland.
- V appke: **Pre mňa / Všetko / Chcem ísť**, filtre **Dnes / Zajtra / Víkend / 7 dní**, kategórie, hľadanie, **☆ Chcem ísť**, **pridať do kalendára** (Apple, Google, Outlook – akýkoľvek tvoj účet).
- Funguje aj offline s poslednými dátami.
- Nie je viazaná na Claude ani na pracovný účet. Všetko beží na **tvojom** GitHub účte.

---

## Inštalácia (raz, cca 10 minút)

Netreba nič programovať. Stačí klikať.

### 1. Založ si GitHub účet
Na **github.com** → *Sign up*. Použi osobný e-mail.

### 2. Vytvor nový repozitár
1. Vpravo hore **+** → **New repository**.
2. Názov: `kam-dnes` · zvoľ **Public** (GitHub Pages je zadarmo pre verejné repozitáre).
3. **Create repository**.

### 3. Nahraj súbory
1. V novom repozitári klikni na odkaz **uploading an existing file**.
2. Rozbaľ si ZIP z Clauda a **pretiahni do okna obsah priečinka** `kam-dnes` (nie samotný priečinok) – teda `README.md`, `config`, `docs`, `scraper`, `tests`, `requirements.txt`, `.github`…
   - Priečinok `.github` je na Macu skrytý. Vo Finderi stlač **Cmd + Shift + .** aby sa ukázal.
   - Ak ho web nechce zobrať, vytvor ho ručne: **Add file → Create new file**, do názvu napíš `.github/workflows/aktualizacia.yml` a vlož obsah toho súboru.
3. Dole **Commit changes**.

### 4. Zapni web (GitHub Pages)
1. V repozitári **Settings → Pages**.
2. **Source:** zvoľ **GitHub Actions**.

### 5. Spusti prvú aktualizáciu
1. Záložka **Actions** → ak sa pýta, klikni **I understand… enable**.
2. Vľavo **Aktualizácia podujatí** → vpravo **Run workflow** → **Run workflow**.
3. Po 3–6 minútach je zelená fajka ✓. Adresa appky je v **Settings → Pages** (niečo ako `https://tvojemeno.github.io/kam-dnes/`).

### 6. Daj si ju do mobilu ako appku
- **iPhone (Safari):** otvor adresu → tlačidlo **Zdieľať** → **Pridať na plochu**.
- **Android (Chrome):** otvor adresu → menu **⋮** → **Pridať na plochu / Inštalovať aplikáciu**.

Hotovo. Ikonka „k“ na ploche, otvára sa na celú obrazovku ako appka.

---

## Ako si upraviť vkus

Všetko je v **`config/preferencie.json`** (a slovne v `config/vkus.md`).
Na GitHube otvor súbor → ikonka ceruzky ✏️ → uprav → **Commit changes**. Appka sa sama prepočíta za pár minút.

Príklady:
- `"prah_pre_mna": 5` → zvýš na `6`, ak je v „Pre mňa“ priveľa vecí; zníž na `4`, ak primálo.
- `"min_hodnotenie_csfd": 68` → hranica kvality filmov na ČSFD.
- `"oblubene_miesta"` → pridaj miesta, ktoré máš rada (dostanú bonus).
- `"zakazane_slova"` (v sekcii hudba) → čo nechceš vidieť.
- `"trhy_facebook"` → odkazy na FB stránky trhov (časy často len tam).

Nevieš si rady? Pozri nižšie „Pomoc od Clauda“.

---

## Voliteľné: chytrejší výber cez AI

Appka funguje zadarmo na pravidlách. Ak chceš, aby výber doladil Claude (lepšie chápe „zaujímavé / progresívne / jedinečné“):

1. Na **console.anthropic.com** si vytvor API kľúč (platí sa podľa použitia – rádovo centy denne).
2. V repozitári **Settings → Secrets and variables → Actions → New repository secret**.
3. Názov: `ANTHROPIC_API_KEY`, hodnota: tvoj kľúč → **Add secret**.

Pri ďalšej aktualizácii sa v pätičke appky objaví „výber doladený AI“.

---

## Pomoc od Clauda (aj vo free verzii)

Otvor **claude.ai** vo svojom osobnom účte, nahraj tento ZIP (alebo súbory, ktorých sa to týka) a skopíruj text zo súboru **`PRE_CLAUDA.md`**. Claude pochopí, čo to je, a pomôže ti:
- upraviť vkus / filtre,
- pridať nový web ako zdroj,
- opraviť niečo, keď niektorý zdroj prestane fungovať (v pätičke appky uvidíš ✗).

---

## Čo sa kde nachádza

```
config/preferencie.json   ← tvoj vkus v číslach a slovách (upravuješ ty)
config/vkus.md            ← tvoj vkus vlastnými slovami (pre AI)
scraper/                  ← robot, ktorý sťahuje podujatia z webov
  sources/goout.py        ← GoOut (hlavný zdroj)
  sources/csfd.py         ← kiná + hodnotenia z ČSFD
  sources/bkis.py         ← BKIS + bratislava.sk
  sources/citylife.py     ← CityLife
  sources/eventland.py    ← Eventland (trhy, sezónne akcie)
  scoring.py              ← pravidlá „čo je pre mňa“
  ai_rerank.py            ← voliteľné AI doladenie
docs/                     ← samotná appka (web)
  data/events.json        ← aktuálne podujatia (prepisuje robot)
.github/workflows/        ← kedy robot beží (ráno + poobede)
tests/                    ← test bez internetu: python tests/run_offline.py
```

## Obmedzenia (úprimne)

- **Facebook** sa automaticky čítať nedá (blokuje roboty) – trhy preto majú v appke sekciu s priamymi odkazmi na ich FB.
- Weby občas zmenia dizajn a niektorý zdroj prestane fungovať. Appka ide ďalej s ostatnými, v pätičke uvidíš ✗ pri tom, ktorý zlyhal. Oprava = pošli Claudovi `PRE_CLAUDA.md` + ten súbor zo `scraper/sources/`.
- „Chcem ísť“ sa ukladá v telefóne (v prehliadači), nie v cloude.
