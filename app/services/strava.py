import time
import logging
from datetime import datetime, timezone, timedelta

from flask import current_app
from stravalib import Client
from app.extensions import get_db
from app.services.geocoding import latlng_to_zip

logger = logging.getLogger(__name__)

# Module-level rate limit tracking
_request_timestamps_15min: list[float] = []
_request_count_daily: int = 0
_daily_reset_date: str = ""


class RateLimitExceeded(Exception):
    pass


def _check_rate_limit() -> None:
    global _request_timestamps_15min, _request_count_daily, _daily_reset_date

    now = time.time()
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")

    if _daily_reset_date != today:
        _daily_reset_date = today
        _request_count_daily = 0

    cutoff = now - 900  # 15 minutes
    _request_timestamps_15min = [t for t in _request_timestamps_15min if t > cutoff]

    if _request_count_daily >= 950:
        raise RateLimitExceeded("Daily Strava API limit approaching. Try again tomorrow.")

    if len(_request_timestamps_15min) >= 95:
        wait = 900 - (now - _request_timestamps_15min[0])
        logger.warning(f"Rate limit: sleeping {wait:.0f}s until 15-min window resets")
        time.sleep(max(wait, 1))
        _request_timestamps_15min.clear()

    _request_timestamps_15min.append(now)
    _request_count_daily += 1


def get_strava_client(user_strava_id: int) -> Client:
    """Return an authenticated stravalib Client, refreshing token if expired."""
    db = get_db()
    user = db.users.find_one({"strava_id": user_strava_id})
    if not user:
        raise ValueError(f"No user found with strava_id={user_strava_id}")

    client = Client()
    now = datetime.now(timezone.utc).timestamp()

    if user["token_expires_at"] < now:
        token_response = client.refresh_access_token(
            client_id=current_app.config["STRAVA_CLIENT_ID"],
            client_secret=current_app.config["STRAVA_CLIENT_SECRET"],
            refresh_token=user["refresh_token"],
        )
        db.users.update_one(
            {"strava_id": user_strava_id},
            {
                "$set": {
                    "access_token": token_response["access_token"],
                    "refresh_token": token_response["refresh_token"],
                    "token_expires_at": token_response["expires_at"],
                    "updated_at": datetime.now(timezone.utc),
                }
            },
        )
        client.access_token = token_response["access_token"]
    else:
        client.access_token = user["access_token"]

    return client


def explore_segments(
    user_strava_id: int,
    bounds: tuple[float, float, float, float],
    activity_type: str = "riding",
) -> list[dict]:
    """Explore Strava segments within a bounding box. Returns up to 10 per call."""
    client = get_strava_client(user_strava_id)
    _check_rate_limit()

    results = client.explore_segments(
        bounds=[bounds[0], bounds[1], bounds[2], bounds[3]],
        activity_type=activity_type,
    )

    db = get_db()
    segments_out = []

    for seg in results:
        start_lat = seg.start_latlng[0] if seg.start_latlng else 0
        start_lng = seg.start_latlng[1] if seg.start_latlng else 0
        end_lat = seg.end_latlng[0] if seg.end_latlng else 0
        end_lng = seg.end_latlng[1] if seg.end_latlng else 0

        doc = {
            "segment_id": seg.id,
            "name": seg.name,
            "activity_type": activity_type,
            "climb_category": seg.climb_category,
            "average_grade": seg.avg_grade,
            "start_latlng": {
                "type": "Point",
                "coordinates": [start_lng, start_lat],
            },
            "end_latlng": {
                "type": "Point",
                "coordinates": [end_lng, end_lat],
            },
            "distance": float(seg.distance) if seg.distance else 0,
            "elev_difference": seg.elev_difference,
            "detail_fetched": False,
        }

        db.strava_segments.update_one(
            {"segment_id": seg.id},
            {"$setOnInsert": doc},
            upsert=True,
        )
        segments_out.append(doc)

    return segments_out


def fetch_segment_detail(user_strava_id: int, segment_id: int) -> dict:
    """Fetch full segment details and cache in MongoDB."""
    db = get_db()
    cached = db.strava_segments.find_one({"segment_id": segment_id})
    ttl = timedelta(hours=current_app.config["SEGMENT_CACHE_TTL_HOURS"])

    if (
        cached
        and cached.get("detail_fetched")
        and cached.get("fetched_at")
        and datetime.now(timezone.utc) - cached["fetched_at"] < ttl
    ):
        return cached

    client = get_strava_client(user_strava_id)
    _check_rate_limit()

    seg = client.get_segment(segment_id)

    start_lat = seg.start_latlng[0] if seg.start_latlng else 0
    start_lng = seg.start_latlng[1] if seg.start_latlng else 0

    zip_code = latlng_to_zip(start_lat, start_lng)

    update = {
        "name": seg.name,
        "distance": float(seg.distance) if seg.distance else 0,
        "effort_count": seg.effort_count or 0,
        "athlete_count": seg.athlete_count or 0,
        "star_count": seg.star_count or 0,
        "average_grade": seg.average_grade,
        "climb_category": seg.climb_category,
        "polyline": seg.map.polyline if seg.map else None,
        "zip_code": zip_code,
        "detail_fetched": True,
        "fetched_at": datetime.now(timezone.utc),
    }

    db.strava_segments.update_one(
        {"segment_id": segment_id},
        {"$set": update},
        upsert=True,
    )

    return {**update, "segment_id": segment_id}


def fetch_segments_for_bounds(
    user_strava_id: int,
    bounds: tuple[float, float, float, float],
    activity_types: list[str] | None = None,
    fetch_details: bool = True,
) -> list[dict]:
    """Explore + detail-fetch all segments in bounds.
    Subdivides into a 3x3 grid to work around the 10-result-per-call limit."""
    if activity_types is None:
        activity_types = ["riding", "running"]

    all_segments = []
    seen_ids = set()

    for activity_type in activity_types:
        sub_bounds = _subdivide_bounds(bounds, grid_size=3)
        for sb in sub_bounds:
            try:
                segs = explore_segments(user_strava_id, sb, activity_type)
                for seg in segs:
                    if seg["segment_id"] not in seen_ids:
                        seen_ids.add(seg["segment_id"])
                        all_segments.append(seg)
            except RateLimitExceeded:
                logger.warning("Rate limit hit during exploration, returning partial results")
                break

    if fetch_details:
        for seg in all_segments:
            try:
                fetch_segment_detail(user_strava_id, seg["segment_id"])
            except RateLimitExceeded:
                logger.warning("Rate limit hit during detail fetch, stopping")
                break

    return all_segments


def _subdivide_bounds(
    bounds: tuple[float, float, float, float],
    grid_size: int = 3,
) -> list[tuple[float, float, float, float]]:
    """Divide a bounding box into grid_size x grid_size sub-boxes."""
    sw_lat, sw_lng, ne_lat, ne_lng = bounds
    lat_step = (ne_lat - sw_lat) / grid_size
    lng_step = (ne_lng - sw_lng) / grid_size
    sub_bounds = []
    for i in range(grid_size):
        for j in range(grid_size):
            sub_bounds.append((
                sw_lat + i * lat_step,
                sw_lng + j * lng_step,
                sw_lat + (i + 1) * lat_step,
                sw_lng + (j + 1) * lng_step,
            ))
    return sub_bounds
