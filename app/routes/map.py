from flask import Blueprint, render_template, session, redirect, url_for

map_bp = Blueprint("map", __name__)


@map_bp.route("/")
def map_view():
    if "user_id" not in session:
        return redirect(url_for("auth.login"))
    return render_template("map.html", user=session.get("firstname", ""))


@map_bp.route("/dashboard")
def dashboard():
    if "user_id" not in session:
        return redirect(url_for("auth.login"))
    return render_template("dashboard.html", user=session.get("firstname", ""))
