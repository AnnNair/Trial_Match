"""Centralized application configuration.

All environment-dependent values are read here via pydantic-settings so that
the rest of the codebase never touches `os.environ` directly. This keeps
configuration auditable and makes it trivial to override values in tests.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Application ---
    app_env: str = "local"
    log_level: str = "INFO"
    app_host: str = "0.0.0.0"
    app_port: int = 8000

    # --- PostgreSQL ---
    postgres_host: str = "localhost"
    postgres_port: int = 5432
    postgres_db: str = "trialmatch"
    postgres_user: str = "trialmatch"
    postgres_password: str = "trialmatch_dev_password"
    database_url: str = (
        "postgresql://trialmatch:trialmatch_dev_password@localhost:5432/trialmatch"
    )

    # --- Qdrant ---
    qdrant_host: str = "localhost"
    qdrant_port: int = 6333
    qdrant_grpc_port: int = 6334
    qdrant_collection: str = "trial_criteria"

    # --- Redis ---
    redis_host: str = "localhost"
    redis_port: int = 6379
    redis_db: int = 0

    # --- HAPI FHIR ---
    fhir_base_url: str = "http://localhost:8080/fhir"
    fhir_timeout_seconds: int = 15

    # --- MCP Gateway ---
    mcp_gateway_host: str = "localhost"
    mcp_gateway_port: int = 8765

    # --- Ollama ---
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b"

    # --- openFDA ---
    openfda_base_url: str = "https://api.fda.gov"
    openfda_api_key: str = ""

    # --- ClinicalTrials.gov ---
    clinicaltrials_api_base_url: str = "https://clinicaltrials.gov/api/v2"

    # --- Guardrails / Evaluation ---
    guardrails_strict_mode: bool = True
    ragas_eval_model: str = "qwen2.5:7b"


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (read once per process)."""
    return Settings()
