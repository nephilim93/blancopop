"""
Assign each post to its real editorial category (Moda/Arte/Diseño/Tips/
Entretenimiento/Música/Diversión/Bienestar) by scraping the site's own
seccion/<categoria> listing pages from Wayback, then setting post.section.

The original scrape captured Drupal content-types (articulo/galeria/...),
not the taxonomy category — this recovers the category from the listings.

Any post not found in a listing gets a keyword-based fallback so EVERY post
ends with at least one category (the hard requirement).

Usage: export PROXY_URL=...; python3 assign_categories.py
"""
import os
import re
import json
import time
import urllib.request
import urllib.parse
from pathlib import Path

API = "http://localhost:3000/api"
PROXY = os.getenv("PROXY_URL", "")
_op = urllib.request.build_opener(
    urllib.request.ProxyHandler({"http": PROXY, "https": PROXY})) if PROXY else urllib.request.build_opener()

# url-encoded category slug -> Payload section slug
CATS = {
    "moda": "moda", "arte": "arte", "dise%c3%b1o": "diseno", "tips": "tips",
    "entretenimiento": "entretenimiento", "m%c3%basica": "musica",
    "diversi%c3%b3n": "diversión", "bienestar": "bienestar",
}
# fallback keyword -> section slug, for posts absent from every listing
KW = [
    ("moda", ["moda", "fashion", "vogue", "pasarela", "couture", "estilo", "diseñador", "colección"]),
    ("musica", ["música", "music", "album", "disco", "banda", "concierto", "sonido", "dj"]),
    ("arte", ["arte", "art", "galería", "museo", "pintura", "escultura", "exposición", "artista"]),
    ("diseno", ["diseño", "design", "mueble", "arquitectura", "industrial", "objeto"]),
    ("entretenimiento", ["película", "film", "cine", "serie", "documental", "festival", "teatro"]),
    ("bienestar", ["bienestar", "salud", "yoga", "mindful", "wellness", "meditación"]),
    ("tips", ["tip", "consejo", "guía", "cómo", "how to"]),
    ("diversion", ["diversión", "fun", "viaje", "fiesta", "gadget"]),
]
DEFAULT = "entretenimiento"  # ponytail: catch-all so no post is left uncategorised

WAYBACK = "https://web.archive.org/web"


def login():
    req = urllib.request.Request(f"{API}/users/login",
                                 data=json.dumps({"email": "admin@blancopop.com", "password": "blancopop-admin"}).encode(),
                                 method="POST")
    req.add_header("Content-Type", "application/json")
    return json.loads(urllib.request.urlopen(req).read())["token"]


def fetch(url, timeout=60, tries=5):
    for a in range(tries):
        try:
            return _op.open(urllib.request.Request(url, headers={"User-Agent": "bp/1.0"}), timeout=timeout).read().decode("utf-8", "replace")
        except Exception:
            time.sleep(3)
    return ""


def listing_snapshots(cat_enc):
    """All wayback (ts, original) for seccion/<cat> and its ?page= variants."""
    cdx = (f"https://web.archive.org/cdx/search/cdx?url=blancopop.com/seccion/{cat_enc}*"
           "&fl=timestamp,original&filter=statuscode:200&collapse=digest&limit=1000")
    out = []
    for line in fetch(cdx, tries=6).splitlines():
        parts = line.split(" ")
        if len(parts) == 2:
            out.append((parts[0], parts[1]))
    return out


def slugs_in(html):
    return set(re.findall(r"categorias-de-contenido/([a-z0-9\-]+)", html))


def main():
    token = login()

    def api(method, path, body=None):
        data = json.dumps(body).encode() if body else None
        req = urllib.request.Request(f"{API}{path}", data=data, method=method)
        req.add_header("Content-Type", "application/json")
        req.add_header("Authorization", f"Bearer {token}")
        try:
            return json.loads(urllib.request.urlopen(req).read())
        except Exception as e:
            print(f"  api {method} {path}: {e}")
            return None

    # section slug -> id
    sec_id = {d["slug"]: d["id"] for d in api("GET", "/sections?limit=100")["docs"]}

    # Build slug -> category by unioning every listing snapshot (max coverage)
    slug_cat = {}
    for cat_enc, sec_slug in CATS.items():
        snaps = listing_snapshots(cat_enc)
        found = set()
        for ts, original in snaps:
            html = fetch(f"{WAYBACK}/{ts}/{original}")
            found |= slugs_in(html)
        for s in found:
            slug_cat.setdefault(s, sec_slug)  # first category wins if multiple
        print(f"  {sec_slug:16} {len(snaps)} snapshots -> {len(found)} articles")

    print(f"\nAuthoritative slug->category: {len(slug_cat)} articles")

    # Walk all posts, assign category (authoritative, else keyword fallback)
    page, assigned, fellback = 1, 0, 0
    while True:
        res = api("GET", f"/posts?limit=100&page={page}&depth=0")
        for p in res["docs"]:
            slug = p["slug"]
            sec_slug = slug_cat.get(slug)
            if not sec_slug:
                text = f"{p.get('title','')} {p.get('body','')}".lower()
                sec_slug = next((s for s, kws in KW if any(k in text for k in kws)), DEFAULT)
                fellback += 1
            sid = sec_id.get(sec_slug)
            if sid and p.get("section") != sid:
                api("PATCH", f"/posts/{p['id']}", {"section": sid})
                assigned += 1
        if not res.get("hasNextPage"):
            break
        page += 1

    print(f"\nAssigned {assigned} posts ({fellback} via keyword fallback)")
    # sanity: every post must now have a section
    missing = api("GET", "/posts?where[section][exists]=false&limit=0")["totalDocs"]
    print(f"Posts still without a category: {missing}")
    assert missing == 0, "some posts have no category"
    print("Done.")


if __name__ == "__main__":
    main()
