"""
Dhan HQ - Expired Options Data Extractor
=========================================
Fetches expired (rolling) options data from the Dhan v2 API
and saves it to a CSV file.

Docs: https://dhanhq.co/docs/v2/expired-options-data/
"""

import requests
import csv
import json
from datetime import datetime, timezone
import sys
import os

# ─────────────────────────────────────────────
# CONFIGURATION — edit these before running
# ─────────────────────────────────────────────
from dotenv import load_dotenv
load_dotenv("token.env")

ACCESS_TOKEN = os.getenv("DHAN_ACCESS_TOKEN")
REQUEST_BODY = {
    "exchangeSegment": "NSE_FNO",         # Exchange segment (NSE_FNO, BSE_FNO, etc.)
    "interval": "1",                       # Candle interval in minutes: 1, 5, 15, 25, 60
    "securityId": 13,                      # Underlying security ID (13 = NIFTY)
    "instrument": "OPTIDX",               # Instrument type: OPTIDX, OPTSTK
    "expiryFlag": "MONTH",                # Expiry type: WEEK or MONTH
    "expiryCode": 1,                       # Expiry code (refer Dhan instruments list)
    "strike": "ATM",                       # Strike: ATM, ATM+1 … ATM+10, ATM-1 … ATM-10
    "drvOptionType": "CALL",              # Option type: CALL or PUT
    "requiredData": [                      # Fields you want back
        "open", "high", "low", "close",
        "iv", "volume", "strike", "oi", "spot"
    ],
    "fromDate": "2024-01-01",             # Start date  (YYYY-MM-DD)
    "toDate":   "2024-01-31"              # End date    (YYYY-MM-DD, non-inclusive)
}

OUTPUT_CSV = "dhan_expired_optionsv4.csv"   # Output file name
# ─────────────────────────────────────────────


API_URL = "https://api.dhan.co/v2/charts/rollingoption"


def fetch_options_data(access_token: str, payload: dict) -> dict:
    """Call the Dhan rolling-option endpoint and return parsed JSON."""
    headers = {
        "Accept": "application/json",
        "Content-Type": "application/json",
        "access-token": access_token,
    }
    response = requests.post(API_URL, headers=headers, json=payload, timeout=30)
    response.raise_for_status()
    return response.json()


def epoch_to_datetime(epoch: int) -> str:
    """Convert a Unix epoch (seconds) to a human-readable IST string."""
    dt_utc = datetime.fromtimestamp(epoch, tz=timezone.utc)
    # IST = UTC + 5:30
    from datetime import timedelta
    dt_ist = dt_utc + timedelta(hours=5, minutes=30)
    return dt_ist.strftime("%Y-%m-%d %H:%M:%S")


def build_rows(option_side_data: dict, option_type: str) -> list[dict]:
    """
    Zip all arrays in the response side (ce / pe) into a list of row dicts.
    `option_type` is 'CE' or 'PE'.
    """
    if not option_side_data:
        return []

    timestamps = option_side_data.get("timestamp", [])
    if not timestamps:
        print(f"  [!] No timestamps found for {option_type} side — skipping.")
        return []

    # All available field arrays
    fields = ["open", "high", "low", "close", "iv", "volume", "strike", "oi", "spot"]

    rows = []
    for i, ts in enumerate(timestamps):
        row = {
            "datetime_ist": epoch_to_datetime(ts),
            "timestamp":    ts,
            "option_type":  option_type,
        }
        for field in fields:
            arr = option_side_data.get(field)
            if arr and i < len(arr):
                row[field] = arr[i]
            else:
                row[field] = ""   # field not requested or missing
        rows.append(row)

    return rows


def save_to_csv(rows: list[dict], output_path: str):
    """Write list of row dicts to a CSV file."""
    if not rows:
        print("No data rows to write.")
        return

    fieldnames = [
        "datetime_ist", "timestamp", "option_type",
        "open", "high", "low", "close",
        "iv", "volume", "strike", "oi", "spot"
    ]

    with open(output_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)

    print(f"\n✅  Saved {len(rows):,} rows  →  {os.path.abspath(output_path)}")


def main():
    if ACCESS_TOKEN == "YOUR_ACCESS_TOKEN_HERE":
        print("❌  Please set your ACCESS_TOKEN in the configuration section.")
        sys.exit(1)

    print("📡  Fetching expired options data from Dhan API…")
    print(f"    Symbol      : securityId={REQUEST_BODY['securityId']}")
    print(f"    Instrument  : {REQUEST_BODY['instrument']}")
    print(f"    Strike      : {REQUEST_BODY['strike']}  ({REQUEST_BODY['drvOptionType']})")
    print(f"    Date range  : {REQUEST_BODY['fromDate']}  →  {REQUEST_BODY['toDate']}")
    print(f"    Interval    : {REQUEST_BODY['interval']} min\n")

    try:
        response_data = fetch_options_data(ACCESS_TOKEN, REQUEST_BODY)
    except requests.exceptions.HTTPError as e:
        print(f"❌  HTTP Error: {e}")
        print(f"    Response body: {e.response.text[:500]}")
        sys.exit(1)
    except requests.exceptions.RequestException as e:
        print(f"❌  Request failed: {e}")
        sys.exit(1)

    # Pretty-print raw response for inspection
    print("📦  Raw API Response:")
    print(json.dumps(response_data, indent=2)[:2000])   # cap at 2000 chars
    print()

    data_block = response_data.get("data", {})
    all_rows = []

    # Process CE (Call) side
    ce_data = data_block.get("ce")
    if ce_data:
        ce_rows = build_rows(ce_data, "CE")
        print(f"  CE rows extracted : {len(ce_rows):,}")
        all_rows.extend(ce_rows)

    # Process PE (Put) side
    pe_data = data_block.get("pe")
    if pe_data:
        pe_rows = build_rows(pe_data, "PE")
        print(f"  PE rows extracted : {len(pe_rows):,}")
        all_rows.extend(pe_rows)

    # Sort by timestamp then option type for clean output
    all_rows.sort(key=lambda r: (r["timestamp"], r["option_type"]))

    save_to_csv(all_rows, OUTPUT_CSV)


if __name__ == "__main__":
    main()