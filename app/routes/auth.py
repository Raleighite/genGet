from flask import (
    Blueprint,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from stravalib import Client
from app.extensions import get_db
from datetime import datetime, timezone

auth_bp = Blueprint("auth", __name__)


@auth_bp.route("/login")
def login():
    client = Client()
    authorize_url = client.authorization_url(
        client_id=current_app.config["STRAVA_CLIENT_ID"],
        redirect_uri=current_app.config["STRAVA_REDIRECT_URI"],
        scope=["read", "activity:read", "read_all"],
    )
    return render_template("index.html", authorize_url=authorize_url)


@auth_bp.route("/callback")
def callback():
    code = request.args.get("code")
    if not code:
        flash("Authorization failed.", "error")
        return redirect(url_for("auth.login"))

    client = Client()
    token_response = client.exchange_code_for_token(
        client_id=current_app.config["STRAVA_CLIENT_ID"],
        client_secret=current_app.config["STRAVA_CLIENT_SECRET"],
        code=code,
    )

    client.access_token = token_response["access_token"]
    athlete = client.get_athlete()

    db = get_db()
    db.users.update_one(
        {"strava_id": athlete.id},
        {
            "$set": {
                "username": athlete.username,
                "firstname": athlete.firstname,
                "lastname": athlete.lastname,
                "access_token": token_response["access_token"],
                "refresh_token": token_response["refresh_token"],
                "token_expires_at": token_response["expires_at"],
                "updated_at": datetime.now(timezone.utc),
            },
            "$setOnInsert": {
                "created_at": datetime.now(timezone.utc),
            },
        },
        upsert=True,
    )

    session["user_id"] = athlete.id
    session["firstname"] = athlete.firstname
    return redirect(url_for("map.map_view"))


@auth_bp.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("auth.login"))
