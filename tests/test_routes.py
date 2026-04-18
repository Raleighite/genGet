"""Tests for Flask API routes."""


def test_root_redirects_to_login(client):
    """Unauthenticated root should redirect to login."""
    resp = client.get("/")
    assert resp.status_code == 302
    assert "/auth/login" in resp.headers["Location"]


def test_root_redirects_to_map_when_logged_in(authenticated_client):
    """Authenticated root should redirect to map."""
    resp = authenticated_client.get("/")
    assert resp.status_code == 302
    assert "/map" in resp.headers["Location"]


def test_login_page_renders(client):
    """Login page should render with Strava OAuth link."""
    resp = client.get("/auth/login")
    assert resp.status_code == 200
    assert b"Connect with Strava" in resp.data


def test_login_page_contains_strava_url(client):
    """Login page should contain Strava authorization URL."""
    resp = client.get("/auth/login")
    assert b"strava.com/oauth/authorize" in resp.data
    assert b"test_client_id" in resp.data


def test_logout_clears_session(authenticated_client):
    """Logout should clear session and redirect to login."""
    resp = authenticated_client.get("/auth/logout")
    assert resp.status_code == 302
    assert "/auth/login" in resp.headers["Location"]

    # Session should be cleared
    resp = authenticated_client.get("/map/")
    assert resp.status_code == 302  # Redirected back to login


def test_map_requires_auth(client):
    """Map should redirect unauthenticated users."""
    resp = client.get("/map/")
    assert resp.status_code == 302
    assert "/auth/login" in resp.headers["Location"]


def test_map_renders_for_auth_user(authenticated_client):
    """Map should render for authenticated users."""
    resp = authenticated_client.get("/map/")
    assert resp.status_code == 200
    assert b"map" in resp.data


def test_dashboard_requires_auth(client):
    """Dashboard should redirect unauthenticated users."""
    resp = client.get("/map/dashboard")
    assert resp.status_code == 302


def test_dashboard_renders_for_auth_user(authenticated_client):
    """Dashboard should render for authenticated users."""
    resp = authenticated_client.get("/map/dashboard")
    assert resp.status_code == 200
    assert b"Top Opportunity Zones" in resp.data


# --- API auth tests ---

def test_api_segments_requires_auth(client):
    """API should return 401 for unauthenticated requests."""
    resp = client.post("/api/segments", json={"bounds": [35, -79, 36, -78]})
    assert resp.status_code == 401
    assert resp.get_json()["error"] == "Authentication required"


def test_api_real_estate_requires_auth(client):
    resp = client.get("/api/real-estate?sw_lat=35&sw_lng=-79&ne_lat=36&ne_lng=-78")
    assert resp.status_code == 401


def test_api_analyze_requires_auth(client):
    resp = client.post("/api/analyze", json={"bounds": [35, -79, 36, -78]})
    assert resp.status_code == 401


def test_api_top_opportunities_requires_auth(client):
    resp = client.get("/api/top-opportunities")
    assert resp.status_code == 401


def test_api_analyze_invalid_bounds(authenticated_client):
    """Should reject invalid bounds."""
    resp = authenticated_client.post("/api/analyze", json={
        "bounds": [36, -78, 35, -79],  # sw > ne
    })
    assert resp.status_code == 400


def test_api_top_opportunities_empty(authenticated_client, db):
    """Should return empty when no opportunity zones computed."""
    resp = authenticated_client.get("/api/top-opportunities")
    assert resp.status_code == 200
    data = resp.get_json()
    assert data["data"] == []


def test_api_top_opportunities_with_data(authenticated_client, seeded_db):
    """Should return scored opportunity zones."""
    with authenticated_client.application.app_context():
        from app.services.scoring import compute_opportunity_scores
        compute_opportunity_scores()

    resp = authenticated_client.get("/api/top-opportunities?min_segments=1")
    assert resp.status_code == 200
    data = resp.get_json()
    assert len(data["data"]) == 3
    scores = [d["opportunity_score"] for d in data["data"]]
    assert scores == sorted(scores, reverse=True)


def test_api_top_opportunities_with_limit(authenticated_client, seeded_db):
    """Should respect limit parameter."""
    with authenticated_client.application.app_context():
        from app.services.scoring import compute_opportunity_scores
        compute_opportunity_scores()

    resp = authenticated_client.get("/api/top-opportunities?limit=1&min_segments=1")
    data = resp.get_json()
    assert len(data["data"]) == 1
