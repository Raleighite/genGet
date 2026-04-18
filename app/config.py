import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    SECRET_KEY = os.environ.get("FLASK_SECRET_KEY", "dev-fallback-key")
    MONGO_URI = os.environ.get("MONGO_URI", "mongodb://localhost:27017/genget")
    STRAVA_CLIENT_ID = os.environ.get("STRAVA_CLIENT_ID", "")
    STRAVA_CLIENT_SECRET = os.environ.get("STRAVA_CLIENT_SECRET", "")
    STRAVA_REDIRECT_URI = os.environ.get(
        "STRAVA_REDIRECT_URI", "http://localhost:5000/auth/callback"
    )
    ZILLOW_CSV_PATH = os.environ.get(
        "ZILLOW_CSV_PATH",
        "data/Zip_zhvi_uf_sfrcondo_tier_0.33_0.67_sm_sa_month.csv",
    )
    SEGMENT_CACHE_TTL_HOURS = 168  # 7 days


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False


class TestingConfig(Config):
    TESTING = True
    SECRET_KEY = "test-secret-key"
    MONGO_URI = "mongomock://localhost/genget_test"
    STRAVA_CLIENT_ID = "test_client_id"
    STRAVA_CLIENT_SECRET = "test_client_secret"
    STRAVA_REDIRECT_URI = "http://localhost:5000/auth/callback"
