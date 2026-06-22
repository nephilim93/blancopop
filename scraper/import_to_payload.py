"""
Import scraped blancopop content into Payload CMS via its local REST API.

Usage:
    python import_to_payload.py

Requires:
    - Payload dev server running on http://localhost:3000
    - output/blancopop.json produced by the scrapy spider
    - PAYLOAD_EMAIL / PAYLOAD_PASSWORD env vars (or defaults below)
"""
import json
import os
import sys
import mimetypes
import urllib.request
import urllib.parse
import urllib.error
from pathlib import Path

API = "http://localhost:3000/api"
EMAIL = os.getenv("PAYLOAD_EMAIL", "admin@blancopop.com")
PASSWORD = os.getenv("PAYLOAD_PASSWORD", "blancopop-admin")


# ── Helpers ─────────────────────────────────────────────────────────────────

def api(method: str, path: str, body=None, token: str = "", content_type="application/json"):
    url = f"{API}{path}"
    data = json.dumps(body).encode() if body else None
    req = urllib.request.Request(url, data=data, method=method)
    req.add_header("Content-Type", content_type)
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req) as r:
            return json.loads(r.read())
    except urllib.error.HTTPError as e:
        print(f"  HTTP {e.code} {method} {path}: {e.read().decode()[:200]}")
        return None


def upload_image(url: str, alt: str, token: str, wayback_ts: str = "20150801") -> str | None:
    """Download an image from wayback and upload to Payload media."""
    import time
    if not url:
        return None
    # Rewrite to Wayback if it's a blancopop.com URL
    if "blancopop.com" in url and "web.archive.org" not in url:
        url = f"https://web.archive.org/web/{wayback_ts}im_/{url}"

    time.sleep(0.5)  # polite delay to avoid rate-limiting
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "blancopop-recovery/1.0"})
        with urllib.request.urlopen(req, timeout=30) as r:
            image_data = r.read()
            content_type = r.headers.get("Content-Type", "image/jpeg").split(";")[0]
    except Exception as e:
        print(f"  Image download failed {url}: {e}")
        return None

    ext = mimetypes.guess_extension(content_type) or ".jpg"
    filename = url.split("/")[-1].split("?")[0] or f"image{ext}"
    if not Path(filename).suffix:
        filename += ext

    # Multipart upload
    boundary = "----PayloadBoundary"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{filename}"\r\n'
        f"Content-Type: {content_type}\r\n\r\n"
    ).encode() + image_data + f"\r\n--{boundary}\r\n".encode()
    if alt:
        body += (
            f'Content-Disposition: form-data; name="alt"\r\n\r\n{alt}\r\n'
            f"--{boundary}--\r\n"
        ).encode()
    else:
        body += f"--{boundary}--\r\n".encode()

    req = urllib.request.Request(f"{API}/media", data=body, method="POST")
    req.add_header("Content-Type", f"multipart/form-data; boundary={boundary}")
    req.add_header("Authorization", f"Bearer {token}")
    try:
        with urllib.request.urlopen(req) as r:
            result = json.loads(r.read())
            return result.get("doc", {}).get("id")
    except urllib.error.HTTPError as e:
        print(f"  Media upload failed: {e.code} {e.read().decode()[:200]}")
        return None


# ── Main ─────────────────────────────────────────────────────────────────────

def main():
    output = Path("output/blancopop.jsonl")
    if not output.exists():
        sys.exit("Run the spider first: uv run scrapy crawl blancopop")

    items = [json.loads(line) for line in output.read_text().split('\n') if line.strip()]
    print(f"Loaded {len(items)} scraped items")

    # 1. Login
    res = api("POST", "/users/login", {"email": EMAIL, "password": PASSWORD})
    if not res or "token" not in res:
        sys.exit(f"Login failed: {res}")
    token = res["token"]
    print("Logged in")

    # 2. Seed sections (taxonomy)
    SECTIONS = ["moda", "arte", "diseño", "tips", "entretenimiento", "música", "diversión", "bienestar"]
    section_ids: dict[str, str] = {}
    for name in SECTIONS:
        slug = name.lower().replace("ñ", "n").replace("ú", "u").replace("é", "e")
        res = api("POST", "/sections", {"name": name, "slug": slug}, token)
        if res and res.get("doc"):
            section_ids[name] = res["doc"]["id"]
            section_ids[slug] = res["doc"]["id"]
            print(f"  Section: {name}")

    # 3. Import items by type
    posts = [i for i in items if i["type"] == "post"]
    galleries = [i for i in items if i["type"] == "gallery"]
    pages = [i for i in items if i["type"] in ("page",) and i["slug"] not in ("seccion",)]

    print(f"\nImporting {len(posts)} posts, {len(galleries)} galleries, {len(pages)} pages")

    for item in posts:
        print(f"\nPost: {item['title'] or item['slug']}")
        featured_id = None
        if item.get("images"):
            first = item["images"][0]
            featured_id = upload_image(first["url"], first.get("alt", ""), token)

        gallery_ids = []
        for img in (item.get("images") or [])[1:]:
            mid = upload_image(img["url"], img.get("alt", ""), token)
            if mid:
                gallery_ids.append({"image": mid, "caption": img.get("alt", "")})

        section_id = section_ids.get(item.get("section") or "")

        doc = {
            "title": item["title"] or item["slug"],
            "slug": item["slug"],
            "body": item.get("body_html") or "",
            "originalUrl": item["originalUrl"],
            "waybackTimestamp": item["waybackTimestamp"],
            "publishedAt": item.get("publishedAt"),
            **({"featuredImage": featured_id} if featured_id else {}),
            **({"section": section_id} if section_id else {}),
            **({"images": gallery_ids} if gallery_ids else {}),
        }
        res = api("POST", "/posts", doc, token)
        if res and res.get("doc"):
            print(f"  ✓ {res['doc']['id']}")

    for item in galleries:
        print(f"\nGallery: {item['title'] or item['slug']}")
        gallery_imgs = []
        for img in (item.get("gallery_images") or item.get("images") or []):
            mid = upload_image(img["url"], img.get("alt", ""), token)
            if mid:
                gallery_imgs.append({"image": mid, "caption": img.get("alt", "")})

        doc = {
            "title": item["title"] or item["slug"],
            "slug": item["slug"],
            "originalUrl": item["originalUrl"],
            "waybackTimestamp": item["waybackTimestamp"],
            **({"images": gallery_imgs} if gallery_imgs else {}),
        }
        res = api("POST", "/galleries", doc, token)
        if res and res.get("doc"):
            print(f"  ✓ {res['doc']['id']}")

    for item in pages:
        print(f"\nPage: {item['title'] or item['slug']}")
        doc = {
            "title": item["title"] or item["slug"],
            "slug": item["slug"],
            "body": item.get("body_html") or "",
            "originalUrl": item["originalUrl"],
        }
        res = api("POST", "/pages", doc, token)
        if res and res.get("doc"):
            print(f"  ✓ {res['doc']['id']}")

    print("\nDone.")


if __name__ == "__main__":
    main()
