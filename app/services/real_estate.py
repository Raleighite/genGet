from app.extensions import get_db


def get_real_estate_in_bounds(
    sw_lat: float, sw_lng: float, ne_lat: float, ne_lng: float
) -> list[dict]:
    """Query all ZIP code real estate data within a geographic bounding box."""
    db = get_db()
    return list(
        db.real_estate.find({
            "location": {
                "$geoWithin": {
                    "$box": [[sw_lng, sw_lat], [ne_lng, ne_lat]]
                }
            }
        })
    )


def get_real_estate_by_zips(zip_codes: list[str]) -> dict[str, dict]:
    """Return real estate data keyed by ZIP code."""
    db = get_db()
    results = db.real_estate.find({"zip_code": {"$in": zip_codes}})
    return {r["zip_code"]: r for r in results}


def get_price_statistics(state: str | None = None) -> dict:
    """Compute aggregate price statistics for normalization."""
    db = get_db()
    match = {"current_value": {"$gt": 0}}
    if state:
        match["state"] = state

    pipeline = [
        {"$match": match},
        {
            "$group": {
                "_id": None,
                "min_value": {"$min": "$current_value"},
                "max_value": {"$max": "$current_value"},
                "avg_value": {"$avg": "$current_value"},
                "count": {"$sum": 1},
            }
        },
    ]
    result = list(db.real_estate.aggregate(pipeline))
    return result[0] if result else {}
