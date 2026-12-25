#!/usr/bin/env python3
"""Maak realdata.js — snapshot van ECHTE actuele aanbiedingen (PrijsProfeet, gratis laag).

Why: de app (GitHub Pages) kan niet direct naar PrijsProfeet (geen CORS).
Dit script haalt de data op zodra er naar verwezen wordt en bakt hem in als
static snapshot, zodat de app overal "echte data" toont, duidelijk met
peildatum. Draait de app met server.py, dan ververst de app live bovenop
deze snapshot.

Bron: https://www.prijsprofeet.nl/api/v1 (gratis laag = alleen actuele
aanbiedingen; volledige schapprijzen = betaalde shelf-prices-tier).
Attributie verplicht: "Data: PrijsProfeet (prijsprofeet.nl)".

Gebruik:  python3 make_realdata.py     (schrijft realdata.js in deze map)
Rate-limiet: search 120/min, bulk 30/min — hier bewust 0,7s/1,2s tussen.
"""
import json
import time
import urllib.request
import urllib.parse
from datetime import datetime, timezone

API = "https://www.prijsprofeet.nl/api/v1"
UA = "PrijsjagerPrototype/0.3 snapshot-generator (persoonlijk testproject)"
RETAILERS = ["albert_heijn", "jumbo", "lidl", "aldi", "plus"]

# catalogus-id -> zoekterm (moet matchen met CATALOG in index.html)
SEARCH_TERMS = {
    "melk": "melk", "eieren": "eieren", "bananen": "bananen", "brood": "brood",
    "kaas": "kaas", "haloumi": "haloumi", "kipfilet": "kipfilet", "gehakt": "gehakt",
    "spaghetti": "spaghetti", "tomatensaus": "tomatensaus", "koffie": "koffie",
    "toiletroll": "toiletrollen", "appelsap": "appelsap", "kruidnoten": "kruidnoten",
    "speculaas": "speculaas", "komkommer": "komkommer", "tomaten": "tomaten",
    "aardappelen": "aardappelen", "pindakaas": "pindakaas", "chips": "chips",
}


def get_json(path, params=None, timeout=25, retries=2):
    url = API + "/" + path
    if params:
        url += "?" + urllib.parse.urlencode(params)
    for attempt in range(retries + 1):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except Exception as e:
            if attempt < retries:
                time.sleep(6)
            else:
                print(f"  !! {path} {params}: {e}")
                return None


def compact(r):
    """Compact deal-object (kleine keys = klein bestand)."""
    return {
        "name": r.get("name"), "brand": r.get("brand"), "ean": r.get("ean"),
        "price": r.get("price"), "orig": r.get("original_price"),
        "qty": r.get("quantity"), "unit": r.get("unit"), "uprice": r.get("unit_price"),
        "ptype": r.get("promotion_type"), "kw": r.get("promotional_keywords") or [],
        "spct": r.get("savings_percentage"), "samt": r.get("savings_amount"),
        "mbq": r.get("multi_buy_quantity"), "mbp": r.get("multi_buy_price"),
        "vfrom": r.get("valid_from"), "vuntil": r.get("valid_until"),
        "loy": r.get("loyalty_price"), "lprog": r.get("loyalty_program"),
        "url": r.get("product_url"), "retailer": r.get("retailer"),
        "uc": r.get("unified_category"),
    }


def main():
    search = {}
    total_req = len(SEARCH_TERMS) * len(RETAILERS)
    done = 0
    for pid, term in SEARCH_TERMS.items():
        deals = []
        for ret in RETAILERS:
            d = get_json("search", {"q": term, "retailer": ret, "page_size": "20"})
            done += 1
            print(f"[{done}/{total_req}] {term} @ {ret}", flush=True)
            if not d:
                continue
            results = d.get("results") or []
            # Per keten: uniek op product, hoogste korting eerst, max 4
            results.sort(key=lambda r: (r.get("savings_percentage") or 0), reverse=True)
            seen = set()
            kept = 0
            for r in results:
                key = r.get("product_id") or r.get("name")
                if key in seen:
                    continue
                seen.add(key)
                deals.append(compact(r))
                kept += 1
                if kept >= 4:
                    break
            time.sleep(0.7)  # search: max 120/min
        search[pid] = deals
        print(f"  -> {pid}: {len(deals)} deals", flush=True)

    folder = {}
    for ret in RETAILERS:
        d = get_json("deals/top", {"retailer": ret, "current_only": "true"})
        if not d:
            folder[ret] = []
            continue
        seen = set()
        deals = []
        for arr in ("top_by_percentage", "top_by_amount"):
            for w in d.get(arr) or []:
                p = w.get("representative_product")
                if not p:
                    continue
                key = p.get("product_id") or p.get("name")
                if key in seen:
                    continue
                seen.add(key)
                c = compact(p)
                c["spct"] = w.get("savings_percentage", c.get("spct"))
                c["variants"] = w.get("variant_count")
                deals.append(c)
        deals.sort(key=lambda r: (r.get("spct") or 0), reverse=True)
        folder[ret] = deals[:12]
        print(f"folder {ret}: {len(folder[ret])} deals", flush=True)
        time.sleep(1.2)  # bulk: max 30/min

    now = datetime.now(timezone.utc).astimezone()
    payload = {
        "generated": now.isoformat(timespec="minutes"),
        "source": "prijsprofeet.nl/api/v1 (gratis laag: actuele aanbiedingen)",
        "attribution": "Data: PrijsProfeet (https://www.prijsprofeet.nl)",
        "note": "Alleen actuele aanbiedingen; basisprijzen zonder actie zitten in de betaalde shelf-prices-laag.",
        "search": search,
        "folder": folder,
    }
    with open("realdata.js", "w", encoding="utf-8") as f:
        f.write("/* Snapshot echte aanbiedingen — gegenereerd door make_realdata.py.\n")
        f.write(f"   Peildatum: {now.strftime('%d-%m-%Y %H:%M')} · bron: PrijsProfeet (prijsprofeet.nl)\n")
        f.write("   Compacte keys: name brand ean price orig qty unit uprice ptype kw spct samt\n")
        f.write("   mbq mbp vfrom vuntil loy lprog url retailer uc. Niet handmatig bewerken. */\n")
        f.write("window.PJ_REALDATA = ")
        json.dump(payload, f, ensure_ascii=False, separators=(",", ":"))
        f.write(";\n")
    n_search = sum(len(v) for v in search.values())
    n_folder = sum(len(v) for v in folder.values())
    print(f"\nKlaar: realdata.js — {n_search} zoek-deals + {n_folder} folder-deals")


if __name__ == "__main__":
    main()