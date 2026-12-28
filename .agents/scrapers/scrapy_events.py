#!/usr/bin/env python3
"""Compact single-file Scrapy spider that saves public Rome venue calendars to raw/web_scrapy.md."""

import datetime as dt
import re
from pathlib import Path
import scrapy
from scrapy.crawler import CrawlerProcess

REPO_ROOT = Path(__file__).resolve().parents[2]
OUT_PATH = REPO_ROOT / "raw" / "web_scrapy.md"
MAX_CHARS_PER_SITE = 2400

URLS = [
    ("Trenta Formiche", "https://www.30formiche.it/"),
    ("Fanfulla 5/a", "https://www.fanfulla5a.it/"),
    ("MONK Roma", "https://www.monkroma.it/"),
    ("Largo Venue", "https://www.largovenue.com/"),
    ("Cinema Troisi", "https://cinematroisi.it/"),
    ("Forte Prenestino", "https://www.forteprenestino.net/"),
    ("Brancaleone", "https://cantierebrancaleone.com/eventi/"),
    ("Zalib", "https://www.zalib.it/"),
    ("Auditorium", "https://www.auditorium.com/it/eventi/"),
    ("Casa del Jazz", "https://www.casadeljazz.com/"),
]

NOISE_PATTERNS = (
    "cookie",
    "informativa",
    "privacy",
    "acconsenti",
    "keep the internet free",
    "loading...",
    "facebook",
    "instagram",
    "twitter",
    "youtube",
    "menu",
    "home",
    "contatti",
    "chiudi",
    "scarica l'app",
)


class RomeVenuesSpider(scrapy.Spider):
    name = "rome_venues"
    custom_settings = {
        "LOG_LEVEL": "ERROR",
        "ROBOTSTXT_OBEY": True,
        "CONCURRENT_REQUESTS": 4,
        "DOWNLOAD_TIMEOUT": 20,
        "USER_AGENT": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36",
    }

    def __init__(self, results=None, **kwargs):
        super().__init__(**kwargs)
        self.results = results if results is not None else []

    def start_requests(self):
        for label, url in URLS:
            yield scrapy.Request(
                url,
                callback=self.parse_site,
                errback=self.parse_err,
                meta={"label": label, "url": url},
            )

    def parse_site(self, response):
        label = response.meta["label"]
        url = response.meta["url"]
        xp = (
            "//main//text()[not(ancestor::script or ancestor::style or ancestor::noscript "
            "or ancestor::nav or ancestor::footer or ancestor::aside "
            "or ancestor::*[contains(@class,'cookie') or contains(@id,'cookie') or contains(@class,'menu')])]"
        )
        chunks = response.xpath(xp).getall()
        if not chunks:
            chunks = response.xpath(
                "//body//text()[not(ancestor::script or ancestor::style or ancestor::noscript "
                "or ancestor::nav or ancestor::header or ancestor::footer or ancestor::aside "
                "or ancestor::*[contains(@class,'cookie') or contains(@id,'cookie') or contains(@class,'menu')])]"
            ).getall()
        lines = []
        seen = set()
        for raw in chunks:
            line = re.sub(r"\s+", " ", raw).strip()
            low = line.lower()
            if len(line) < 4 or line in seen or any(pat in low for pat in NOISE_PATTERNS):
                continue
            seen.add(line)
            lines.append(line)
        text = "\n".join(lines)[:MAX_CHARS_PER_SITE].strip()
        self.results.append((label, url, text or "(nessun testo estratto)"))

    def parse_err(self, failure):
        req = failure.request
        self.results.append((req.meta["label"], req.meta["url"], f"(errore: {failure.value})"))


def main():
    results = []
    process = CrawlerProcess()
    process.crawl(RomeVenuesSpider, results=results)
    process.start()

    now = dt.datetime.now().strftime("%Y-%m-%d %H:%M")
    sections = [f"# Estrazione Scrapy — Siti Locali Roma ({now})\n"]
    order = {label: idx for idx, (label, _) in enumerate(URLS)}
    for label, url, body in sorted(results, key=lambda item: order.get(item[0], 999)):
        sections.append(f"## {label}\nFonte: {url}\n\n{body}\n")

    OUT_PATH.write_text("\n---\n\n".join(sections), encoding="utf-8")
    print(f"Scrapy completato: {len(results)} siti salvati in {OUT_PATH.name}")


if __name__ == "__main__":
    main()
