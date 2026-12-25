# Prijsjager — prototype

Boodschappen-prijsvergelijking voor Tegelen (straal 15 km): Albert Heijn, Jumbo, Lidl, Aldi, PLUS.
Wekelijkse folder-scan, 3-voor-2/1+1-rekenregels, en groeperen/splitsen per winkel.

## Openen
- Dubbelklik `index.html` (opent in browser). Smal venster of telefoon = mobile-weergave.
- Alles is **voorbeelddata** (week 52); lijst en instellingen worden lokaal in de browser bewaard.

## Mappenstructuur
- `index.html` — de klikbare app-prototype (Material Design 3, mobile first).
- `supermarkt_prijzen_bronnen_2026-12-23.md` — research: data-bronnen (PrijsProfeet API, nl-supermarkt-mcp, per-keten), folder-scan-pipeline, deal-rekenregels, app-namen.

## App-naam
Aanbeveling: **Prijsjager**. Alternatieven in het research-document (§7).

## Live testen (echte locatie + aanbiedingen)
1. Start de testserver: `python3 server.py` (poort 8090) → open **http://localhost:8090**.
   - Waarom een server? De app roept API's aan die geen CORS-headers sturen; `server.py` is de
     same-origin proxy. Op `file://` blokkeert de browser ook de locatietoegang.
2. Instellingen → **📍 Mijn locatie** → geef toegang. De app zoekt dan je plaatsnaam (Nominatim)
   en alle winkels van de 5 ketens binnen je straal op (OpenStreetMap/Overpass, met fallback).
   Vergelijking en winkelkaarten gebruiken dan je echte dichtstbijzijnde vestigingen + afstanden.
3. Folder → **⚡ Live** haalt de actuele top-aanbiedingen per keten op van prijsprofeet.nl
   (gratis laag: alleen actieve aanbiedingen; geen volledige schapprijzen — daar is een betaalde
   tier of self-hosted nl-supermarkt-mcp voor).
4. Telefoon: `python3 server.py` draait op 0.0.0.0; telefoon moet in hetzelfde wifi-netwerk.
   **Let op:** de locatieprompt vereist HTTPS — via LAN-http (`http://<ip>:8090`) werkt de app
   wél (live folder, UI) maar niet de locatieknop. Voor locatie op de telefoon is een HTTPS-tunnel nodig.
5. Bronvermelding: aanbiedingen/prijzen via prijsprofeet.nl · winkels/locaties © OpenStreetMap.

## Online versie (GitHub Pages)
**https://guzza0x.github.io/pj/** — bereikbaar vanaf elk netwerk (HTTPS).
- 📍 Locatie: werkt — de browser roept Overpass/Nominatim direct aan (beide staan CORS toe).
- ⚡ Live-deals: vereist `server.py` (PrijsProfeet blokkeert browser-calls); op Pages verschijnt een melding.

## License
**View-only — all rights reserved.** Published for visibility/portfolio purposes;
no copying, reuse, modification, or derivative works without written permission.
See [LICENSE](LICENSE).