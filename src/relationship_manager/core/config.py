from functools import cached_property
from urllib.parse import quote_plus

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Emlaak AI Relationship Manager"
    app_env: str = "local"
    app_debug: bool = False
    api_v1_prefix: str = "/api/v1"

    mysql_host: str = "localhost"
    mysql_port: int = 3306
    mysql_database: str = "relationship_manager"
    mysql_user: str = "relationship_manager"
    mysql_password: str = "change-me"
    database_pool_size: int = 10
    database_max_overflow: int = 20
    database_pool_recycle_seconds: int = 1800

    openai_api_key: str | None = None
    openai_realtime_model: str = "gpt-realtime"

    twilio_account_sid: str | None = None
    twilio_auth_token: str | None = None
    twilio_voice_number: str | None = None

    elevenlabs_api_key: str | None = None
    elevenlabs_voice_id: str | None = None

    sentry_dsn: str | None = None
    log_level: str = "INFO"

    @cached_property
    def database_url(self) -> str:
        user = quote_plus(self.mysql_user)
        password = quote_plus(self.mysql_password)
        database = quote_plus(self.mysql_database)
        return (
            f"mysql+pymysql://{user}:{password}"
            f"@{self.mysql_host}:{self.mysql_port}/{database}"
        )


settings = Settings()
