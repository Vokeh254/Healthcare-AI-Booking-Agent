from pydantic_settings import BaseSettings
from pydantic import Field


class Settings(BaseSettings):
    mongodb_url: str = Field(..., env="MONGODB_URL")
    rasa_url: str = Field("http://rasa:5005", env="RASA_URL")
    rasa_token: str = Field("", env="RASA_TOKEN")
    secret_key: str = Field(..., env="SECRET_KEY")
    backend_url: str = Field("http://backend:8000", env="BACKEND_URL")
    allowed_origins: str = Field("http://localhost:3000", env="ALLOWED_ORIGINS")
    africastalking_username: str = Field("sandbox", env="AFRICASTALKING_USERNAME")
    africastalking_api_key: str = Field("", env="AFRICASTALKING_API_KEY")
    log_level: str = Field("INFO", env="LOG_LEVEL")
    environment: str = Field("production", env="ENVIRONMENT")
    encryption_key: str = Field("", env="ENCRYPTION_KEY")
    jwt_algorithm: str = "HS256"
    patient_token_expire_seconds: int = 3600
    admin_token_expire_seconds: int = 28800

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"


settings = Settings()
