"""Tests for the opportunity scoring algorithm."""


def test_compute_scores_returns_sorted_results(app, seeded_db):
    """Scores should be returned sorted by opportunity_score descending."""
    with app.app_context():
        from app.services.scoring import compute_opportunity_scores

        results = compute_opportunity_scores()

    assert len(results) == 3
    scores = [r["opportunity_score"] for r in results]
    assert scores == sorted(scores, reverse=True)


def test_compute_scores_all_fields_present(app, seeded_db):
    """Each result should have all required fields."""
    with app.app_context():
        from app.services.scoring import compute_opportunity_scores

        results = compute_opportunity_scores()

    required_fields = [
        "zip_code", "location", "strava_score", "re_score",
        "opportunity_score", "segment_count", "total_efforts",
        "total_athletes", "median_home_value", "activity_types",
    ]
    for result in results:
        for field in required_fields:
            assert field in result, f"Missing field: {field}"


def test_scores_between_zero_and_one(app, seeded_db):
    """All scores should be normalized between 0 and 1."""
    with app.app_context():
        from app.services.scoring import compute_opportunity_scores

        results = compute_opportunity_scores()

    for r in results:
        assert 0.0 <= r["strava_score"] <= 1.0
        assert 0.0 <= r["re_score"] <= 1.0
        assert 0.0 <= r["opportunity_score"] <= 1.0


def test_cheapest_highest_activity_wins(app, seeded_db):
    """ZIP 27703 (Durham) has the highest activity AND lowest price,
    so it should rank #1 with default 50/50 weights."""
    with app.app_context():
        from app.services.scoring import compute_opportunity_scores

        results = compute_opportunity_scores()

    top = results[0]
    assert top["zip_code"] == "27703"
    assert top["strava_score"] == 1.0  # highest activity
    assert top["re_score"] == 1.0  # cheapest


def test_expensive_low_activity_ranks_last(app, seeded_db):
    """ZIP 27502 (Apex) has lowest activity AND highest price,
    so it should rank last."""
    with app.app_context():
        from app.services.scoring import compute_opportunity_scores

        results = compute_opportunity_scores()

    bottom = results[-1]
    assert bottom["zip_code"] == "27502"
    assert bottom["strava_score"] == 0.0
    assert bottom["re_score"] == 0.0


def test_custom_weights_strava_heavy(app, seeded_db):
    """With 100% Strava weight, ranking should follow activity only."""
    with app.app_context():
        from app.services.scoring import compute_opportunity_scores

        results = compute_opportunity_scores(strava_weight=1.0, re_weight=0.0)

    assert results[0]["zip_code"] == "27703"  # highest activity
    assert results[0]["opportunity_score"] == results[0]["strava_score"]


def test_custom_weights_re_heavy(app, seeded_db):
    """With 100% RE weight, ranking should follow affordability only."""
    with app.app_context():
        from app.services.scoring import compute_opportunity_scores

        results = compute_opportunity_scores(strava_weight=0.0, re_weight=1.0)

    assert results[0]["zip_code"] == "27703"  # cheapest
    assert results[0]["opportunity_score"] == results[0]["re_score"]


def test_compute_scores_empty_segments(app, db):
    """Should return empty list when no segments exist."""
    with app.app_context():
        from app.services.scoring import compute_opportunity_scores

        results = compute_opportunity_scores()

    assert results == []


def test_compute_scores_no_matching_re_data(app, db):
    """Should return empty when segments exist but no RE data matches."""
    db.strava_segments.insert_one({
        "segment_id": 9999,
        "activity_type": "running",
        "effort_count": 100,
        "athlete_count": 50,
        "zip_code": "00000",
        "detail_fetched": True,
    })

    with app.app_context():
        from app.services.scoring import compute_opportunity_scores

        results = compute_opportunity_scores()

    assert results == []


def test_compute_scores_filtered_by_zip(app, seeded_db):
    """Should only score the specified ZIP codes."""
    with app.app_context():
        from app.services.scoring import compute_opportunity_scores

        results = compute_opportunity_scores(zip_codes=["27601"])

    assert len(results) == 1
    assert results[0]["zip_code"] == "27601"


def test_scores_persisted_to_db(app, seeded_db):
    """Scores should be upserted into opportunity_zones collection."""
    with app.app_context():
        from app.services.scoring import compute_opportunity_scores

        compute_opportunity_scores()

    assert seeded_db.opportunity_zones.count_documents({}) == 3


def test_get_top_opportunities(app, seeded_db):
    """get_top_opportunities should return precomputed results."""
    with app.app_context():
        from app.services.scoring import compute_opportunity_scores, get_top_opportunities

        compute_opportunity_scores()
        top = get_top_opportunities(limit=2, min_segments=1)

    assert len(top) == 2
    assert top[0]["opportunity_score"] >= top[1]["opportunity_score"]


def test_get_top_opportunities_min_segments(app, seeded_db):
    """Should filter out ZIPs below min_segments threshold."""
    with app.app_context():
        from app.services.scoring import compute_opportunity_scores, get_top_opportunities

        compute_opportunity_scores()
        # 27601 has 2 segments, others have 1
        top = get_top_opportunities(min_segments=2)

    assert len(top) == 1
    assert top[0]["zip_code"] == "27601"
