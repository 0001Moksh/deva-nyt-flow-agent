import os
from typing import List
from pydantic_settings import BaseSettings, SettingsConfigDict
from pydantic import Field

class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

    APP_ENV: str = "production"
    DEBUG: bool = False
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    API_V1_PREFIX: str = "/api/v1"
    PROJECT_NAME: str = "Deva PMS Secure Admin Agent"

    # CORS
    CORS_ORIGINS: List[str] = ["*"]

    # Security
    JWT_SECRET_KEY: str = "deva-pms-super-secret-jwt-key-change-in-prod-2026-sec-key"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    API_KEY: str = "deva_admin_secret_api_key_2026"
    DEFAULT_ADMIN_ID: str = "ADMIN001"

    # LLM Settings
    GEMINI_API_KEY: str = ""
    GROQ_API_KEY: str = ""
    GROQ_MODEL: str = "groq/llama-3.3-70b-versatile"
    GEMINI_MODEL: str = "gemini/gemini-2.5-flash"

    # LangSmith Tracing
    LANGCHAIN_TRACING_V2: bool = False
    LANGCHAIN_API_KEY: str = ""
    LANGCHAIN_PROJECT: str = "deva-admin-agent"
    LANGCHAIN_ENDPOINT: str = "https://api.smith.langchain.com"

    # Database
    DATABASE_USERNAME: str = ""
    DATABASE_PASSWORD: str = ""
    DATABASE_HOST: str = "aws-1-ap-southeast-2.pooler.supabase.com"
    DATABASE_PORT: int = 6543
    DATABASE_NAME: str = "postgres"
    DATABASE_SSLMODE: str = "require"

    # Mail
    MAIL_HOST: str = "smtp.gmail.com"
    MAIL_PORT: int = 587
    MAIL_USERNAME: str = ""
    MAIL_PASSWORD: str = ""
    MAIL_SMTP_AUTH: bool = True
    MAIL_SMTP_STARTTLS: bool = True
    MAIL_FROM: str = ""

    # Operational Limits
    MAX_REQUESTS_PER_MINUTE: int = 60
    MAX_SESSION_REQUESTS_PER_MINUTE: int = 120
    CONFIRMATION_TTL_SECONDS: int = 300
    MAX_AGENT_STEPS: int = 12
    MAX_SESSION_HISTORY_MESSAGES: int = 8

    # Safe tool binding limits
    SAFE_GROQ_TOOL_LIMIT: int = 120
    SAFE_GEMINI_TOOL_LIMIT: int = 120

    # Pricing per 1M tokens
    MODEL_PRICING: dict = {
        "groq/llama-3.3-70b-versatile": {"input": 0.59, "output": 0.79},
        "gemini/gemini-2.0-flash": {"input": 0.10, "output": 0.40},
        "gemini/gemini-2.5-flash": {"input": 0.05, "output": 0.20},
        "gemini/gemini-3.5-flash-lite": {"input": 0.05, "output": 0.20},
    }

    VALID_DOMAINS: list = [
        "projects", "students", "supervisors", "teams",
        "submissions", "meetings", "forms", "tasks",
        "notifications", "admin", "leaderboard", "system",
    ]

    def get_database_url(self) -> str:
        from sqlalchemy.engine import URL
        return URL.create(
            drivername="postgresql+psycopg2",
            username=self.DATABASE_USERNAME,
            password=self.DATABASE_PASSWORD,
            host=self.DATABASE_HOST,
            port=self.DATABASE_PORT,
            database=self.DATABASE_NAME,
            query={"sslmode": self.DATABASE_SSLMODE},
        )

settings = Settings()

# Set LangChain environment variables for LangSmith if enabled
if settings.LANGCHAIN_TRACING_V2 and settings.LANGCHAIN_API_KEY:
    os.environ["LANGCHAIN_TRACING_V2"] = "true"
    os.environ["LANGCHAIN_API_KEY"] = settings.LANGCHAIN_API_KEY
    os.environ["LANGCHAIN_PROJECT"] = settings.LANGCHAIN_PROJECT
    os.environ["LANGCHAIN_ENDPOINT"] = settings.LANGCHAIN_ENDPOINT
