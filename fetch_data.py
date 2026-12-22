"""Fetch all Inčukalns UGS data from AGSI+ and store it in data/incukalns_daily.csv.

Run daily by GitHub Actions (.github/workflows/update-data.yml), so the app can
read the data from the repository instead of waiting for the API.
The whole history is fetched every time, so AGSI's revisions are picked up too.

Usage:  AGSI_API_KEY=... python fetch_data.py
"""
import os
import sys
from datetime import date
from pathlib import Path

import pandas as pd

from agsi import COLUMNS, HISTORY_START_YEAR, fetch_range

OUT = Path(__file__).parent / "data" / "incukalns_daily.csv"
# Refuse to overwrite if the new file is much shorter than the old one
# (a sign of an incomplete API response).
MIN_SHARE_OF_OLD = 0.95


def main():
    key = os.environ.get("AGSI_API_KEY", "").strip()
    if not key:
        sys.exit("AGSI_API_KEY is not set.")

    old = pd.read_csv(OUT, dtype={"day": str, "status": str}) if OUT.exists() else None

    today = date.today()
    frames, kept, fetched = [], [], 0
    for year in range(HISTORY_START_YEAR, today.year + 1):
        end = min(date(year, 12, 31), today)
        part = fetch_range(f"{year}-01-01", end.isoformat(), key)
        print(f"{year}: {len(part)} days")
        if part:
            fetched += len(part)
            frames.append(pd.DataFrame(part, columns=COLUMNS))
            continue
        # AGSI sometimes answers a year with no rows and no error. Keep the
        # stored rows of that year instead, so the other years still update.
        if old is not None:
            stored = old[old["day"].str[:4] == str(year)]
            if not stored.empty:
                frames.append(stored[COLUMNS])
                kept.append(f"{year} ({len(stored)} days)")

    if fetched == 0:
        sys.exit("AGSI returned no data; keeping the old file.")
    df = pd.concat(frames, ignore_index=True)
    df = df.drop_duplicates(subset="day", keep="last").sort_values("day")
    if kept:
        # Shown as a warning on the run, which still succeeds.
        print("::warning::AGSI returned no rows for " + ", ".join(kept)
              + "; kept the stored rows for those years.")

    if old is not None:
        if len(df) < MIN_SHARE_OF_OLD * len(old):
            sys.exit(f"Only {len(df)} days fetched vs {len(old)} stored; "
                     "keeping the old file.")

    OUT.parent.mkdir(exist_ok=True)
    df.to_csv(OUT, index=False, float_format="%.4f")
    print(f"Wrote {len(df)} days ({df['day'].iloc[0]} - {df['day'].iloc[-1]}) to {OUT}")


if __name__ == "__main__":
    main()
