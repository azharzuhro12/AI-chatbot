import json
import os
from pathlib import Path
from typing import List
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    APP_ENV: str = "development"
    PROJECT_NAME: str = "Enterprise AI Chatbot"
    PROJECT_VERSION: str = "1.0.0"
    API_V1_STR: str = "/api/v1"

    DATABASE_URL: str = (
        "postgresql+psycopg2://smartdist_user:smartdist_secure_password@localhost:5435/enterprise_chatbot_db"
    )
    REDIS_URL: str = "redis://:smartdist_redis_pass@localhost:6380/3"

    JWT_SECRET_KEY: str = (
        "enterprise-ai-chatbot-super-secret-jwt-key-2026-production-grade-64chars"
    )
    JWT_ALGORITHM: str = "HS256"
    JWT_ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    JWT_REFRESH_TOKEN_EXPIRE_DAYS: int = 14

    # AI & RAG Providers: grounded | gemini | glm
    LLM_PROVIDER: str = "grounded"
    LLM_API_KEY: str = ""
    LLM_MODEL: str = "gemini-2.0-flash"
    GLM_API_BASE: str = "https://open.bigmodel.cn/api/paas/v4"

    # Embedding Providers: local_bge_m3 | huggingface | gemini
    EMBEDDING_PROVIDER: str = "local_bge_m3"
    EMBEDDING_MODEL: str = "BAAI/bge-m3"
    EMBEDDING_DIMENSION: int = 384

    STORAGE_PROVIDER: str = "local"
    STORAGE_DIR: str = str(BASE_DIR / "storage")
    MAX_UPLOAD_SIZE: int = 15 * 1024 * 1024  # 15 MB

    CORS_ORIGINS: List[str] = [
        "http://localhost:3040",
        "http://127.0.0.1:3040",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
        "http://localhost:8040",
    ]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, v):
        if isinstance(v, str):
            v = v.strip()
            if v.startswith("["):
                return json.loads(v)
            return [i.strip() for i in v.split(",") if i.strip()]
        return v

    model_config = SettingsConfigDict(
        env_file=[str(BASE_DIR / ".env"), str(BASE_DIR.parent / ".env")],
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()
os.makedirs(settings.STORAGE_DIR, exist_ok=True)

