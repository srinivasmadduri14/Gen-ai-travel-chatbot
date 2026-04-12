import os
import logging
from flask import Flask
from auth import migrate_legacy_users
from api_routes import api_v1_bp
from database import migrate_legacy_trips
from extensions import limiter
from models import db
from routes import main_bp


def configure_logging(app):
    log_level = os.getenv("LOG_LEVEL", "INFO").upper()
    level = getattr(logging, log_level, logging.INFO)

    logging.basicConfig(
        level=level,
        format="%(asctime)s %(levelname)s [%(name)s] %(message)s",
    )
    app.logger.setLevel(level)


def register_error_handlers(app):
    from flask import render_template

    @app.errorhandler(400)
    def bad_request(error):
        app.logger.warning("Bad request: %s", error)
        return (
            render_template(
                "error.html",
                title="Bad Request",
                message="Please check your input and try again.",
            ),
            400,
        )

    @app.errorhandler(404)
    def page_not_found(error):
        app.logger.info("Not found: %s", error)
        return (
            render_template(
                "error.html",
                title="Page Not Found",
                message="The page you are looking for does not exist.",
            ),
            404,
        )

    @app.errorhandler(500)
    def internal_error(error):
        app.logger.exception("Internal server error: %s", error)
        return (
            render_template(
                "error.html",
                title="Server Error",
                message="Something went wrong. Please try again shortly.",
            ),
            500,
        )

def create_app():
    app = Flask(__name__)
    app.secret_key = os.getenv("FLASK_SECRET_KEY", "dev-secret-key-change-me")
    app.config["SQLALCHEMY_DATABASE_URI"] = os.getenv(
        "DATABASE_URL",
        "sqlite:///travel_ai.db",
    )
    app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
    app.config["RATELIMIT_STORAGE_URI"] = os.getenv("RATELIMIT_STORAGE_URI", "memory://")

    configure_logging(app)

    db.init_app(app)
    limiter.init_app(app)
    app.register_blueprint(main_bp)
    app.register_blueprint(api_v1_bp)
    register_error_handlers(app)

    with app.app_context():
        db.create_all()
        migrate_legacy_users()
        migrate_legacy_trips()

    return app


app = create_app()

# RUN
if __name__ == "__main__":
    app.run(debug=os.getenv("FLASK_DEBUG", "false").lower() == "true", port=int(os.getenv("PORT", "5001")))
