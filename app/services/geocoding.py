import pgeocode
import pandas as pd

_nomi = None


def _get_nomi():
    global _nomi
    if _nomi is None:
        _nomi = pgeocode.Nominatim("us")
    return _nomi


def latlng_to_zip(lat: float, lng: float) -> str | None:
    """Find the nearest ZIP code to a lat/lng using the real_estate collection's
    2dsphere index (reverse geocode via MongoDB $near query)."""
    from app.extensions import get_db

    db = get_db()
    result = db.real_estate.find_one({
        "location": {
            "$near": {
                "$geometry": {"type": "Point", "coordinates": [lng, lat]},
                "$maxDistance": 15000,  # 15km radius
            }
        }
    })
    return result["zip_code"] if result else None


def zip_to_latlng(zip_code: str) -> tuple[float, float] | None:
    """Forward geocode a ZIP code to (lat, lng)."""
    nomi = _get_nomi()
    result = nomi.query_postal_code(zip_code)
    if result is not None and not pd.isna(result.latitude):
        return (float(result.latitude), float(result.longitude))
    return None
