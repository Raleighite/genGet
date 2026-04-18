from flask import Blueprint, jsonify, request, session
from functools import wraps
import traceback

api_bp = Blueprint("api", __name__)


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if "user_id" not in session:
            return jsonify({"error": "Authentication required"}), 401
        return f(*args, **kwargs)

    return decorated


@api_bp.errorhandler(Exception)
def handle_error(e):
    traceback.print_exc()
    return jsonify({"error": str(e)}), 500


@api_bp.route("/segments", methods=["POST"])
@login_required
def fetch_segments():
    from app.services.strava import fetch_segments_for_bounds, RateLimitExceeded

    data = request.get_json()
    bounds = tuple(data["bounds"])
    activity_types = data.get("activity_types", ["riding", "running"])
    fetch_details = data.get("fetch_details", True)

    try:
        segments = fetch_segments_for_bounds(
            user_strava_id=session["user_id"],
            bounds=bounds,
            activity_types=activity_types,
            fetch_details=fetch_details,
        )
        # Serialize for JSON (remove ObjectId, datetime)
        clean = []
        for seg in segments:
            seg.pop("_id", None)
            if "fetched_at" in seg:
                seg["fetched_at"] = str(seg["fetched_at"])
            clean.append(seg)
        return jsonify({"segments": clean, "count": len(clean)})
    except RateLimitExceeded as e:
        return jsonify({"error": str(e)}), 429
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@api_bp.route("/real-estate", methods=["GET"])
@login_required
def get_real_estate():
    from app.services.real_estate import get_real_estate_in_bounds

    try:
        sw_lat = float(request.args["sw_lat"])
        sw_lng = float(request.args["sw_lng"])
        ne_lat = float(request.args["ne_lat"])
        ne_lng = float(request.args["ne_lng"])

        data = get_real_estate_in_bounds(sw_lat, sw_lng, ne_lat, ne_lng)
        for d in data:
            d["_id"] = str(d["_id"])
            if "imported_at" in d:
                d["imported_at"] = str(d["imported_at"])
        return jsonify({"data": data, "count": len(data)})
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@api_bp.route("/analyze", methods=["POST"])
@login_required
def analyze_region():
    from app.services.strava import fetch_segments_for_bounds, RateLimitExceeded
    from app.services.scoring import compute_opportunity_scores

    try:
        data = request.get_json()
        bounds = tuple(data["bounds"])
        strava_weight = data.get("strava_weight", 0.5)
        re_weight = data.get("re_weight", 0.5)

        if len(bounds) != 4:
            return jsonify({"error": "bounds must have 4 values"}), 400
        sw_lat, sw_lng, ne_lat, ne_lng = bounds
        if sw_lat >= ne_lat or sw_lng >= ne_lng:
            return jsonify({"error": "Invalid bounds: sw must be less than ne"}), 400

        # Fetch segments (uses cache if available)
        try:
            fetch_segments_for_bounds(
                user_strava_id=session["user_id"],
                bounds=bounds,
            )
        except RateLimitExceeded:
            pass  # Continue with cached data

        # Compute scores
        results = compute_opportunity_scores(
            strava_weight=strava_weight,
            re_weight=re_weight,
        )

        for r in results:
            r.pop("_id", None)
            if "computed_at" in r:
                r["computed_at"] = str(r["computed_at"])

        return jsonify({
            "opportunity_zones": results[:50],
            "total_scored": len(results),
        })
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500


@api_bp.route("/top-opportunities", methods=["GET"])
@login_required
def top_opportunities():
    from app.services.scoring import get_top_opportunities

    try:
        limit = int(request.args.get("limit", 20))
        state = request.args.get("state")
        min_segments = int(request.args.get("min_segments", 2))

        results = get_top_opportunities(limit, state, min_segments)
        for r in results:
            r["_id"] = str(r["_id"])
            if "computed_at" in r:
                r["computed_at"] = str(r["computed_at"])
        return jsonify({"data": results})
    except Exception as e:
        traceback.print_exc()
        return jsonify({"error": str(e)}), 500
