"""
scrapers.py
Implementasi 10 scraper untuk 10 website dengan struktur berbeda-beda.

Teknik yang dipakai disesuaikan dengan karakteristik masing-masing situs:
- Requests + BeautifulSoup untuk halaman statis (mayoritas situs)
- Selenium untuk halaman yang kontennya dirender JavaScript
- pandas.read_html sebagai teknik tambahan untuk tabel Wikipedia (lebih tahan
  terhadap perubahan class/id HTML karena membaca struktur <table> langsung)
- Parsing JSON-LD (structured data) untuk IMDb, karena selector CSS di IMDb
  sering berubah tapi data terstruktur (schema.org) relatif stabil
"""

import json
import time
import random
import logging

from bs4 import BeautifulSoup

from base_scraper import BaseScraper, SeleniumBaseScraper

logger = logging.getLogger("scraper")


# ------------------------------------------------------------------------- #
# 1. quotes.toscrape.com - kutipan & penulis (statis, berpaginasi)
# ------------------------------------------------------------------------- #
class QuotesToScrapeScraper(BaseScraper):
    NAME = "quotes_toscrape"
    BASE_URL = "http://quotes.toscrape.com/page/{}/"
    DESCRIPTION = "Kutipan (quotes), penulis, dan tag"

    def scrape(self):
        records = []
        page = 1
        while len(records) < self.TARGET_MAX and page <= 10:
            html = self.fetch(self.BASE_URL.format(page))
            if not html:
                break
            soup = BeautifulSoup(html, "lxml")
            quotes = soup.select("div.quote")
            if not quotes:
                break
            for q in quotes:
                text = self.safe_extract(lambda q=q: q.select_one("span.text").get_text(strip=True))
                author = self.safe_extract(lambda q=q: q.select_one("small.author").get_text(strip=True))
                tags = self.safe_extract(
                    lambda q=q: ", ".join(t.get_text(strip=True) for t in q.select("div.tags a.tag")),
                    default="",
                )
                if text:
                    records.append({"quote": text, "author": author, "tags": tags})
            page += 1
            self.polite_sleep()
        return records


# ------------------------------------------------------------------------- #
# 2. books.toscrape.com - katalog buku (statis, berpaginasi)
# ------------------------------------------------------------------------- #
class BooksToScrapeScraper(BaseScraper):
    NAME = "books_toscrape"
    BASE_URL = "http://books.toscrape.com/catalogue/page-{}.html"
    DESCRIPTION = "Judul buku, harga, rating, dan status stok"

    RATING_MAP = {"One": 1, "Two": 2, "Three": 3, "Four": 4, "Five": 5}

    def scrape(self):
        records = []
        page = 1
        while len(records) < self.TARGET_MAX and page <= 10:
            html = self.fetch(self.BASE_URL.format(page))
            if not html:
                break
            soup = BeautifulSoup(html, "lxml")
            books = soup.select("article.product_pod")
            if not books:
                break
            for b in books:
                title = self.safe_extract(lambda b=b: b.select_one("h3 a")["title"])
                price = self.safe_extract(lambda b=b: b.select_one("p.price_color").get_text(strip=True))
                availability = self.safe_extract(
                    lambda b=b: b.select_one("p.instock.availability").get_text(strip=True)
                )
                rating_class = self.safe_extract(
                    lambda b=b: [c for c in b.select_one("p.star-rating")["class"] if c != "star-rating"][0]
                )
                rating = self.RATING_MAP.get(rating_class, None)
                if title:
                    records.append(
                        {"title": title, "price": price, "rating": rating, "availability": availability}
                    )
            page += 1
            self.polite_sleep()
        return records


# ------------------------------------------------------------------------- #
# 3. scrapethissite.com/pages/simple - daftar negara (statis, satu halaman)
# ------------------------------------------------------------------------- #
class ScrapeThisSiteCountriesScraper(BaseScraper):
    NAME = "scrapethissite_countries"
    BASE_URL = "https://www.scrapethissite.com/pages/simple/"
    DESCRIPTION = "Nama negara, ibu kota, populasi, dan luas wilayah"

    def scrape(self):
        html = self.fetch(self.BASE_URL)
        if not html:
            return []
        soup = BeautifulSoup(html, "lxml")
        records = []
        for c in soup.select("div.country")[: self.TARGET_MAX]:
            name = self.safe_extract(lambda c=c: c.select_one("h3.country-name").get_text(strip=True))
            capital = self.safe_extract(lambda c=c: c.select_one("span.country-capital").get_text(strip=True))
            population = self.safe_extract(
                lambda c=c: c.select_one("span.country-population").get_text(strip=True)
            )
            area = self.safe_extract(lambda c=c: c.select_one("span.country-area").get_text(strip=True))
            if name:
                records.append(
                    {"country": name, "capital": capital, "population": population, "area_km2": area}
                )
        return records


# ------------------------------------------------------------------------- #
# 4. scrapethissite.com/pages/forms - data tim hoki (statis, tabel berpaginasi)
# ------------------------------------------------------------------------- #
class ScrapeThisSiteHockeyScraper(BaseScraper):
    NAME = "scrapethissite_hockey"
    BASE_URL = "https://www.scrapethissite.com/pages/forms/"
    DESCRIPTION = "Statistik tim hoki per tahun"

    def scrape(self):
        records = []
        page = 1
        while len(records) < self.TARGET_MAX and page <= 5:
            html = self.fetch(self.BASE_URL, params={"page_num": page})
            if not html:
                break
            soup = BeautifulSoup(html, "lxml")
            # Struktur terbaru: tabel dibungkus <section id="hockey">, dan
            # baris <tr> merupakan anak LANGSUNG dari <table> (tanpa <tbody>).
            rows = soup.select("section#hockey table.table tr.team")
            if not rows:
                # fallback jika struktur berubah lagi di kemudian hari
                rows = soup.select("table.table tr.team")
            if not rows:
                break
            for r in rows:
                name = self.safe_extract(lambda r=r: r.select_one("td.name").get_text(strip=True))
                year = self.safe_extract(lambda r=r: r.select_one("td.year").get_text(strip=True))
                wins = self.safe_extract(lambda r=r: r.select_one("td.wins").get_text(strip=True))
                losses = self.safe_extract(lambda r=r: r.select_one("td.losses").get_text(strip=True))
                win_pct = self.safe_extract(lambda r=r: r.select_one("td.pct").get_text(strip=True))
                if name:
                    records.append(
                        {"team": name, "year": year, "wins": wins, "losses": losses, "win_pct": win_pct}
                    )
            page += 1
            self.polite_sleep()
        return records


# ------------------------------------------------------------------------- #
# 5. news.ycombinator.com - Hacker News (statis, berpaginasi)
# ------------------------------------------------------------------------- #
class HackerNewsScraper(BaseScraper):
    NAME = "hackernews"
    BASE_URL = "https://news.ycombinator.com/news"
    DESCRIPTION = "Judul berita, poin, dan jumlah komentar dari Hacker News"

    def scrape(self):
        records = []
        page = 1
        while len(records) < self.TARGET_MAX and page <= 5:
            html = self.fetch(self.BASE_URL, params={"p": page})
            if not html:
                break
            soup = BeautifulSoup(html, "lxml")
            title_rows = soup.select("tr.athing")
            if not title_rows:
                break
            for row in title_rows:
                title_el = self.safe_extract(lambda row=row: row.select_one("span.titleline a"))
                title = title_el.get_text(strip=True) if title_el else None
                url = title_el["href"] if title_el else None

                subtext = row.find_next_sibling("tr")
                score = None
                comments = None
                author = None
                if subtext:
                    score_el = subtext.select_one("span.score")
                    score = score_el.get_text(strip=True) if score_el else None
                    author_el = subtext.select_one("a.hnuser")
                    author = author_el.get_text(strip=True) if author_el else None
                    sub_links = subtext.select("a")
                    if sub_links:
                        last_link_text = sub_links[-1].get_text(strip=True)
                        if "comment" in last_link_text:
                            comments = last_link_text

                if title:
                    records.append(
                        {"title": title, "url": url, "score": score, "author": author, "comments": comments}
                    )
            page += 1
            self.polite_sleep()
        return records


# ------------------------------------------------------------------------- #
# 6. Wikipedia - daftar negara berdasarkan populasi (tabel statis)
# ------------------------------------------------------------------------- #
class WikipediaPopulationScraper(BaseScraper):
    NAME = "wikipedia_population"
    BASE_URL = "https://en.wikipedia.org/wiki/List_of_countries_and_dependencies_by_population"
    DESCRIPTION = "Daftar negara berdasarkan jumlah populasi"

    def scrape(self):
        import pandas as pd
        from io import StringIO

        html = self.fetch(self.BASE_URL)
        if not html:
            return []
        try:
            # pandas.read_html membaca struktur <table> langsung sehingga
            # lebih tahan terhadap perubahan nama class/id dibanding CSS selector manual
            tables = pd.read_html(StringIO(html))
        except ValueError as e:
            logger.warning(f"[{self.NAME}] Tidak menemukan tabel: {e}")
            return []

        target_df = None
        for t in tables:
            cols = [str(c).lower() for c in t.columns]
            if any("country" in c or "location" in c for c in cols) and any(
                "population" in c for c in cols
            ):
                target_df = t
                break
        if target_df is None:
            return []

        target_df = target_df.iloc[: self.TARGET_MAX]
        target_df.columns = [str(c) for c in target_df.columns]
        return target_df.to_dict("records")


# ------------------------------------------------------------------------- #
# 7. GitHub Trending - repository trending harian (statis)
# ------------------------------------------------------------------------- #
class GithubTrendingScraper(BaseScraper):
    NAME = "github_trending"
    BASE_URL = "https://github.com/trending"
    DESCRIPTION = "Repository yang sedang trending di GitHub"

    def scrape(self):
        html = self.fetch(self.BASE_URL)
        if not html:
            return []
        soup = BeautifulSoup(html, "lxml")
        records = []
        for repo in soup.select("article.Box-row")[: self.TARGET_MAX]:
            name = self.safe_extract(
                lambda repo=repo: " ".join(repo.select_one("h2 a").get_text(strip=True).split())
            )
            description = self.safe_extract(
                lambda repo=repo: repo.select_one("p").get_text(strip=True) if repo.select_one("p") else None
            )
            language = self.safe_extract(
                lambda repo=repo: repo.select_one("span[itemprop='programmingLanguage']").get_text(strip=True)
            )
            stars = self.safe_extract(
                lambda repo=repo: repo.select_one("a.Link--muted[href*='stargazers']").get_text(strip=True)
            )
            if name:
                records.append(
                    {"repository": name, "description": description, "language": language, "stars": stars}
                )
        return records


# ------------------------------------------------------------------------- #
# 8. old.reddit.com/r/Python - daftar postingan (statis)
# ------------------------------------------------------------------------- #
class RedditPythonScraper(BaseScraper):
    NAME = "reddit_python"
    BASE_URL = "https://old.reddit.com/r/Python/"
    DESCRIPTION = "Postingan terbaru dari subreddit r/Python"

    def scrape(self):
        records = []
        url = self.BASE_URL
        pages_fetched = 0
        while len(records) < self.TARGET_MAX and url and pages_fetched < 4:
            html = self.fetch(url)
            if not html:
                break
            soup = BeautifulSoup(html, "lxml")
            posts = soup.select("div.thing")
            if not posts:
                break
            for p in posts:
                title = self.safe_extract(lambda p=p: p.select_one("a.title").get_text(strip=True))
                author = self.safe_extract(lambda p=p: p.select_one("a.author").get_text(strip=True))
                score = self.safe_extract(
                    lambda p=p: p.select_one("div.score.unvoted").get_text(strip=True)
                    if p.select_one("div.score.unvoted")
                    else p.get("data-score")
                )
                comments = self.safe_extract(lambda p=p: p.select_one("a.comments").get_text(strip=True))
                if title:
                    records.append({"title": title, "author": author, "score": score, "comments": comments})
            next_link = soup.select_one("span.next-button a")
            url = next_link["href"] if next_link else None
            pages_fetched += 1
            self.polite_sleep()
        return records


# ------------------------------------------------------------------------- #
# 9. quotes.toscrape.com/js - versi JS-rendered (Selenium)
# ------------------------------------------------------------------------- #
class QuotesToScrapeJSScraper(SeleniumBaseScraper):
    NAME = "quotes_toscrape_js"
    BASE_URL = "http://quotes.toscrape.com/js/page/{}/"
    DESCRIPTION = "Versi quotes.toscrape.com yang kontennya dirender lewat JavaScript"

    def scrape(self):
        records = []
        page = 1
        while len(records) < self.TARGET_MAX and page <= 10:
            html = self.fetch_dynamic(self.BASE_URL.format(page), wait_selector="div.quote")
            if not html:
                break
            soup = BeautifulSoup(html, "lxml")
            quotes = soup.select("div.quote")
            if not quotes:
                break
            for q in quotes:
                text = self.safe_extract(lambda q=q: q.select_one("span.text").get_text(strip=True))
                author = self.safe_extract(lambda q=q: q.select_one("small.author").get_text(strip=True))
                tags = self.safe_extract(
                    lambda q=q: ", ".join(t.get_text(strip=True) for t in q.select("div.tags a.tag")),
                    default="",
                )
                if text:
                    records.append({"quote": text, "author": author, "tags": tags})
            page += 1
            time.sleep(random.uniform(0.5, 1.0))
        return records


# ------------------------------------------------------------------------- #
# 10. webscraper.io - katalog produk elektronik (statis)
#
# CATATAN: target awal tugas ini sempat memakai IMDb (imdb.com/chart/top),
# tetapi IMDb menerapkan proteksi anti-bot (mengembalikan HTTP 202 dengan
# body kosong untuk request non-browser) sehingga tidak bisa diambil dengan
# Requests biasa. Situs ini diganti dengan webscraper.io, situs resmi yang
# memang disediakan untuk latihan scraping sehingga strukturnya stabil.
# ------------------------------------------------------------------------- #
# ------------------------------------------------------------------------- #
# 10. webscraper.io - katalog produk elektronik (statis)
#
# CATATAN: target awal tugas ini sempat memakai IMDb (imdb.com/chart/top),
# tetapi IMDb menerapkan proteksi anti-bot (mengembalikan HTTP 202 dengan
# body kosong untuk request non-browser) sehingga tidak bisa diambil dengan
# Requests biasa. Situs ini diganti dengan webscraper.io, situs resmi yang
# memang disediakan untuk latihan scraping sehingga strukturnya stabil.
#
# Halaman "allinone" di situs ini memuat sebagian produk lewat tombol
# "Load more" (JavaScript), sehingga hanya 3 produk pertama yang muncul di
# HTML statis. Untuk itu dipakai versi kategori statis (/static/...) yang
# menampilkan semua produk langsung di HTML tanpa perlu interaksi JS.
# ------------------------------------------------------------------------- #
class WebScraperIOEcommerceScraper(BaseScraper):
    NAME = "webscraperio_ecommerce"
    BASE_URL = "https://webscraper.io/test-sites/e-commerce/static/computers/laptops"
    DESCRIPTION = "Katalog produk elektronik (laptop, tablet, ponsel)"

    CATEGORY_URLS = [
        "https://webscraper.io/test-sites/e-commerce/static/computers/laptops",
        "https://webscraper.io/test-sites/e-commerce/static/computers/tablets",
        "https://webscraper.io/test-sites/e-commerce/static/phones/touch",
    ]

    def _parse_products(self, soup):
        found = []
        # coba beberapa kemungkinan container, karena tema situs latihan ini
        # beberapa kali berubah antara versi "thumbnail" dan "card"
        candidates = ["div.thumbnail", "div.product-wrapper", "div.card"]
        products = []
        for sel in candidates:
            products = soup.select(sel)
            if products:
                break

        for p in products:
            title_el = self.safe_extract(lambda p=p: p.select_one("a.title"))
            title = None
            if title_el:
                # coba atribut title dulu, kalau kosong/tidak ada -> fallback ke teks tampilan
                title = title_el.get("title") or title_el.get_text(strip=True)
            price = self.safe_extract(
                lambda p=p: (p.select_one("h4.price") or p.select_one(".price")).get_text(strip=True)
            )
            description = self.safe_extract(
                lambda p=p: (p.select_one("p.description") or p.select_one(".description")).get_text(
                    strip=True
                )
            )
            rating_stars = self.safe_extract(
                lambda p=p: len(p.select("span.glyphicon-star")), default=0
            )
            if title:
                found.append(
                    {"product": title, "price": price, "description": description, "rating_stars": rating_stars}
                )
        return found

    def scrape(self):
        records = []
        for url in self.CATEGORY_URLS:
            if len(records) >= self.TARGET_MAX:
                break
            page = 1
            # setiap kategori dipaginasi lewat parameter ?page=N
            while len(records) < self.TARGET_MAX and page <= 6:
                page_url = f"{url}?page={page}"
                html = self.fetch(page_url)
                if not html:
                    break
                soup = BeautifulSoup(html, "lxml")
                parsed = self._parse_products(soup)
                if not parsed:
                    # halaman kosong -> sudah mencapai halaman terakhir kategori ini
                    break
                records.extend(parsed)
                page += 1
                self.polite_sleep()
        return records


# Daftar seluruh scraper yang akan dijalankan oleh main.py
ALL_SCRAPERS = [
    QuotesToScrapeScraper,
    BooksToScrapeScraper,
    ScrapeThisSiteCountriesScraper,
    ScrapeThisSiteHockeyScraper,
    HackerNewsScraper,
    WikipediaPopulationScraper,
    GithubTrendingScraper,
    RedditPythonScraper,
    QuotesToScrapeJSScraper,
    WebScraperIOEcommerceScraper,
]