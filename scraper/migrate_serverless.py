"""
Populate a serverless Payload (Aurora Postgres + S3 media) from the exported
content in migration_data.json, uploading the recovered images straight from
the local media/ folder. No proxy, no Wayback re-fetch.

Run AFTER the serverless Payload is up and an admin user exists, with the API
URL pointing at it.

Usage:
    PAYLOAD_API=https://your-app.amplifyapp.com/api \
    PAYLOAD_EMAIL=admin@blancopop.com PAYLOAD_PASSWORD=... \
    python3 migrate_serverless.py
"""
import json
import os
import mimetypes
import urllib.request
import urllib.error
from pathlib import Path

API = os.getenv("PAYLOAD_API", "http://localhost:3000/api")
EMAIL = os.getenv("PAYLOAD_EMAIL", "admin@blancopop.com")
PASSWORD = os.getenv("PAYLOAD_PASSWORD", "blancopop-admin")
MEDIA_DIR = Path(__file__).resolve().parent.parent / "media"
DATA = Path(__file__).resolve().parent / "migration_data.json"

_token = {"v": ""}
_n = {"v": 0}


def login() -> str:
    req = urllib.request.Request(f"{API}/users/login",
                                 data=json.dumps({"email": EMAIL, "password": PASSWORD}).encode(),
                                 method="POST")
    req.add_header("Content-Type", "application/json")
    return json.loads(urllib.request.urlopen(req).read())["token"]


def api(method, path, body=None):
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
                _token["v"] = login(); continue
            return {"_err": e.code}


def upload(filename: str) -> str | None:
    path = MEDIA_DIR / filename
    if not path.exists():
        return None
    ct = mimetypes.guess_type(filename)[0] or "image/jpeg"
    boundary = "----PayloadBoundary"
    body = (f"--{boundary}\r\n"
            f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
            f"Content-Type: {ct}\r\n\r\n").encode() + path.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(f"{API}/media", data=body, method="POST")
    req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
    req.add_header("Authorization", f"Bearer {_token['v']}")
    for attempt in range(2):
        try:
            with urllib.request.urlopen(req) as r:
                return json.loads(r.read())["doc"]["id"]
        except urllib.error.HTTPError as e:
            if e.code in (401, 403) and attempt == 0:
                _token["v"] = login(); continue
            print(f"  upload {filename}: {e.code}")
            return None


def main():
    data = json.loads(DATA.read_text())
    _token["v"] = login()
    print(f"Connected to {API}")

    # 1. sections
    sec_id = {}
    for slug in data["sections"]:
        name = {"diseno": "diseño", "musica": "música"}.get(slug, slug)
        r = api("POST", "/sections", {"name": name, "slug": slug})
        if r and r.get("doc"):
            sec_id[slug] = r["doc"]["id"]
    # pick up any that already existed
    for d in (api("GET", "/sections?limit=100").get("docs") or []):
        sec_id[d["slug"]] = d["id"]
    print(f"sections: {len(sec_id)}")

    # 2. upload every referenced image once -> filename -> media id
    wanted = set()
    for p in data["posts"]:
        if p["featuredImage"]:
            wanted.add(p["featuredImage"])
        wanted.update(p["images"])
    for g in data["galleries"]:
        wanted.update(g["images"])
    media_id = {}
    for i, fn in enumerate(sorted(wanted), 1):
        mid = upload(fn)
        if mid:
            media_id[fn] = mid
        if i % 200 == 0:
            print(f"  media {i}/{len(wanted)}")
    print(f"media uploaded: {len(media_id)}/{len(wanted)}")

    # 3. posts
    n = 0
    for p in data["posts"]:
        doc = {"title": p["title"], "slug": p["slug"], "body": p["body"],
               "publishedAt": p.get("publishedAt"), "originalUrl": p.get("originalUrl"),
               "waybackTimestamp": p.get("waybackTimestamp")}
        if p.get("section") and p["section"] in sec_id:
            doc["section"] = sec_id[p["section"]]
        if p["featuredImage"] and p["featuredImage"] in media_id:
            doc["featuredImage"] = media_id[p["featuredImage"]]
        imgs = [{"image": media_id[f]} for f in p["images"] if f in media_id]
        if imgs:
            doc["images"] = imgs
        if api("POST", "/posts", doc).get("doc"):
            n += 1
    print(f"posts: {n}")

    # 4. pages + galleries
    for pg in data["pages"]:
        api("POST", "/pages", {"title": pg["title"], "slug": pg["slug"], "body": pg["body"], "originalUrl": pg.get("originalUrl")})
    for g in data["galleries"]:
        imgs = [{"image": media_id[f]} for f in g["images"] if f in media_id]
        api("POST", "/galleries", {"title": g["title"], "slug": g["slug"], "originalUrl": g.get("originalUrl"),
                                   "waybackTimestamp": g.get("waybackTimestamp"), **({"images": imgs} if imgs else {})})
    print(f"pages: {len(data['pages'])}, galleries: {len(data['galleries'])}")
    print("Done.")


if __name__ == "__main__":
    main()
