"""
Import Zillow Home Value Index (ZHVI) CSV into MongoDB.

Usage:
    python -m scripts.import_zillow [--csv-path path/to/file.csv] [--mongo-uri mongodb://...]

The ZHVI CSV can be downloaded from Zillow Research:
    https://www.zillow.com/research/data/
    Select: ZHVI, All Homes, ZIP Code
"""

import argparse
import sys

import pandas as pd
import pgeocode
from pymongo import MongoClient, UpdateOne
from datetime import datetime, timezone


def import_zillow(csv_path: str, mongo_uri: str) -> None:
    print(f"Reading CSV from {csv_path}...")
    df = pd.read_csv(csv_path, dtype={"RegionName": str})
    print(f"Loaded {len(df)} rows")

    # Identify date columns (YYYY-MM-DD format)
    date_cols = [c for c in df.columns if len(c) == 10 and c[4] == "-" and c[7] == "-"]
    if not date_cols:
        # Try YYYY-MM format
        date_cols = [c for c in df.columns if len(c) == 7 and c[4] == "-"]
    date_cols.sort()

    if not date_cols:
        print("ERROR: Could not find date columns in CSV")
        sys.exit(1)

    latest_date = date_cols[-1]
    print(f"Found {len(date_cols)} date columns, latest: {latest_date}")

    # Initialize geocoder
    nomi = pgeocode.Nominatim("us")

    client = MongoClient(mongo_uri)
    db = client.get_default_database()

    operations = []
    batch_size = 500
    skipped = 0
    processed = 0

    for idx, row in df.iterrows():
        zip_code = str(row["RegionName"]).zfill(5)
        current_value = row.get(latest_date)

        if pd.isna(current_value):
            skipped += 1
            continue

        # Geocode ZIP to lat/lng
        geo = nomi.query_postal_code(zip_code)
        if pd.isna(geo.latitude) or pd.isna(geo.longitude):
            skipped += 1
            continue

        # Last 12 months of values
        recent_dates = date_cols[-12:]
        values_12m = []
        for d in recent_dates:
            val = row.get(d)
            if not pd.isna(val):
                values_12m.append({"date": d, "value": float(val)})

        # Year-over-year change
        one_year_ago_col = date_cols[-13] if len(date_cols) >= 13 else None
        yoy = None
        if one_year_ago_col and not pd.isna(row.get(one_year_ago_col)):
            old_val = float(row[one_year_ago_col])
            if old_val > 0:
                yoy = round(((float(current_value) - old_val) / old_val) * 100, 2)

        doc = {
            "zip_code": zip_code,
            "city": row.get("City", ""),
            "state": row.get("State", ""),
            "metro": row.get("Metro", ""),
            "county": row.get("CountyName", ""),
            "size_rank": int(row.get("SizeRank", 0)),
            "location": {
                "type": "Point",
                "coordinates": [float(geo.longitude), float(geo.latitude)],
            },
            "current_value": float(current_value),
            "value_date": latest_date,
            "values_12m": values_12m,
            "yoy_change_pct": yoy,
            "imported_at": datetime.now(timezone.utc),
        }

        operations.append(
            UpdateOne({"zip_code": zip_code}, {"$set": doc}, upsert=True)
        )
        processed += 1

        if len(operations) >= batch_size:
            db.real_estate.bulk_write(operations)
            operations = []
            print(f"  Processed {processed} ZIP codes...", end="\r")

    if operations:
        db.real_estate.bulk_write(operations)

    total = db.real_estate.count_documents({})
    print(f"\nDone! Imported {processed} ZIP codes ({skipped} skipped)")
    print(f"Total documents in real_estate collection: {total}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Import Zillow ZHVI data into MongoDB")
    parser.add_argument(
        "--csv-path",
        default="data/Zip_zhvi_uf_sfrcondo_tier_0.33_0.67_sm_sa_month.csv",
        help="Path to Zillow ZHVI CSV file",
    )
    parser.add_argument(
        "--mongo-uri",
        default="mongodb://localhost:27017/genget",
        help="MongoDB connection URI",
    )
    args = parser.parse_args()
    import_zillow(args.csv_path, args.mongo_uri)
