import os
from dataclasses import dataclass


def _get_env_bool(key: str, default: bool) -> bool:
    val = os.getenv(key)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "y", "on"}


@dataclass(frozen=True)
class Config:
    APP_NAME: str = os.getenv("APP_NAME", "Creator Promotion App API")
    FLASK_ENV: str = os.getenv("FLASK_ENV", "production")
    DEBUG: bool = _get_env_bool("FLASK_DEBUG", False)

    DB_HOST: str = os.getenv("DB_HOST", "localhost")
    DB_PORT: int = int(os.getenv("DB_PORT", "3306"))
    DB_USER: str = os.getenv("DB_USER", "root")
    DB_PASSWORD: str = os.getenv("DB_PASSWORD", "Root@123")
    DB_NAME: str = os.getenv("DB_NAME", "creator_promo_app")

    JWT_SECRET: str = os.getenv("JWT_SECRET", "change_me")
    JWT_EXPIRES_MINUTES: int = int(os.getenv("JWT_EXPIRES_MINUTES", "1440"))  # 24 hours default
    JWT_ISSUER: str = os.getenv("JWT_ISSUER", "subgrow-api")
    JWT_AUDIENCE: str = os.getenv("JWT_AUDIENCE", "subgrow-app")

    REQUIRE_HTTPS: bool = _get_env_bool("REQUIRE_HTTPS", True)
    TASK_COOLDOWN_SECONDS: int = int(os.getenv("TASK_COOLDOWN_SECONDS", "30"))
    EXPOSE_RESET_TOKEN: bool = _get_env_bool("EXPOSE_RESET_TOKEN", False)
    ALLOW_LEGACY_TOKENS: bool = _get_env_bool("ALLOW_LEGACY_TOKENS", True)

    # Coins given to new users on registration (users earn more by completing tasks)
    INITIAL_COINS: int = int(os.getenv("INITIAL_COINS", "5"))

    # Google Sign-In: Web client ID for server-side token verification (optional)
    GOOGLE_CLIENT_ID: str = os.getenv("GOOGLE_CLIENT_ID", "")

    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "INFO")
    LOG_DIR: str = os.getenv("LOG_DIR", "logs")

    # Firebase Cloud Messaging server key (legacy HTTP API).
    FCM_SERVER_KEY: str = os.getenv("FCM_SERVER_KEY", "")


config = Config()
