# Supermarkt-prijsvergelijking Tegelen — bronnen, aanpak & prototype

**Datum:** 23 december 2026 · **Bijlage bij:** `index.html` (app-prototype "Prijsjager") · **Vraag:**** eigen project

## 1. Samenvatting

- **Idee:** boodschappenlijst → goedkoopste prijs per product bij 5 ketens binnen 15 km rond Tegelen (AH, Jumbo, Lidl, Aldi, PLUS), wekelijkse folder-scan, omgang met 3-voor-2/1+1, groeperen per winkel.
- **Kernbevinding:** geen enkele keten heeft een officiële publieke API, maar er zijn twee sterke aggregatielagen: de **PrijsProfeet API** (vandaag live getest) en de self-hostable **nl-supermarkt-mcp**. Voor een product: A (gelicenseerd). Voor persoonlijk gebruik: B (gratis).
- **Prototype:** klikbare mobile app (Material Design 3) met voorbeelddata — zie `index.html`.

## 2. Data-bronnen (getest op 23 dec 2026)

### A. PrijsProfeet API — snelste route naar echte data
- `https://www.prijsprofeet.nl/api/v1` — REST, elke nacht ververst, 19 NL-ketens waaronder alle 5 gewenste (`albert_heijn`, `jumbo`, `lidl`, `aldi`, `plus`).
- **Live geverifieerd vandaag:** `/retailers` (actieve promoties: AH 2.638 · Jumbo 1.745 · PLUS 1.746 · Aldi 272 · Lidl 142), `/search?q=melk` (levering: `price`, `original_price`, `unit_price`, EAN, `promotion_type` o.a. `one_plus_one` / `percentage`, `promotional_keywords` zoals ["1 + 2 GRATIS"], `multi_buy_quantity` / `multi_buy_price`, `valid_from`/`valid_until`, `promo_group_mixable`), `/deals/top?retailer=…`, `/products/changes` (delta-sync).
- **Gratis laag:** zonder key (30/min bulk, 120/min search); gratis key 150/min. **Let op: gratis = alleen aanbiedingen, geen volledig assortiment.** Volledige schapprijzen via betaald endpoint `GET /api/v1/shelf-prices`.
- **Valkuil:** `promotion_status` kent 4 waarden (`active` / `upcoming` / `shelf` / `historical`) — filter op `active` of `?current_only=true`, anders toon je verlopen prijzen. Lidl heeft via deze route weinig (`comparable: false`).
- Bovendien: **MCP-server** op `/api/v1/mcp` (streamable HTTP, zonder auth) — direct te connecten in Hermes/Claude voor agent-gebruik. Voor een eigen app volgens hun documentatie de REST-API gebruiken. Gebruik een User-Agent-header met contactadres.

### B. nl-supermarkt-mcp (Samvox1) — gratis, self-hosted, precies deze functionaliteit
- GitHub: `Samvox1/nl-supermarkt-mcp` (MIT, docker-compose). MCP-server voor NL-supermarkten + drogisten.
- Data: prijzen van **checkjebon.nl** (dagelijks 07:00), aanbiedingen/folders van **folderz.nl** (2×/dag). Dekking: ah ~15k, jumbo ~17k, lidl ~16k, aldi ~1,6k, plus ~14k producten (+10 ketens, + Kruidvat/Etos/Trekpleister).
- Features mappen 1-op-1 op dit idee: prijsvergelijking, **"boodschappenlijst optimalisatie — goedkoopste combinatie"** (= split-mand), folder-aanbiedingen met promo-types (1+1, 2e halve prijs), prijshistorie + alerts, budget-tracking, **winkelrouteplanner** (`plan_winkelroute`).
- Gebruik: als MCP connecteren in Hermes → directe vragen als "wat is deze week goedkoop bij Lidl?"; als backend voor de app: eigen Postgres + sync-scripts uit de repo.

### C. Per keten rechtstreeks (voor v2-compleetheid)

| Keten | Route | Notities |
|---|---|---|
| Albert Heijn | `api.ah.nl` mobile API, anonieme token | productzoeken, detail, **Bonus-aanbiedingen incl. "2+1 gratis"**, winkels zoeken op postcode. Wrappers: `albert-heijn-wrapper` (npm/TS), `albert-heijn-php`, `SupermarktConnector` (Python), `ah-mcp`. Onofficieel, kan veranderen. |
| Jumbo | mobile API via `SupermarktConnector`; `Lars-/Jumbo-Extras-API` | zelfde patroon als AH. |
| Lidl | publieke folder-JSON die lidl.nl zelf gebruikt (`lidl.nl/l/folders/<week>/view/flyer/…`); Apify-actor `crawloop/lidl-weekly-offers-scraper` leest dezelfde JSON (NL + 15 markten, geldigheid + PDF-URL) | geen officiële API. |
| Aldi | `aldi.nl`-aanbiedingenpagina (simpele GET + parse, zie `t0ffifee/discount-scraper`); Apify `aldi-nl-scraper` (~2.800 producten, deze + volgende week) | `FaserF/ha-aldi` gebruikt officiële brochure-API's — maar DE/AT, niet NL. |
| PLUS | `plus.nl/aanbiedingen` scrapebaar (geverifieerd: toont 1+1, "3 voor", "2 voor", %-korting met geldigheidsdata) + `plus.nl/folder` | nieuwe folder wekelijks, doorgaans woensdag. |

### D. Aggregators & prior art
- `checkjebon.nl` — prijzen + aanbiedingen-vergelijking, open source (`supermarkt/checkjebon`).
- `folderz.nl`, `supermarktkoopjes.nl` — folders/aanbiedingen per keten, dagelijks ververst (bronnen voor B).
- **`mijnmandje.nl`** — commerciële app die precies dit idee doet (10 ketens, folder als lijst i.p.v. PDF, prijsgeschiedenis, prijsindex). Competitieve referentie, geen data-bron.

## 3. Wekelijkse folder-scan (pipeline)

1. **Ophalen** — per keten: gestructureerde pagina (AH/Jumbo/PLUS via API of HTML), folder-JSON (Lidl), PDF (Aldi/Lidl-fallback).
2. **Uitlezen** — waar mogelijk gestructureerde JSON; PDF → OCR (Google Vision Text Detection, AWS Textract, of lokale Tesseract) + layout-parse.
3. **Normaliseren** — naam, merk, inhoud, prijs, aktiemechaniek (1+1, 3 voor 2, 2e halve prijs, %), geldigheidsdata; EAN waar aanwezig.
4. **Matchen** — met jouw lijst: eerst op EAN, dan fuzzy op naam+merk+inhoud (LLM helpt; PrijsProfeet heeft `/match/*` op betaalde tiers).
5. **Updaten + melden** — prijzen in de app ververst; optioneel push ("jouw kruidnoten: 3 voor 2 bij AH deze week").

Schema: maandag ochtend 06:00 (de meeste nieuwe folders), woensdag middag (PLUS release midden in de week), dagelijkse prijs-sync 07:00. Een Hermes-cron kan precies dit draaien (zelfde patroon als BotHunter).

## 4. Multi-buy deals (3 voor 2, 1+1, …) — rekenregels

In het prototype geïmplementeerd (`unitPrice()` + badges):

- **3 voor 2:** betaal 2, krijg 3 → effectief 2/3 van de prijs per stuk, **alleen als qty ≥ 3**.
- **1+1 gratis:** effectief de helft, alleen bij qty ≥ 2.
- **2e halve prijs:** 3/4 prijs op het tweede stuk → gemengd; tonen als "vanaf €X".
- **%-korting:** simpel, altijd geldig (vaak met OP=OP / card-required — als notitie tonen).
- **Loyalty-prijzen** (AH Bonus, Jumbo Bonus, Lidl Plus, PLUS extra voor): apart tonen als "card-prijs"; in het prototype meegeteld in deals, in v2 aparte badge.
- UI-regels:
  1. Toon altijd beide: reguliere stuksprijs én dealprijs.
  2. Dealprijs telt mee in totalen **alleen als** de lijst-hoeveelheid het minimum haalt; anders waarschuwingsbadge ("1+1 — vanaf 2 st (lijst: 1)") + tip ("neem er 3: zelfde prijs, 1 extra").
  3. Mix-&-match-groepen ("kies 3 uit 20 voor €5") — PrijsProfeet levert `promo_group_mixable`; in v2: groepen-kiezer.
  4. Nooit stilzwijgend naar de deal-hoeveelheid aanronden — daar verliezen apps hun geloofwaardigheid op.

## 5. Groeperen per winkel / split-mand

- Na de eerste prijscheck: totaal per keten (qty-gewogen, van toepassing zijnde deals inbegrepen) + dekking ("11/14 producten").
- **Split-mand:** greedy per product → goedkoopste keten; toont per winkel: items + subtotaal, totaal, en vergelijking met één winkel ("besparing €0,74" of "geen voordeel — één winkel is makkelijker").
- Realistisch in Tegelen: alle 5 ketens binnen ~2 km van elkaar (Tegelen-centrum + Venlo), dus splitsen over 2–3 winkels kost geen extra rit. Straal 15 km voegt Venlo/Belfeld/Reuver (+ Poiesz e.d.) toe — in v2: routeplanner (nl-supermarkt-mcp heeft `plan_winkelroute`).

## 6. Prototype (`index.html`)

- Klikbare mobile prototype, Material Design 3-tokens (green seed), telefoonframe op desktop / volledig scherm op mobiel.
- Schermen: **Lijst** (toevoegen, suggesties, qty, verwijder, per-product prijssplitsing), **Prijzen** (scan-simulatie → summary, per product met deals, per winkel óf split-mand), **Folder** (scanstatus, filter per keten, uit een aanbieding → lijst), **Meer** (straal 15 km, winkel-toggles, deal/split-switches).
- Alle data is voorbeelddata (week 52, mechanics ingespireerd op echte aanbiedingen). State in localStorage.
- Geverifieerd: geopend in browser, alle schermen + interacties werken, geen console-errors.
- Sinds 25 dec: **locatielaag + live data**. `server.py` is een same-origin proxy (PrijsProfeet stuurt geen CORS-headers) die ook de vereiste User-Agent toevoegt. Met de knop "📍 Mijn locatie" (vereist localhost/HTTPS — op `file://` blokkeert de browser) zoekt de app je plaatsnaam (Nominatim) en alle winkels van de 5 ketens binnen de straal (Overpass, met Nominatim-fallback); vergelijking en winkelkaarten gebruiken dan echte vestigingen + afstanden. De Folder-tab heeft een "⚡ Live"-knop: actuele top-aanbiedingen per keten via PrijsProfeet (gratis laag = alleen actieve aanbiedingen). Getest met gesimuleerde GPS op Tegelen: "5931 TJ Tegelen", 44 winkels binnen 15 km, 15 live deals. Let op: prijzen van deze 5 ketens zijn landelijk — locatie verandert dus de winkellijst/afstanden, niet de prijzen; volledige schapprijzen vereisen de betaalde `shelf-prices`-tier of self-hosted nl-supermarkt-mcp.

## 7. App-naam

Aanbeveling: **Prijsjager** — "jagen" past bij de hunt/laagste-prijs-spirit, kort, Nederlands, memorabel; past in de BotHunter-familie.
Alternatieven: **SlimMandje** (vriendelijk), **KortingsKijker** (allitteratie), **WinkelRadar** (scan/folder-angle), **Boodschappig** (speels).

## 8. Juridisch / ToS-notitie

- Geen enkele NL/BE-keten heeft een officiële publieke API; mobile API's en folder-JSON zijn onofficieel en kunnen veranderen of verdwijnen.
- Scraping voor persoonlijk gebruik is een grijze zone; voor een gepubliceerde app bij voorkeur gelicenseerde route: PrijsProfeet API (heeft voorwaarden + betaalde tiers), of user-driven data (barcode-scan van eigen bonnetjes).
- Respecteer rate limits en bronvermelding (PrijsProfeet eist een bronregel in agent-antwoorden).

## 9. Volgende stappen (v2)

1. Data: PrijsProfeet gratis tier (promoties + search) en/of self-host nl-supermarkt-mcp voor volledige prijzen; test `shelf-prices`-tier als volledige lijstvergelijking nodig is.
2. Prototype → PWA (manifest + service worker) → installeerbaar op telefoon; of React Native als native push-notificaties nodig zijn.
3. Wekelijkse scan via cron (ma 06:00) + Telegram-samenvatting "jouw lijst: deals deze week" — zelfde patroon als BotHunter.
4. Prijsalerts per product ("stuur me een bericht onder €X").
5. Winkel/route: Tegelen → Venlo routeplanner voor split-mand.