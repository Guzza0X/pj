#!/usr/bin/env python3
"""Prijsjager — testserver: statische bestanden + API-proxy.

Waarom een proxy? De supermarkt-API's (PrijsProfeet) sturen geen
CORS-headers, dus de browser blokkeert directe aanroepen vanuit de app.
Deze server draait same-origin met de app en voegt de vereiste
User-Agent-header toe.

Routes:
  /pp/<pad>              -> https://www.prijsprofeet.nl/api/v1/<pad>
  /osm/reverse?lat&lon   -> Nominatim reverse geocoding (plaatsnaam)
  /osm/overpass?data&r&lat&lon
                         -> Overpass API (met mirror-fallback en
                            Nominatim-bakback: 5 merk-zoeken in de bbox)
  alles anders           -> statisch vanuit deze map

Gebruik:  python3 server.py [poort]        (standaard 8090)
          -> http://localhost:8090
         (of --bind 0.0.0.0 voor je telefoon in hetzelfde wifi-netwerk;
          let op: locatie prompt op de telefoon vereist HTTPS, zie README)
"""
import http.server
import socketserver
import urllib.request
import urllib.parse
import json
import math
import sys
import os
import time

PORT = int(sys.argv[1]) if len(sys.argv) > 1 else 8090
ROOT = os.path.dirname(os.path.abspath(__file__))
UA = "PrijsjagerPrototype/0.2 (persoonlijk testproject)"

OVERPASS_HOSTS = [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
BRANDS = {"ah": "Albert Heijn", "jumbo": "Jumbo", "lidl": "Lidl", "aldi": "Aldi", "plus": "PLUS"}


def get_bytes(url, timeout=30):
    req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "*/*"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def get_json(url, timeout=30):
    return json.loads(get_bytes(url, timeout))


def haversine_m(lat1, lon1, lat2, lon2):
    R = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp = p2 - p1
    dl = math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * R * math.asin(math.sqrt(a))


def overpass_query(q):
    """Probeer de Overpass-hosts in volgorde; gooit bij volledige mislukking.
    Korte timeouts: overpass-api.de rate-limit na herhaalde probes; de
    Nominatim-fallback in de handler vangt volledige mislukking af."""
    last = None
    for host in OVERPASS_HOSTS:
        try:
            data = urllib.parse.urlencode({"data": q}).encode()
            req = urllib.request.Request(
                host, data=data,
                headers={"User-Agent": UA, "Content-Type": "application/x-www-form-urlencoded"})
            with urllib.request.urlopen(req, timeout=12) as r:
                return r.read()
        except Exception as e:  # probeer de volgende mirror
            last = e
    raise last or RuntimeError("overpass: geen hosts")


def nominatim_fallback(lat, lon, r):
    """Backup zonder Overpass: 5 merk-zoeken binnen een bbox rond het punt.
    Nominatim-TC: max ~1 request/seconde, dus 1,05s tussen elk."""
    dlat = r / 111320.0
    dlon = r / (111320.0 * math.cos(math.radians(lat)))
    elements = []
    for key, brand in BRANDS.items():
        qs = urllib.parse.urlencode({
            "format": "jsonv2", "q": brand, "limit": 30,
            "viewbox": f"{lon - dlon},{lat + dlat},{lon + dlon},{lat - dlat}",
            "bounded": "1",
        })
        try:
            for item in get_json(f"https://nominatim.openstreetmap.org/search?{qs}"):
                d = haversine_m(lat, lon, float(item["lat"]), float(item["lon"]))
                if d <= r:
                    addr = item.get("address") or {}
                    tags = {
                        "name": item.get("name") or brand,
                        "brand": brand,
                        "addr:city": addr.get("city") or addr.get("town") or addr.get("village") or addr.get("municipality") or addr.get("suburb") or "",
                    }
                    elements.append({
                        "type": "node",
                        "id": abs(hash(item.get("place_id", ""))) % 10 ** 9,
                        "lat": float(item["lat"]), "lon": float(item["lon"]),
                        "tags": tags,
                    })
        except Exception:
            pass
        time.sleep(1.05)
    return json.dumps({"elements": elements, "fallback": "nominatim"}).encode()


class Handler(http.server.SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=ROOT, **kwargs)

    # .webmanifest correct serveren (PWA-manifest)
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".webmanifest": "application/manifest+json",
        ".js": "text/javascript",
    }

    def log_message(self, fmt, *args):
        pass  # stil

    def _send_json(self, payload, status=200):
        body = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        u = urllib.parse.urlparse(self.path)
        p, qs = u.path, urllib.parse.parse_qs(u.query)
        try:
            # --- PrijsProfeet proxy ---
            if p.startswith("/pp/"):
                target = "https://www.prijsprofeet.nl/api/v1/" + urllib.parse.quote(p[len("/pp/"):])
                if u.query:
                    target += "?" + u.query  # query-string doorsturen (?retailer=... etc.)
                self._send_json(get_bytes(target))
                return
            # --- Nominatim reverse geocoding ---
            if p == "/osm/reverse":
                lat, lon = float(qs["lat"][0]), float(qs["lon"][0])
                url = (f"https://nominatim.openstreetmap.org/reverse"
                       f"?format=jsonv2&lat={lat}&lon={lon}&zoom=14")
                self._send_json(get_json(url))
                return
            # --- Overpass (met fallback) ---
            if p == "/osm/overpass":
                q = qs["data"][0]
                r = int(qs.get("r", ["15000"])[0])
                try:
                    self._send_json(overpass_query(q))
                except Exception:
                    lat = float(qs.get("lat", ["51.3439"])[0])
                    lon = float(qs.get("lon", ["6.1217"])[0])
                    self._send_json(nominatim_fallback(lat, lon, r))
                return
        except Exception as e:
            self._send_json({"error": f"upstream: {e}"}, status=502)
            return
        super().do_GET()


class ThreadingServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    daemon_threads = True
    allow_reuse_address = True


if __name__ == "__main__":
    os.chdir(ROOT)
    with ThreadingServer(("0.0.0.0", PORT), Handler) as httpd:
        print(f"Prijsjager-testserver: http://localhost:{PORT}  (cwd: {ROOT})")
        httpd.serve_forever()