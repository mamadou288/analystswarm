"""Configuration management for the analyst swarm system."""
import os
from pathlib import Path
from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""
    
    # OpenAI Configuration
    openai_api_key: str
    openai_model: str = "gpt-4o-mini"
    openai_timeout: int = 60
    openai_max_retries: int = 3
    
    # File Upload Limits
    max_file_size_mb: int = 20
    max_rows: int = 100000
    max_columns: int = 200
    min_rows: int = 3
    
    # Storage
    artifacts_path: Path = Path("artifacts")
    
    # API Configuration
    api_host: str = "0.0.0.0"
    api_port: int = 8000
    api_reload: bool = False
    cors_origins: list[str] = ["*"]
    
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False


def get_settings() -> Settings:
    """Get application settings singleton."""
    return Settings()


# Global settings instance
settings = get_settings()

