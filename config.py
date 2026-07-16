"""
config.py
Konfigurasi umum untuk aplikasi web scraping.
"""

import os

# Batas minimal & maksimal record per website (sesuai ketentuan tugas)
TARGET_MIN = 30
TARGET_MAX = 50

# Folder output CSV
OUTPUT_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "output")

# File log
LOG_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "scraping.log")

# Jeda antar-request (detik) agar tidak membebani server / terindikasi bot
REQUEST_DELAY_RANGE = (0.5, 1.5)

# Timeout & retry default
REQUEST_TIMEOUT = 15
MAX_RETRIES = 3