import pytest
from app import create_app
from app.config import TestingConfig
from app.extensions import get_db, close_db


@pytest.fixture
def app():
    """Create a Flask app with TestingConfig (mongomock)."""
    application = create_app(config_class=TestingConfig)
    yield application
    close_db()


@pytest.fixture
def client(app):
    """Flask test client."""
    return app.test_client()


@pytest.fixture
def db(app):
    """Return the mongomock database, cleared before each test."""
    with app.app_context():
        database = get_db()
        # Clear all collections
        for name in database.list_collection_names():
            database[name].drop()
        yield database


@pytest.fixture
def authenticated_client(client, db):
    """Test client with a mocked Strava session."""
    # Insert a fake user
    db.users.insert_one({
        "strava_id": 12345,
        "username": "testuser",
        "firstname": "Test",
        "lastname": "User",
        "access_token": "fake_access_token",
        "refresh_token": "fake_refresh_token",
        "token_expires_at": 9999999999,
    })
    # Set session
    with client.session_transaction() as sess:
        sess["user_id"] = 12345
        sess["firstname"] = "Test"
    return client


@pytest.fixture
def seeded_db(db):
    """Database with sample Strava segments and real estate data."""
    db.real_estate.insert_many([
        {
            "zip_code": "27601",
            "city": "Raleigh",
            "state": "NC",
            "metro": "Raleigh-Cary",
            "county": "Wake",
            "size_rank": 100,
            "location": {"type": "Point", "coordinates": [-78.64, 35.78]},
            "current_value": 350000.0,
            "value_date": "2026-03",
            "values_12m": [{"date": "2026-03", "value": 350000.0}],
            "yoy_change_pct": 5.2,
        },
        {
            "zip_code": "27502",
            "city": "Apex",
            "state": "NC",
            "metro": "Raleigh-Cary",
            "county": "Wake",
            "size_rank": 200,
            "location": {"type": "Point", "coordinates": [-78.85, 35.73]},
            "current_value": 450000.0,
            "value_date": "2026-03",
            "values_12m": [{"date": "2026-03", "value": 450000.0}],
            "yoy_change_pct": 3.1,
        },
        {
            "zip_code": "27703",
            "city": "Durham",
            "state": "NC",
            "metro": "Durham-Chapel Hill",
            "county": "Durham",
            "size_rank": 150,
            "location": {"type": "Point", "coordinates": [-78.90, 35.97]},
            "current_value": 280000.0,
            "value_date": "2026-03",
            "values_12m": [{"date": "2026-03", "value": 280000.0}],
            "yoy_change_pct": 7.0,
        },
    ])

    db.strava_segments.insert_many([
        {
            "segment_id": 1001,
            "name": "Raleigh Greenway Sprint",
            "activity_type": "running",
            "distance": 2500.0,
            "average_grade": 1.2,
            "climb_category": 0,
            "effort_count": 5000,
            "athlete_count": 1200,
            "star_count": 50,
            "start_latlng": {"type": "Point", "coordinates": [-78.64, 35.78]},
            "end_latlng": {"type": "Point", "coordinates": [-78.63, 35.79]},
            "zip_code": "27601",
            "detail_fetched": True,
        },
        {
            "segment_id": 1002,
            "name": "Tobacco Trail Ride",
            "activity_type": "riding",
            "distance": 8000.0,
            "average_grade": 0.5,
            "climb_category": 0,
            "effort_count": 3000,
            "athlete_count": 800,
            "star_count": 30,
            "start_latlng": {"type": "Point", "coordinates": [-78.85, 35.73]},
            "end_latlng": {"type": "Point", "coordinates": [-78.84, 35.74]},
            "zip_code": "27502",
            "detail_fetched": True,
        },
        {
            "segment_id": 1003,
            "name": "Durham Eno River Run",
            "activity_type": "running",
            "distance": 5000.0,
            "average_grade": 2.5,
            "climb_category": 0,
            "effort_count": 8000,
            "athlete_count": 2000,
            "star_count": 80,
            "start_latlng": {"type": "Point", "coordinates": [-78.90, 35.97]},
            "end_latlng": {"type": "Point", "coordinates": [-78.89, 35.98]},
            "zip_code": "27703",
            "detail_fetched": True,
        },
        {
            "segment_id": 1004,
            "name": "Raleigh Lake Loop",
            "activity_type": "riding",
            "distance": 12000.0,
            "average_grade": 0.8,
            "climb_category": 0,
            "effort_count": 2000,
            "athlete_count": 600,
            "star_count": 20,
            "start_latlng": {"type": "Point", "coordinates": [-78.65, 35.77]},
            "end_latlng": {"type": "Point", "coordinates": [-78.64, 35.78]},
            "zip_code": "27601",
            "detail_fetched": True,
        },
    ])

    return db
