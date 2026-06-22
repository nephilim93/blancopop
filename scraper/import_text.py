"""
Idempotent text-only import of scraped blancopop content into Payload.

Creates any post/gallery/page that isn't already present (matched by slug),
skipping existing ones. No image uploads — fetch_images.py owns media and
wires them on afterward. Re-logs in periodically so a long run can't expire.

Usage: python3 import_text.py
"""
import json
import urllib.request
import urllib.error
from pathlib import Path

API = "http://localhost:3000/api"
EMAIL = "admin@blancopop.com"
PASSWORD = "blancopop-admin"
JSONL = Path("output/blancopop.jsonl")

_token = {"v": ""}
_n = {"v": 0}


def login() -> str:
    req = urllib.request.Request(f"{API}/users/login",
                                 data=json.dumps({"email": EMAIL, "password": PASSWORD}).encode(),
                                 method="POST")
    req.add_header("Content-Type", "application/json")
    return json.loads(urllib.request.urlopen(req).read())["token"]


def api(method, path, body=None):
    # refresh token every 200 calls, and on 401/403
    _n["v"] += 1
    if _n["v"] % 200 == 0:
        _token["v"] = login()
    for attempt in range(2):
        data = json.dumps(body).encode() if body else None
        req = urllib.request.Request(f"{API}{path}", data=data, method=method)
        req.add_header("Content-Type", "application/json")
        req.add_header("Authorization", f"Bearer {_token['v']}")
        try:
            with urllib.request.urlopen(req) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            if e.code in (401, 403) and attempt == 0:
                _token["v"] = login()
                continue
            return {"_err": e.code, "_body": e.read().decode()[:120]}


def exists(collection, slug) -> bool:
    r = api("GET", f"/{collection}?where[slug][equals]={urllib.parse.quote(slug)}&limit=0")
    return bool(r and r.get("totalDocs"))


import urllib.parse


def main():
    items = [json.loads(l) for l in JSONL.read_text().split("\n") if l.strip()]
    _token["v"] = login()
    print("Logged in")

    # section name -> id (sections already seeded; just look them up)
    secs = api("GET", "/sections?limit=100")
    section_ids = {}
    for d in (secs.get("docs") or []):
        section_ids[d["name"]] = d["id"]
        section_ids[d["slug"]] = d["id"]

    posts = [i for i in items if i["type"] == "post"]
    galleries = [i for i in items if i["type"] == "gallery"]
    pages = [i for i in items if i["type"] == "page" and i["slug"] != "seccion"]

    created = {"posts": 0, "galleries": 0, "pages": 0}

    for it in posts:
        if exists("posts", it["slug"]):
            continue
        doc = {
            "title": it["title"] or it["slug"],
            "slug": it["slug"],
            "body": it.get("body_html") or "",
            "originalUrl": it["originalUrl"],
            "waybackTimestamp": it["waybackTimestamp"],
            "publishedAt": it.get("publishedAt"),
        }
        sid = section_ids.get(it.get("section") or "")
        if sid:
            doc["section"] = sid
        r = api("POST", "/posts", doc)
        if r and r.get("doc"):
            created["posts"] += 1
        elif r and r.get("_err"):
            print(f"  post {it['slug']}: {r['_err']} {r['_body']}")

    for it in galleries:
        # galleries share the slug 'inicio'/etc — disambiguate by waybackTimestamp suffix
        slug = it["slug"]
        if exists("galleries", slug):
            slug = f"{slug}-{it['waybackTimestamp']}"
            if exists("galleries", slug):
                continue
        r = api("POST", "/galleries", {"title": it["title"] or it["slug"], "slug": slug,
                                       "originalUrl": it["originalUrl"],
                                       "waybackTimestamp": it["waybackTimestamp"]})
        if r and r.get("doc"):
            created["galleries"] += 1

    for it in pages:
        slug = it["slug"]
        if exists("pages", slug):
            continue
        r = api("POST", "/pages", {"title": it["title"] or it["slug"], "slug": slug,
                                   "body": it.get("body_html") or "",
                                   "originalUrl": it["originalUrl"]})
        if r and r.get("doc"):
            created["pages"] += 1

    print(f"Created: {created}")
    print("Done.")


if __name__ == "__main__":
    main()
