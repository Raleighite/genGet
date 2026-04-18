"""
Opportunity Scoring Algorithm

For each ZIP code with both Strava segment data and real estate data:

1. Activity metric = total_efforts + (total_athletes * 2)
   Athletes weighted 2x since unique athletes is a stronger popularity signal.

2. Strava Score (0-1) = min-max normalized activity metric
3. Affordability Score (0-1) = 1 - min-max normalized home value
   (lower price = higher score)

4. Opportunity Score = strava_weight * strava_score + re_weight * affordability_score
"""

import logging
from datetime import datetime, timezone

from pymongo import UpdateOne
from app.extensions import get_db

logger = logging.getLogger(__name__)


def compute_opportunity_scores(
    zip_codes: list[str] | None = None,
    strava_weight: float = 0.5,
    re_weight: float = 0.5,
) -> list[dict]:
    db = get_db()

    # Aggregate Strava data by ZIP
    segment_match = {"zip_code": {"$ne": None}, "detail_fetched": True}
    if zip_codes:
        segment_match["zip_code"] = {"$in": zip_codes}

    strava_pipeline = [
        {"$match": segment_match},
        {
            "$group": {
                "_id": "$zip_code",
                "total_efforts": {"$sum": "$effort_count"},
                "total_athletes": {"$sum": "$athlete_count"},
                "segment_count": {"$sum": 1},
                "riding_segments": {
                    "$sum": {"$cond": [{"$eq": ["$activity_type", "riding"]}, 1, 0]}
                },
                "running_segments": {
                    "$sum": {"$cond": [{"$eq": ["$activity_type", "running"]}, 1, 0]}
                },
                "riding_efforts": {
                    "$sum": {
                        "$cond": [
                            {"$eq": ["$activity_type", "riding"]},
                            "$effort_count",
                            0,
                        ]
                    }
                },
                "running_efforts": {
                    "$sum": {
                        "$cond": [
                            {"$eq": ["$activity_type", "running"]},
                            "$effort_count",
                            0,
                        ]
                    }
                },
            }
        },
    ]
    strava_by_zip = {
        doc["_id"]: doc for doc in db.strava_segments.aggregate(strava_pipeline)
    }

    if not strava_by_zip:
        logger.warning("No Strava segment data found for scoring")
        return []

    # Get real estate data for those ZIPs
    target_zips = list(strava_by_zip.keys())
    re_data = {
        doc["zip_code"]: doc
        for doc in db.real_estate.find({"zip_code": {"$in": target_zips}})
    }

    # Find ZIPs with BOTH datasets
    common_zips = set(strava_by_zip.keys()) & set(re_data.keys())
    if not common_zips:
        logger.warning("No ZIPs found with both Strava and real estate data")
        return []

    # Compute raw activity metric: efforts + 2 * athletes
    activity_raw = {
        z: strava_by_zip[z]["total_efforts"] + strava_by_zip[z]["total_athletes"] * 2
        for z in common_zips
    }
    act_min = min(activity_raw.values())
    act_max = max(activity_raw.values())
    act_range = act_max - act_min if act_max != act_min else 1

    price_values = {z: re_data[z]["current_value"] for z in common_zips}
    price_min = min(price_values.values())
    price_max = max(price_values.values())
    price_range = price_max - price_min if price_max != price_min else 1

    # Normalize and compute scores
    results = []
    for z in common_zips:
        strava_score = (activity_raw[z] - act_min) / act_range
        re_score = 1.0 - ((price_values[z] - price_min) / price_range)
        opportunity_score = (strava_score * strava_weight) + (re_score * re_weight)

        doc = {
            "zip_code": z,
            "location": re_data[z]["location"],
            "strava_score": round(strava_score, 4),
            "re_score": round(re_score, 4),
            "opportunity_score": round(opportunity_score, 4),
            "segment_count": strava_by_zip[z]["segment_count"],
            "total_efforts": strava_by_zip[z]["total_efforts"],
            "total_athletes": strava_by_zip[z]["total_athletes"],
            "median_home_value": price_values[z],
            "city": re_data[z].get("city", ""),
            "state": re_data[z].get("state", ""),
            "activity_types": {
                "riding": {
                    "segments": strava_by_zip[z]["riding_segments"],
                    "efforts": strava_by_zip[z]["riding_efforts"],
                },
                "running": {
                    "segments": strava_by_zip[z]["running_segments"],
                    "efforts": strava_by_zip[z]["running_efforts"],
                },
            },
            "computed_at": datetime.now(timezone.utc),
            "weights": {"strava": strava_weight, "real_estate": re_weight},
        }
        results.append(doc)

    # Bulk upsert
    ops = [
        UpdateOne({"zip_code": d["zip_code"]}, {"$set": d}, upsert=True)
        for d in results
    ]
    if ops:
        db.opportunity_zones.bulk_write(ops)

    results.sort(key=lambda x: x["opportunity_score"], reverse=True)
    return results


def get_top_opportunities(
    limit: int = 20,
    state: str | None = None,
    min_segments: int = 2,
) -> list[dict]:
    """Retrieve top-N opportunity zones from precomputed scores."""
    db = get_db()
    query: dict = {"segment_count": {"$gte": min_segments}}
    if state:
        zip_docs = db.real_estate.find({"state": state}, {"zip_code": 1})
        state_zips = [d["zip_code"] for d in zip_docs]
        query["zip_code"] = {"$in": state_zips}

    return list(
        db.opportunity_zones.find(query)
        .sort("opportunity_score", -1)
        .limit(limit)
    )
