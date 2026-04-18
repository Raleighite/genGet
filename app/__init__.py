from flask import Flask
from app.config import DevelopmentConfig
from app.extensions import init_db


def create_app(config_class=DevelopmentConfig) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    init_db(app)

    from app.routes.auth import auth_bp
    from app.routes.map import map_bp
    from app.routes.api import api_bp

    app.register_blueprint(auth_bp, url_prefix="/auth")
    app.register_blueprint(map_bp, url_prefix="/map")
    app.register_blueprint(api_bp, url_prefix="/api")

    @app.route("/")
    def index():
        from flask import redirect, url_for, session

        if "user_id" in session:
            return redirect(url_for("map.map_view"))
        return redirect(url_for("auth.login"))

    return app
