import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    bot_token: str
    telegram_api_url: str | None
    data_dir: str
    max_file_size_mb: int
    session_ttl_seconds: int


def load_settings() -> Settings:
    return Settings(
        bot_token=os.environ["BOT_TOKEN"],
        telegram_api_url=os.environ.get("TELEGRAM_API_URL") or None,
        data_dir=os.environ.get("DATA_DIR", "/tmp/pdfmaster"),
        max_file_size_mb=int(os.environ.get("MAX_FILE_SIZE_MB", "20")),
        session_ttl_seconds=int(os.environ.get("SESSION_TTL_SECONDS", "3600")),
    )
