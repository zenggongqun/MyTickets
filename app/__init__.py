from flask import Flask

from app.config import Config
from app.extensions import db
from app.web.routes import web_bp


def create_app(config_object: type[Config] = Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_object)

    db.init_app(app)
    app.register_blueprint(web_bp)
    register_cli(app)

    with app.app_context():
        from app import models  # noqa: F401

    return app


def register_cli(app: Flask) -> None:
    @app.cli.command("init-db")
    def init_db() -> None:
        from app import models  # noqa: F401

        db.create_all()
        print("Database tables created.")
