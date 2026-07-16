"""
base_scraper.py
Kelas dasar untuk seluruh scraper.

- BaseScraper       : untuk halaman statis (Requests + BeautifulSoup)
- SeleniumBaseScraper: untuk halaman yang kontennya dirender JavaScript (Selenium)

Kedua kelas menyediakan:
- retry & timeout otomatis
- rotasi User-Agent sederhana
- safe_extract() untuk menangani perubahan struktur HTML tanpa membuat
  seluruh proses scraping berhenti (elemen yang tidak ditemukan -> None)
- logging terpusat
"""

import time
import random
import logging
from abc import ABC, abstractmethod

import requests
from requests.adapters import HTTPAdapter
try:
    from urllib3.util.retry import Retry
except ImportError:  # fallback untuk versi urllib3 lama
    from requests.packages.urllib3.util.retry import Retry

from config import TARGET_MIN, TARGET_MAX, REQUEST_TIMEOUT, MAX_RETRIES, REQUEST_DELAY_RANGE

logger = logging.getLogger("scraper")

USER_AGENTS = [
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 "
    "(KHTML, like Gecko) Version/17.4 Safari/605.1.15",
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36",
]


class BaseScraper(ABC):
    """Kelas dasar untuk scraper berbasis HTML statis."""

    NAME = "base_scraper"
    BASE_URL = ""
    DESCRIPTION = ""
    TARGET_MIN = TARGET_MIN
    TARGET_MAX = TARGET_MAX

    def __init__(self):
        self.session = self._build_session()
        self.raw_records = []
        self.errors = []

    # ------------------------------------------------------------------ #
    # Infrastruktur request
    # ------------------------------------------------------------------ #
    def _build_session(self):
        session = requests.Session()
        retry = Retry(
            total=MAX_RETRIES,
            backoff_factor=1.5,
            status_forcelist=[403, 429, 500, 502, 503, 504],
            allowed_methods=frozenset(["GET"]),
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("http://", adapter)
        session.mount("https://", adapter)
        return session

    def _headers(self):
        return {
            "User-Agent": random.choice(USER_AGENTS),
            "Accept-Language": "en-US,en;q=0.9,id;q=0.8",
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Referer": "https://www.google.com/",
            "Connection": "keep-alive",
        }

    def fetch(self, url, params=None):
        """Ambil HTML dari url. Mengembalikan None jika gagal (sudah di-retry)."""
        try:
            resp = self.session.get(
                url, headers=self._headers(), params=params, timeout=REQUEST_TIMEOUT
            )
            resp.raise_for_status()
            return resp.text
        except requests.RequestException as e:
            msg = f"[{self.NAME}] Gagal mengambil {url}: {e}"
            logger.warning(msg)
            self.errors.append(msg)
            return None

    def polite_sleep(self):
        time.sleep(random.uniform(*REQUEST_DELAY_RANGE))

    # ------------------------------------------------------------------ #
    # Penanganan perubahan struktur halaman
    # ------------------------------------------------------------------ #
    def safe_extract(self, func, default=None):
        """
        Bungkus ekstraksi satu field dengan try/except.
        Jika struktur HTML berubah / elemen tidak ada, kembalikan `default`
        alih-alih menghentikan seluruh proses scraping.
        """
        try:
            value = func()
            return value if value not in ("", None) else default
        except (AttributeError, IndexError, TypeError, KeyError) as e:
            logger.debug(f"[{self.NAME}] Elemen tidak ditemukan / struktur berubah: {e}")
            return default

    # ------------------------------------------------------------------ #
    # Kontrak yang wajib diimplementasikan tiap scraper turunan
    # ------------------------------------------------------------------ #
    @abstractmethod
    def scrape(self):
        """Harus mengembalikan list of dict (data mentah hasil scraping)."""
        raise NotImplementedError

    def run(self):
        logger.info(f"=== Mulai scraping: {self.NAME} ({self.BASE_URL}) ===")
        start = time.time()
        try:
            self.raw_records = self.scrape() or []
        except Exception as e:
            logger.error(f"[{self.NAME}] Scraping gagal total: {e}")
            self.errors.append(str(e))
            self.raw_records = []
        elapsed = time.time() - start
        logger.info(
            f"[{self.NAME}] Selesai dalam {elapsed:.2f}s, "
            f"{len(self.raw_records)} record mentah, {len(self.errors)} error tercatat"
        )
        return self.raw_records


class SeleniumBaseScraper(BaseScraper):
    """
    Kelas dasar untuk situs yang kontennya dirender dengan JavaScript
    dan tidak bisa diambil langsung lewat Requests biasa.
    """

    def _build_driver(self):
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.chrome.service import Service
        from webdriver_manager.chrome import ChromeDriverManager

        options = Options()
        options.add_argument("--headless=new")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument(f"user-agent={random.choice(USER_AGENTS)}")
        service = Service(ChromeDriverManager().install())
        return webdriver.Chrome(service=service, options=options)

    def fetch_dynamic(self, url, wait_selector=None, wait_time=15):
        """Buka halaman dengan Selenium, tunggu elemen tertentu muncul, lalu ambil page_source."""
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC

        driver = None
        try:
            driver = self._build_driver()
            driver.get(url)
            if wait_selector:
                WebDriverWait(driver, wait_time).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, wait_selector))
                )
            else:
                time.sleep(3)
            return driver.page_source
        except Exception as e:
            msg = f"[{self.NAME}] Selenium gagal memuat {url}: {e}"
            logger.warning(msg)
            self.errors.append(msg)
            return None
        finally:
            if driver is not None:
                driver.quit()