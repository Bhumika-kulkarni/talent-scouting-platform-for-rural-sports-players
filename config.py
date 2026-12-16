import os
from dotenv import load_dotenv

load_dotenv(override=True)


class Config:
    """Application configuration loaded from environment variables."""

    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-in-production")

    MYSQL_HOST = os.getenv("MYSQL_HOST", "127.0.0.1")
    MYSQL_PORT = int(os.getenv("MYSQL_PORT", "3306"))
    MYSQL_USER = os.getenv("MYSQL_USER", "root")
    MYSQL_PASSWORD = os.getenv("MYSQL_PASSWORD", "")
    MYSQL_DB = os.getenv("MYSQL_DB", "rural_sports_db")
    MYSQL_SSL = os.getenv("MYSQL_SSL", "false").lower() == "true"

    SPORTS_CATEGORIES = [
        "Cricket",
        "Football",
        "Volleyball",
        "Kabaddi",
        "Athletics",
        "Badminton",
    ]

    SUPPORTED_LANGUAGES = {
        "en": "English",
        "kn": "ಕನ್ನಡ",
        "hi": "हिन्दी",
    }
    DEFAULT_LANGUAGE = "en"
