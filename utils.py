"""
utils.py
Utilitas untuk data cleaning, penyimpanan CSV, dan konfigurasi logging.
"""

import os
import re
import csv
import logging

import pandas as pd

from config import TARGET_MIN, TARGET_MAX, LOG_FILE


def setup_logger():
    logger = logging.getLogger("scraper")
    logger.setLevel(logging.DEBUG)
    logger.handlers.clear()

    fmt = logging.Formatter("%(asctime)s | %(levelname)-8s | %(message)s", "%H:%M:%S")

    console = logging.StreamHandler()
    console.setLevel(logging.INFO)
    console.setFormatter(fmt)

    file_handler = logging.FileHandler(LOG_FILE, mode="w", encoding="utf-8")
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(fmt)

    logger.addHandler(console)
    logger.addHandler(file_handler)
    return logger


def clean_text(value):
    """Bersihkan whitespace berlebih, non-breaking space, dan string kosong -> None."""
    if value is None:
        return None
    text = str(value)
    text = text.replace("\xa0", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text if text else None


def clean_records(records, target_min=TARGET_MIN, target_max=TARGET_MAX):
    """
    Proses data cleaning:
    - normalisasi whitespace pada seluruh kolom teks
    - hapus baris yang seluruh isinya kosong
    - hapus duplikat
    - batasi jumlah record sesuai target_max
    Mengembalikan (records_bersih, catatan_ringkas)
    """
    if not records:
        return [], "Tidak ada data mentah untuk dibersihkan."

    df = pd.DataFrame(records)

    # normalisasi teks di semua kolom bertipe object
    for col in df.columns:
        if df[col].dtype == object:
            df[col] = df[col].apply(clean_text)

    before = len(df)
    df = df.dropna(how="all")
    df = df.drop_duplicates()
    df = df.reset_index(drop=True)
    after_dedup = len(df)

    note = f"{before} record mentah -> {after_dedup} setelah cleaning/dedup"

    if len(df) > target_max:
        df = df.iloc[:target_max]
        note += f" -> dipotong ke {target_max} (batas maksimal)"

    if len(df) < target_min:
        note += f" | PERINGATAN: hanya {len(df)} record, di bawah target minimal {target_min}"

    return df.to_dict("records"), note


def save_to_csv(records, filepath):
    """Simpan list of dict ke file CSV. Mengembalikan jumlah baris yang tersimpan."""
    os.makedirs(os.path.dirname(filepath), exist_ok=True)

    if not records:
        # tetap buat file kosong agar tercatat sebagai output, sesuai permintaan tugas
        with open(filepath, "w", encoding="utf-8-sig") as f:
            f.write("")
        return 0

    fieldnames = list(records[0].keys())
    with open(filepath, "w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(records)
    return len(records)