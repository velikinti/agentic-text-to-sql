from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict



class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file = ".env",
        env_prefix = "SQL_",
        env_file_encoding = "utf-8",
        extra = "ignore",
    )

    app_host: str
    app_port: int

    # JWT settings
    jwt_secret_key: SecretStr
    jwt_algorithm: str

    access_token_expire_minutes: int
    refresh_token_expire_days: int

    # Database settings
    db_host: str
    db_port: int
    db_name: str
    db_user: str
    db_password: SecretStr

    # Ollama settings
    ollama_url: str
    ollama_model_name: str


settings = Settings()