"""
Scrapes blancopop.com content from the Wayback Machine.

Strategy:
1. Query CDX API for ALL archived URLs under blancopop.com (no collapse)
2. For each unique article URL, pick the snapshot closest to Aug 2015
3. Scrape content and classify as: post, gallery, section, page
"""
import json
import re
import urllib.parse
from datetime import datetime

import scrapy


WAYBACK_BASE = "https://web.archive.org/web"
SITE = "blancopop.com"
TARGET_TS = "20150801"

# Full CDX — all 200 HTML pages, no collapse so we get every URL
CDX_URL = (
    "https://web.archive.org/cdx/search/cdx"
    f"?url={SITE}/*"
    "&output=json"
    "&fl=timestamp,original"
    "&filter=statuscode:200"
    "&filter=mimetype:text/html"
    "&from=20110101"
    "&to=20160101"
    "&limit=2000"
)

SKIP_PREFIXES = (
    "sites/", "misc/", "modules/", "node/add", "user/", "admin/",
    "jcarousel/", "views/ajax", "calendar/", "newsletters",
    "suscripcion", "player.html",
)
STATIC_SLUGS = {"staff", "contacto", "aviso-de-privacidad", "aviso-legal",
                "carta-editorial", "politicas-de-privacidad"}


def wayback_url(original: str, ts: str) -> str:
    return f"{WAYBACK_BASE}/{ts}/{original}"


def classify_url(path: str) -> str:
    if path.startswith("categorias-de-contenido/"):
        return "post"
    if path.startswith("galeriasview/"):
        return "gallery"
    if path.startswith("seccion/"):
        return "section"
    return "page"


def clean_text(s: str) -> str:
    return re.sub(r"\s+", " ", s or "").strip()


def best_snapshot(timestamps: list[str]) -> str:
    """Pick the snapshot timestamp closest to TARGET_TS (20150801)."""
    return min(timestamps, key=lambda ts: abs(int(ts[:8]) - int(TARGET_TS)))


class BlancopopSpider(scrapy.Spider):
    name = "blancopop"
    start_urls = [CDX_URL]

    def parse(self, response):
        rows = json.loads(response.text)
        header, rows = rows[0], rows[1:]
        self.logger.info(f"CDX: {len(rows)} raw records")

        # Group all timestamps by normalised URL
        by_url: dict[str, list[str]] = {}
        for ts, original in rows:
            # Normalise: strip www., port, trailing slash
            norm = re.sub(r"^https?://(www\.)?", "http://", original)
            norm = re.sub(r":80/", "/", norm).rstrip("/")
            path = urllib.parse.urlparse(norm).path.lstrip("/")

            if any(path.startswith(p) for p in SKIP_PREFIXES):
                continue
            if "?" in norm or "#" in norm:
                continue

            by_url.setdefault(norm, []).append(ts)

        self.logger.info(f"Unique content URLs: {len(by_url)}")

        for norm_url, timestamps in by_url.items():
            ts = best_snapshot(timestamps)
            path = urllib.parse.urlparse(norm_url).path.lstrip("/")
            content_type = classify_url(path)
            slug = path.split("/")[-1] or "inicio"

            yield scrapy.Request(
                wayback_url(norm_url, ts),
                callback=self.parse_page,
                cb_kwargs={
                    "original_url": norm_url,
                    "ts": ts,
                    "content_type": content_type,
                    "slug": slug,
                },
                meta={"handle_httpstatus_list": [301, 302, 404]},
                dont_filter=True,
            )

    def parse_page(self, response, original_url, ts, content_type, slug):
        if response.status in (301, 302, 404):
            return

        # Skip Wayback infrastructure pages
        if "archive.org" in response.css("title::text").get("") and "Blanco" not in response.css("title::text").get(""):
            return

        item = {
            "type": content_type,
            "slug": slug,
            "originalUrl": original_url,
            "waybackUrl": response.url,
            "waybackTimestamp": ts,
            "title": self._extract_title(response),
            "subtitle": clean_text(response.css("#titnsubt h3.subtitle::text").get("")),
            "body_html": self._extract_body_html(response, content_type),
            "images": self._extract_images(response),
            "section": self._extract_section(response, original_url),
            "publishedAt": self._parse_date(response) or self._date_from_ts(ts),
        }

        if content_type == "gallery":
            item["gallery_images"] = self._extract_gallery_images(response)

        yield item

    # ── Extractors ──────────────────────────────────────────────────────────

    def _extract_title(self, response):
        h = response.css("#titnsubt h2.title::text, h2.title::text, h1.title::text, #page-title::text, h1::text").get("")
        if t := clean_text(h):
            return t
        title = response.css("title::text").get("") or ""
        return clean_text(title.split("|")[0])

    def _extract_body_html(self, response, content_type):
        if content_type == "section":
            return None
        for sel in [".node .content", "#content-area .content",
                    ".field-name-body .field-item", ".field-body .field-item"]:
            html = response.css(sel).get()
            if html and len(html) > 100:
                return html
        return None

    def _extract_images(self, response):
        imgs, seen = [], set()
        for img in response.css(".node .content img, #content-area img"):
            src = self._unwrap_wayback(img.attrib.get("src", ""))
            if not src or src in seen:
                continue
            if any(s in src for s in ("favicon", "blank.gif", "toolbar", "_static", "logo.png")):
                continue
            seen.add(src)
            imgs.append({"url": self._absolute(src), "alt": clean_text(img.attrib.get("alt", ""))})
        return imgs

    def _extract_gallery_images(self, response):
        imgs, seen = [], set()
        for img in response.css(".field-name-field-galeria img, .gallery-item img, a.thickbox img, .views-field img, img"):
            src = self._unwrap_wayback(img.attrib.get("src", ""))
            if not src or src in seen:
                continue
            if any(s in src for s in ("favicon", "blank.gif", "toolbar", "_static")):
                continue
            seen.add(src)
            parent_href = self._unwrap_wayback(img.xpath("parent::a/@href").get("") or src)
            imgs.append({
                "url": self._absolute(parent_href),
                "thumb": self._absolute(src),
                "alt": clean_text(img.attrib.get("alt", "")),
            })
            if imgs:
                break
        return imgs

    def _extract_section(self, response, original_url):
        crumb = response.css(".breadcrumb a::text").getall()
        if len(crumb) > 1:
            return clean_text(crumb[1])
        terms = response.css(".field-name-field-seccion a::text, .taxonomy-term a::text").getall()
        if terms:
            return clean_text(terms[0])
        # Infer from the section listing pages the article appeared in
        path = urllib.parse.urlparse(original_url).path.lstrip("/")
        # seccion/moda pages list articles — try to infer from content class
        node_class = response.css(".node").attrib.get("class", "")
        m = re.search(r"node-type-(\w+)", node_class)
        return m.group(1) if m else None

    def _parse_date(self, response) -> str | None:
        # Drupal date in submitted block (often commented out on blancopop)
        date_text = response.css(".date-display-single::text, .submitted .published_date::text").get("")
        if date_text:
            for fmt in ("%Y-%m-%d", "%a, %Y-%m-%d %H:%M"):
                try:
                    return datetime.strptime(date_text.strip()[:16], fmt).strftime("%Y-%m-%d")
                except ValueError:
                    pass
        return None

    def _date_from_ts(self, ts: str) -> str | None:
        try:
            return datetime.strptime(ts[:8], "%Y%m%d").strftime("%Y-%m-%d")
        except Exception:
            return None

    def _unwrap_wayback(self, url: str) -> str:
        url = re.sub(r"^https?://web\.archive\.org/web/\d+[a-z_]*/", "", url)
        url = re.sub(r"^/web/\d+[a-z_]*/", "", url)
        return url

    def _absolute(self, url: str) -> str:
        if not url:
            return url
        if url.startswith("http"):
            return url
        return f"http://blancopop.com/{url.lstrip('/')}"
