"""
Configuration management for OpenLineage.

Provides centralized configuration handling with support for:
- Environment variables (primary)
- Explicit initialization (override)
- Sensible defaults
"""

import os
from dataclasses import dataclass
from typing import Optional

ENV_URL = "OPENLINEAGE_URL"
ENV_NAMESPACE = "OPENLINEAGE_NAMESPACE"
ENV_API_KEY = "OPENLINEAGE_API_KEY"
ENV_TIMEOUT = "OPENLINEAGE_TIMEOUT"
ENV_REGISTRY_URL = "OPENLINEAGE_REGISTRY_URL"
ENV_EMIT_ON_START = "OPENLINEAGE_EMIT_ON_START"
ENV_EMIT_ON_END = "OPENLINEAGE_EMIT_ON_END"
ENV_ENABLED = "OPENLINEAGE_ENABLED"

DEFAULT_NAMESPACE = "default"
DEFAULT_TIMEOUT = 5
DEFAULT_PRODUCER = "https://github.com/rhoai-lineage"


@dataclass
class OpenLineageConfig:
    """
    Configuration for OpenLineage event emission.

    Example:
        config = OpenLineageConfig.from_env()

        config = OpenLineageConfig(
            url="http://marquez:5000",
            namespace="ml-platform",
        )
    """

    url: Optional[str] = None
    namespace: str = DEFAULT_NAMESPACE
    api_key: Optional[str] = None
    timeout_seconds: int = DEFAULT_TIMEOUT
    registry_url: Optional[str] = None
    emit_on_start: bool = True
    emit_on_end: bool = True
    enabled: bool = True
    producer: str = DEFAULT_PRODUCER

    def __post_init__(self):
        if self.timeout_seconds <= 0:
            raise ValueError(f"timeout_seconds must be positive, got {self.timeout_seconds}")

    @classmethod
    def from_env(cls) -> "OpenLineageConfig":
        """Create configuration from environment variables."""
        return cls(
            url=os.getenv(ENV_URL),
            namespace=os.getenv(ENV_NAMESPACE, DEFAULT_NAMESPACE),
            api_key=os.getenv(ENV_API_KEY),
            timeout_seconds=_parse_int(os.getenv(ENV_TIMEOUT), DEFAULT_TIMEOUT),
            registry_url=os.getenv(ENV_REGISTRY_URL),
            emit_on_start=_parse_bool(os.getenv(ENV_EMIT_ON_START), True),
            emit_on_end=_parse_bool(os.getenv(ENV_EMIT_ON_END), True),
            enabled=_parse_bool(os.getenv(ENV_ENABLED), True),
        )

    @property
    def lineage_url(self) -> str:
        """Get the full URL for posting lineage events."""
        if not self.url:
            return ""

        url = self.url.rstrip("/")

        if url.endswith("/lineage"):
            return url
        if url.endswith("/api/v1"):
            return f"{url}/lineage"
        return f"{url}/api/v1/lineage"

    def is_valid(self) -> bool:
        """Check if configuration is valid for emission."""
        return self.enabled and bool(self.url)

    def merge_with(self, **overrides) -> "OpenLineageConfig":
        """Create a new config with specified overrides."""
        current = {
            "url": self.url,
            "namespace": self.namespace,
            "api_key": self.api_key,
            "timeout_seconds": self.timeout_seconds,
            "registry_url": self.registry_url,
            "emit_on_start": self.emit_on_start,
            "emit_on_end": self.emit_on_end,
            "enabled": self.enabled,
            "producer": self.producer,
        }
        current.update({k: v for k, v in overrides.items() if v is not None})
        return OpenLineageConfig(**current)


def _parse_bool(value: Optional[str], default: bool) -> bool:
    if value is None:
        return default
    return value.lower() in ("true", "1", "yes", "on")


def _parse_int(value: Optional[str], default: int) -> int:
    if value is None:
        return default
    try:
        return int(value)
    except ValueError:
        return default
