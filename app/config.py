from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")
    BOT_TOKEN: str
    ADMIN_TELEGRAM_ID: int
    ADMIN_SECRET: str
    DATABASE_URL: str
    WEBHOOK_BASE_URL: str
    FRONTEND_ORIGIN: str
    CLOUDINARY_URL: str | None = None

settings = Settings()
