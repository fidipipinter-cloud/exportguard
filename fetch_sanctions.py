"""Download the OpenSanctions "sanctions" collection (targets.simple.csv) into data/.

No API key needed. Run it again whenever you want fresh lists:

    .venv/bin/python fetch_sanctions.py          # shows the size and asks first
    .venv/bin/python fetch_sanctions.py --yes    # no question

Data: OpenSanctions (https://www.opensanctions.org), licensed CC BY-NC 4.0 (non-commercial use).
"""
import os
import sys
from email.utils import parsedate_to_datetime
from pathlib import Path

import requests

URL = "https://data.opensanctions.org/datasets/latest/sanctions/targets.simple.csv"
TARGET = Path(__file__).parent / "data" / "targets.simple.csv"
NEEDED_COLUMNS = {"id", "schema", "name", "aliases", "dataset"}


def main():
    with requests.get(URL, stream=True, timeout=60, headers={"Accept-Encoding": "identity"}) as r:
        r.raise_for_status()
        size = int(r.headers.get("content-length", 0))
        published = r.headers.get("last-modified")
        print(f"OpenSanctions sanctions list: {size / 1e6:.0f} MB, published {published or 'unknown'}")
        if "--yes" not in sys.argv and input("Download it? [y/N] ").strip().lower() != "y":
            print("Cancelled, nothing changed.")
            return

        # Write to a temporary file so a failed download never replaces a good list
        part = TARGET.with_suffix(".part")
        try:
            done = 0
            with part.open("wb") as f:
                for chunk in r.iter_content(1024 * 1024):
                    f.write(chunk)
                    done += len(chunk)
                    print(f"\r{done / 1e6:.0f} MB", end="", flush=True)
            print()
            if size and done != size:
                sys.exit(f"Download incomplete ({done} of {size} bytes). Existing data kept.")
            with part.open(encoding="utf-8") as f:
                header = {c.strip('"') for c in f.readline().strip().split(",")}
            if not NEEDED_COLUMNS <= header:
                sys.exit(f"Unexpected file layout, missing {NEEDED_COLUMNS - header}. Existing data kept.")
            if published:  # the app shows this as the date of the data
                stamp = parsedate_to_datetime(published).timestamp()
                os.utime(part, (stamp, stamp))
            part.replace(TARGET)
        finally:
            part.unlink(missing_ok=True)
    print(f"Saved to {TARGET}")


if __name__ == "__main__":
    main()
