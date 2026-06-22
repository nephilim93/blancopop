"""
Download blancopop images from the Wayback Machine through a residential proxy,
upload them into Payload media, and wire featuredImage + images onto the posts.

Resumable: a url -> media_id map is cached to media_map.json, so re-running
skips anything already uploaded.

Usage:
    export PROXY_URL="http://user:pass@gateway:port"
    python3 fetch_images.py            # fetch images, then wire posts
    python3 fetch_images.py --wire     # only re-wire posts from existing map

Env:
    PROXY_URL        residential rotating endpoint (required for fetching)
    PAYLOAD_EMAIL    default admin@blancopop.com
    PAYLOAD_PASSWORD default blancopop-admin
"""
import json
import os
import sys
import time
import mimetypes
import threading
import urllib.request
import urllib.error
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor, as_completed

API = "http://localhost:3000/api"
EMAIL = os.getenv("PAYLOAD_EMAIL", "admin@blancopop.com")
PASSWORD = os.getenv("PAYLOAD_PASSWORD", "blancopop-admin")
PROXY_URL = os.getenv("PROXY_URL", "")
JSONL = Path("output/blancopop.jsonl")
MAP_FILE = Path("media_map.json")
WORKERS = 20  # ponytail: residential proxy is the bottleneck; raise if it can take more

# url -> media_id, persisted so the whole thing is resumable
_map_lock = threading.Lock()
media_map: dict[str, int] = json.loads(MAP_FILE.read_text()) if MAP_FILE.exists() else {}

# Shared auth token, refreshed under a lock when it expires (403)
_token_lock = threading.Lock()
_token = {"v": ""}


def login() -> str:
    req = urllib.request.Request(
        f"{API}/users/login",
        data=json.dumps({"email": EMAIL, "password": PASSWORD}).encode(),
        method="POST",
    )
    req.add_header("Content-Type", "application/json")
    return json.loads(urllib.request.urlopen(req).read())["token"]


def refresh_token(old: str) -> str:
    """Re-login only if another thread hasn't already refreshed past `old`."""
    with _token_lock:
        if _token["v"] == old or not _token["v"]:
            _token["v"] = login()
        return _token["v"]


# Proxy opener (rotating residential — new IP per request server-side)
_opener = urllib.request.build_opener(
    urllib.request.ProxyHandler({"http": PROXY_URL, "https": PROXY_URL})
) if PROXY_URL else urllib.request.build_opener()


def wayback_url(url: str, ts: str) -> str:
    if "web.archive.org" in url:
        return url
    return f"https://web.archive.org/web/{ts}im_/{url}"


# ponytail: galeria_nodo imagecache derivatives were never archived by Wayback
# (CDX confirms 0 captures) — skip to avoid hammering ~10k guaranteed 404s.
DEAD_PRESET = "imagecache/galeria_nodo/"


def fetch_and_upload(url: str, ts: str, alt: str = "") -> int | None:
    """Download one image through the proxy and upload to Payload. Returns media id."""
    if DEAD_PRESET in url:
        return None
    with _map_lock:
        if url in media_map:
            return media_map[url]

    image_data = content_type = None
    # Try exact article timestamp first, then archive.org's nearest snapshot.
    # 404 means "not at this time" -> try nearest; network error -> retry same.
    candidates = [wayback_url(url, ts)]
    if "web.archive.org" not in url:
        candidates.append(f"https://web.archive.org/web/2im_/{url}")  # nearest capture
    for src in candidates:
        for attempt in range(3):
            try:
                req = urllib.request.Request(src, headers={"User-Agent": "blancopop-recovery/1.0"})
                with _opener.open(req, timeout=45) as r:
                    image_data = r.read()
                    content_type = r.headers.get("Content-Type", "image/jpeg").split(";")[0]
                break
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    break  # not archived at this timestamp; try next candidate
                if attempt == 2:
                    print(f"  ✗ download {src}: {e.code}")
                time.sleep(1.5 * (attempt + 1))
            except Exception:
                if attempt == 2:
                    break
                time.sleep(1.5 * (attempt + 1))  # transient (SSL EOF etc.); proxy rotates IP
        if image_data:
            break
    if not image_data:
        return None

    if not image_data or not content_type.startswith("image"):
        return None

    ext = mimetypes.guess_extension(content_type) or ".jpg"
    filename = url.split("/")[-1].split("?")[0] or f"image{ext}"
    if not Path(filename).suffix:
        filename += ext

    boundary = "----PayloadBoundary"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n"
    ).encode() + image_data + f"\r\n--{boundary}\r\n".encode()
    if alt:
        body += (f'Content-Disposition: form-data; name="alt"\r\n\r\n{alt}\r\n--{boundary}--\r\n').encode()
    else:
        body += f"--{boundary}--\r\n".encode()

    token = _token["v"]
    for attempt in range(2):
        req = urllib.request.Request(f"{API}/media", data=body, method="POST")
        req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
        req.add_header("Authorization", f"Bearer {token}")
        try:
            with urllib.request.urlopen(req) as r:
                mid = json.loads(r.read())["doc"]["id"]
            with _map_lock:
                media_map[url] = mid
            return mid
        except urllib.error.HTTPError as e:
            if e.code in (401, 403) and attempt == 0:
                token = refresh_token(token)  # token expired mid-run, get a fresh one
                continue
            print(f"  ✗ upload {filename}: {e.code} {e.read().decode()[:120]}")
            return None
    return None


def save_map():
    # atomic: write temp then rename, so a crash/overlap can't truncate the map
    with _map_lock:
        tmp = MAP_FILE.with_suffix(".json.tmp")
        tmp.write_text(json.dumps(media_map))
        tmp.replace(MAP_FILE)


def fetch_all(items):
    # Collect unique (url -> ts, alt), preferring an alt if any parent had one
    todo: dict[str, tuple[str, str]] = {}
    for it in items:
        ts = it.get("waybackTimestamp", "20150801")
        for img in (it.get("images") or []) + (it.get("gallery_images") or []):
            u = img["url"]
            if u not in todo or (img.get("alt") and not todo[u][1]):
                todo[u] = (ts, img.get("alt", ""))

    pending = [(u, ts, alt) for u, (ts, alt) in todo.items()
               if u not in media_map and DEAD_PRESET not in u]
    print(f"{len(todo)} unique images, {len(media_map)} already done, {len(pending)} to fetch")

    _token["v"] = login()
    done = ok = 0
    with ThreadPoolExecutor(max_workers=WORKERS) as pool:
        futures = {pool.submit(fetch_and_upload, u, ts, alt): u for u, ts, alt in pending}
        for fut in as_completed(futures):
            done += 1
            if fut.result():
                ok += 1
            if done % 50 == 0:
                save_map()
                print(f"  {done}/{len(pending)} processed, {ok} uploaded, {len(media_map)} in map")
    save_map()
    print(f"Fetch done: {ok}/{len(pending)} newly uploaded, {len(media_map)} total in map")


def wire_posts(items):
    """Attach featuredImage + images array to each post by slug."""
    token = login()

    def api(method, path, body=None):
        nonlocal token
        for attempt in range(2):
            data = json.dumps(body).encode() if body else None
            req = urllib.request.Request(f"{API}{path}", data=data, method=method)
            req.add_header("Content-Type", "application/json")
            req.add_header("Authorization", f"Bearer {token}")
            try:
                with urllib.request.urlopen(req) as r:
                    return json.loads(r.read())
            except urllib.error.HTTPError as e:
                if e.code in (401, 403) and attempt == 0:
                    token = login()
                    continue
                print(f"  ✗ {method} {path}: {e.code} {e.read().decode()[:120]}")
                return None

    posts = [i for i in items if i["type"] == "post"]
    wired = 0
    for it in posts:
        imgs = it.get("images") or []
        ids = [media_map.get(img["url"]) for img in imgs]
        ids = [(img, mid) for img, mid in zip(imgs, ids) if mid]
        if not ids:
            continue
        # find the post by slug
        res = api("GET", f"/posts?where[slug][equals]={it['slug']}&limit=1")
        if not res or not res.get("docs"):
            continue
        post_id = res["docs"][0]["id"]
        featured = ids[0][1]
        gallery = [{"image": mid, "caption": img.get("alt", "")} for img, mid in ids[1:]]
        patch = {"featuredImage": featured}
        if gallery:
            patch["images"] = gallery
        if api("PATCH", f"/posts/{post_id}", patch):
            wired += 1
            if wired % 50 == 0:
                print(f"  wired {wired} posts")
    print(f"Wired {wired} posts with images")


def main():
    if not JSONL.exists():
        sys.exit("Run the spider first.")
    items = [json.loads(l) for l in JSONL.read_text().split("\n") if l.strip()]

    wire_only = "--wire" in sys.argv
    if not wire_only:
        if not PROXY_URL:
            sys.exit("Set PROXY_URL first: export PROXY_URL='http://user:pass@gateway:port'")
        fetch_all(items)
    wire_posts(items)
    print("Done.")


if __name__ == "__main__":
    main()
