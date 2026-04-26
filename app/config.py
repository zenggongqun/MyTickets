import os
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent.parent


class Config:
    SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-key")
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        "DATABASE_URL",
        "sqlite:///mytickets.db",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    STORAGE_ROOT = Path(os.environ.get("STORAGE_ROOT", BASE_DIR / "storage"))
    AUTH_STORAGE_ROOT = STORAGE_ROOT / "auth"
    LOG_STORAGE_ROOT = STORAGE_ROOT / "logs"
    DEFAULT_BROWSER_HEADLESS = os.environ.get("BROWSER_HEADLESS", "false").lower() == "true"
    DEFAULT_BROWSER_SLOW_MO_MS = int(os.environ.get("BROWSER_SLOW_MO_MS", "80"))
    DEFAULT_BROWSER_CHANNEL = os.environ.get("BROWSER_CHANNEL") or None
    DEFAULT_LOGIN_TIMEOUT_SECONDS = int(os.environ.get("LOGIN_TIMEOUT_SECONDS", "300"))
    DEFAULT_ORDER_TIMEOUT_SECONDS = int(os.environ.get("ORDER_TIMEOUT_SECONDS", "120"))
