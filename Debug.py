import pandas as pd
from datetime import datetime, timedelta


# This code is just to use as debug platform in case want to
#  modify the main Dhanoption data.py file .
start_date = datetime(2026, 5, 1)
end_date   = datetime(2026, 5, 31)

all_data = []

current = start_date

while current <= end_date:
    day = current.strftime("%d")
    mon = current.strftime("%b").upper()
    year = current.strftime("%Y")

    url = f"https://archives.nseindia.com/content/historical/DERIVATIVES/{year}/{mon}/fo{day}{mon}{year}bhav.csv.zip"

    print(f"Checking {current.date()} ...", end=" ")

    try:
        df = pd.read_csv(url, compression='zip')

        nifty = df[
            (df["SYMBOL"] == "NIFTY") &
            (df["INSTRUMENT"] == "OPTIDX")
        ]

        if not nifty.empty:
            all_data.append(nifty)
            print("FOUND")

        else:
            print("No NIFTY data")

    except:
        print("Skipped")

    current += timedelta(days=1)

# Merge everything
if all_data:
    final_df = pd.concat(all_data, ignore_index=True)

    final_df.to_csv("nifty_options_may_2026.csv", index=False)

    print("\nSaved:", len(final_df), "rows")
else:
    print("\nNo valid market data found.")