BOT_NAME = "blancopop_spider"
SPIDER_MODULES = ["blancopop_spider.spiders"]

# Be polite to archive.org
DOWNLOAD_DELAY = 1.5
AUTOTHROTTLE_ENABLED = True
AUTOTHROTTLE_START_DELAY = 1
AUTOTHROTTLE_MAX_DELAY = 10
AUTOTHROTTLE_TARGET_CONCURRENCY = 1.5
CONCURRENT_REQUESTS = 2
CONCURRENT_REQUESTS_PER_DOMAIN = 2

ROBOTSTXT_OBEY = False  # wayback machine doesn't restrict scrapers via robots.txt
USER_AGENT = "blancopop-recovery-bot/1.0 (site recovery; contact: drnytol@gmail.com)"

FEEDS = {
    "output/%(name)s.jsonl": {
        "format": "jsonlines",
        "encoding": "utf8",
        "overwrite": True,
    }
}

HTTPCACHE_ENABLED = True
HTTPCACHE_EXPIRATION_SECS = 86400 * 7  # cache for a week — don't re-hit archive.org
HTTPCACHE_DIR = ".scrapy_cache"

REQUEST_FINGERPRINTER_IMPLEMENTATION = "2.7"
TWISTED_REACTOR = "twisted.internet.asyncioreactor.AsyncioSelectorReactor"
FEED_EXPORT_ENCODING = "utf-8"
