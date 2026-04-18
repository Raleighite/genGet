"""Tests for the real estate service."""


def test_get_by_zips(app, seeded_db):
    """Should return real estate data keyed by ZIP code."""
    with app.app_context():
        from app.services.real_estate import get_real_estate_by_zips

        result = get_real_estate_by_zips(["27601", "27502"])

    assert len(result) == 2
    assert "27601" in result
    assert result["27601"]["city"] == "Raleigh"
    assert result["27502"]["current_value"] == 450000.0


def test_get_by_zips_missing(app, seeded_db):
    """Should skip ZIPs not in the database."""
    with app.app_context():
        from app.services.real_estate import get_real_estate_by_zips

        result = get_real_estate_by_zips(["27601", "99999"])

    assert len(result) == 1
    assert "27601" in result


def test_get_by_zips_empty(app, db):
    """Should return empty dict when no data exists."""
    with app.app_context():
        from app.services.real_estate import get_real_estate_by_zips

        result = get_real_estate_by_zips(["27601"])

    assert result == {}


def test_price_statistics(app, seeded_db):
    """Should compute correct min, max, avg across all ZIPs."""
    with app.app_context():
        from app.services.real_estate import get_price_statistics

        stats = get_price_statistics()

    assert stats["min_value"] == 280000.0
    assert stats["max_value"] == 450000.0
    assert stats["count"] == 3


def test_price_statistics_empty(app, db):
    """Should return no meaningful stats when no data."""
    with app.app_context():
        from app.services.real_estate import get_price_statistics

        stats = get_price_statistics()

    # Either empty dict or a result with count=0
    if stats:
        assert stats.get("count", 0) == 0
