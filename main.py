"""
main.py
Entry point aplikasi. Menjalankan 10 scraper secara berurutan, membersihkan
datanya, menyimpan ke CSV terpisah per website, lalu menampilkan ringkasan.

Jalankan dengan:
    python main.py
"""

import os
import sys
import time

from config import OUTPUT_DIR, TARGET_MIN, TARGET_MAX
from utils import setup_logger, clean_records, save_to_csv
from scrapers import ALL_SCRAPERS


def widen_console():
    """Lebarkan jendela Command Prompt di Windows agar tabel ringkasan tidak terpotong."""
    if sys.platform.startswith("win"):
        try:
            os.system("mode con cols=150 lines=50")
        except Exception:
            pass


def truncate(text, width):
    text = str(text)
    if len(text) <= width:
        return text
    return text[: width - 3] + "..."


def print_summary_table(summary_rows):
    headers = ["No", "Website", "Deskripsi", "Record", "Status", "Waktu(s)", "File CSV"]
    widths = [3, 24, 30, 8, 10, 9, 26]

    def fmt_row(cols):
        return " | ".join(truncate(c, w).ljust(w) for c, w in zip(cols, widths))

    total_width = sum(widths) + 3 * (len(widths) - 1)

    print("\n" + "=" * total_width)
    print("RINGKASAN HASIL SCRAPING".center(total_width))
    print("=" * total_width)
    print(fmt_row(headers))
    print("-" * total_width)
    for row in summary_rows:
        print(fmt_row(row))
    print("=" * total_width)

    total = sum(r[3] for r in summary_rows if isinstance(r[3], int))
    success = sum(1 for r in summary_rows if r[4] == "SUKSES")
    print(f"Total website diproses          : {len(summary_rows)}")
    print(f"Website sukses (>= {TARGET_MIN} record atau seluruh data) : {success}/{len(summary_rows)}")
    print(f"Total seluruh record tersimpan   : {total}")
    print(f"File CSV tersimpan di folder     : {OUTPUT_DIR}")
    print("=" * total_width + "\n")


def main():
    widen_console()
    logger = setup_logger()
    os.makedirs(OUTPUT_DIR, exist_ok=True)

    summary_rows = []

    for idx, scraper_cls in enumerate(ALL_SCRAPERS, start=1):
        scraper = scraper_cls()
        start = time.time()

        try:
            raw_records = scraper.run()
        except Exception as e:
            logger.error(f"[{scraper.NAME}] Kegagalan tidak terduga: {e}")
            raw_records = []

        cleaned_records, note = clean_records(raw_records, TARGET_MIN, TARGET_MAX)
        logger.info(f"[{scraper.NAME}] {note}")

        csv_path = os.path.join(OUTPUT_DIR, f"{scraper.NAME}.csv")
        saved_count = save_to_csv(cleaned_records, csv_path)

        elapsed = round(time.time() - start, 2)

        if saved_count == 0:
            status = "GAGAL"
        elif saved_count < TARGET_MIN:
            status = "SEBAGIAN"
        else:
            status = "SUKSES"

        summary_rows.append(
            [idx, scraper.NAME, scraper.DESCRIPTION, saved_count, status, elapsed, os.path.basename(csv_path)]
        )

    print_summary_table(summary_rows)

    # simpan ringkasan juga sebagai CSV
    summary_records = [
        {
            "no": r[0],
            "website": r[1],
            "deskripsi": r[2],
            "jumlah_record": r[3],
            "status": r[4],
            "waktu_detik": r[5],
            "file_csv": r[6],
        }
        for r in summary_rows
    ]
    save_to_csv(summary_records, os.path.join(OUTPUT_DIR, "_ringkasan.csv"))


if __name__ == "__main__":
    sys.exit(main())