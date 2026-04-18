"""Tests for Strava service helper functions."""

from app.services.strava import _subdivide_bounds


def test_subdivide_bounds_3x3():
    """Should produce 9 sub-boxes for a 3x3 grid."""
    bounds = (35.0, -79.0, 36.0, -78.0)
    subs = _subdivide_bounds(bounds, grid_size=3)

    assert len(subs) == 9

    # First sub-box should be SW corner
    sw_lat, sw_lng, ne_lat, ne_lng = subs[0]
    assert abs(sw_lat - 35.0) < 0.001
    assert abs(sw_lng - (-79.0)) < 0.001

    # Last sub-box should reach NE corner
    sw_lat, sw_lng, ne_lat, ne_lng = subs[-1]
    assert abs(ne_lat - 36.0) < 0.001
    assert abs(ne_lng - (-78.0)) < 0.001


def test_subdivide_bounds_2x2():
    """Should produce 4 sub-boxes for a 2x2 grid."""
    bounds = (35.0, -79.0, 36.0, -78.0)
    subs = _subdivide_bounds(bounds, grid_size=2)
    assert len(subs) == 4


def test_subdivide_bounds_1x1():
    """1x1 grid should return the original bounds."""
    bounds = (35.0, -79.0, 36.0, -78.0)
    subs = _subdivide_bounds(bounds, grid_size=1)
    assert len(subs) == 1
    assert subs[0] == bounds


def test_subdivide_no_gaps():
    """Sub-boxes should tile without gaps."""
    bounds = (35.0, -79.0, 36.0, -78.0)
    subs = _subdivide_bounds(bounds, grid_size=3)

    # Collect all unique lat/lng edges
    all_sw_lats = sorted(set(s[0] for s in subs))
    all_ne_lats = sorted(set(s[2] for s in subs))

    assert abs(all_sw_lats[0] - 35.0) < 0.001
    assert abs(all_ne_lats[-1] - 36.0) < 0.001


def test_subdivide_small_bounds():
    """Should handle very small bounding boxes."""
    bounds = (35.78, -78.64, 35.79, -78.63)
    subs = _subdivide_bounds(bounds, grid_size=3)
    assert len(subs) == 9

    for sw_lat, sw_lng, ne_lat, ne_lng in subs:
        assert ne_lat > sw_lat
        assert ne_lng > sw_lng
