from pymongo import MongoClient
from pymongo.database import Database

_client: MongoClient | None = None
_db: Database | None = None


def init_db(app) -> None:
    global _client, _db
    mongo_uri = app.config["MONGO_URI"]

    if mongo_uri.startswith("mongomock://"):
        import mongomock
        _client = mongomock.MongoClient()
        _db = _client["genget_test"]
    else:
        _client = MongoClient(mongo_uri)
        _db = _client.get_default_database()
        _ensure_indexes(_db)


def get_db() -> Database:
    if _db is None:
        raise RuntimeError("Database not initialized. Call init_db(app) first.")
    return _db


def close_db() -> None:
    global _client, _db
    if _client:
        _client.close()
    _client = None
    _db = None


def _ensure_indexes(db: Database) -> None:
    db.users.create_index("strava_id", unique=True)
    db.strava_segments.create_index("segment_id", unique=True)
    db.strava_segments.create_index([("start_latlng", "2dsphere")])
    db.strava_segments.create_index("zip_code")
    db.strava_segments.create_index("fetched_at")
    db.real_estate.create_index("zip_code", unique=True)
    db.real_estate.create_index([("location", "2dsphere")])
    db.opportunity_zones.create_index("zip_code", unique=True)
    db.opportunity_zones.create_index([("location", "2dsphere")])
    db.opportunity_zones.create_index([("opportunity_score", -1)])
