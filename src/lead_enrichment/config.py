"""Validate operator configuration at startup; secret values stay out of reports."""

from typing import Literal, Self
from urllib.parse import urlsplit

from pydantic import Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", hide_input_in_errors=True)

    llm_base_url: str = "http://127.0.0.1:8080/v1"
    llm_model: str = Field(default="local-model", min_length=1)
    llm_api_key: SecretStr | None = None
    llm_format: Literal["auto", "schema", "json", "text"] = "auto"
    llm_timeout_s: float = Field(default=120, gt=0, le=600)
    llm_max_output_tokens: int = Field(default=1250, ge=256, le=8192)
    llm_repair_attempts: int = Field(default=1, ge=0, le=2)
    llm_input_usd_per_million: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    llm_output_usd_per_million: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    retry_attempts: int = Field(default=1, ge=0, le=3)
    max_retry_wait_s: float = Field(default=6, ge=0.1, le=60)
    concurrency: int = Field(default=2, ge=1, le=12)
    chromium_sandbox: bool = True
    max_pages: int = Field(default=8, ge=1, le=30)
    max_depth: int = Field(default=2, ge=0, le=5)
    crawl_timeout_s: float = Field(default=60, gt=0, le=300)
    page_timeout_s: float = Field(default=10, gt=0, le=60)
    render_wait_ms: int = Field(default=700, ge=0, le=4000)
    min_page_interval_s: float = Field(default=0.75, ge=0.1, le=30)
    context_tokens: int = Field(default=2400, ge=256, le=12000)
    context_encoding: str = "o200k_base"
    tavily_api_key: SecretStr | None = None
    max_profile_searches: int = Field(default=2, ge=0, le=5)

    @field_validator("llm_base_url")
    @classmethod
    def check_provider_url(cls, value: str) -> str:
        endpoint = urlsplit(value)
        if (
            not endpoint.hostname
            or endpoint.username is not None
            or endpoint.query
            or endpoint.fragment
            or (
                endpoint.scheme != "https"
                and not (
                    endpoint.scheme == "http"
                    and endpoint.hostname
                    in {"127.0.0.1", "::1", "localhost", "host.docker.internal"}
                )
            )
        ):
            raise ValueError("use HTTPS or a local HTTP OpenAI-compatible endpoint")
        return value.rstrip("/")

    @model_validator(mode="after")
    def require_rate_pair(self) -> Self:
        if (self.llm_input_usd_per_million is None) != (self.llm_output_usd_per_million is None):
            raise ValueError("configure both token price rates or neither")
        return self
