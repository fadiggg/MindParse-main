import os
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    # LLM & Embeddings
    model_name: str = ""
    base_url: str = ""
    api_key: str = ""
    deepseek_api_key: str = ""
    embedding_model_name: str = "BAAI/bge-m3"
    siliconflow_base_url: str = "https://api.siliconflow.cn/v1/"
    siliconflow_api_key: str = ""
    
    # LangSmith / Observability
    langsmith_otel_enabled: str = "true"
    langsmith_tracing: str = "true"
    langsmith_api_key: str = ""
    
    # Postgres
    postgres_user: str = "postgres"
    postgres_password: str = ""
    postgres_host: str = "localhost"
    postgres_port: str = "5432"
    postgres_db: str = "learning_sources"
    table_name: str = "learning_sources"
    vector_size: int = 1024

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore"
    )

settings = Settings()
