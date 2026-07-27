from __future__ import annotations

from dataclasses import dataclass

from typing_extensions import override


def redact_secret(value: str, secret: str) -> str:
    if secret == "":
        return value
    return value.replace(secret, "[REDACTED]")


@dataclass(frozen=True, slots=True)
class FeatureJetConfigurationError(ValueError):
    field_name: str

    @override
    def __str__(self) -> str:
        return f"FeatureJet SDK requires {self.field_name}"


@dataclass(frozen=True, slots=True)
class FeatureJetApiError(RuntimeError):
    status_code: int
    error_code: str
    message: str
    method: str
    path: str

    @override
    def __str__(self) -> str:
        return (
            f"FeatureJet API {self.method} {self.path} returned {self.status_code} "
            f"{self.error_code}: {self.message}"
        )


@dataclass(frozen=True, slots=True)
class FeatureJetRateLimitError(FeatureJetApiError):
    retry_after: int | None = None


@dataclass(frozen=True, slots=True)
class FeatureJetTimeoutError(TimeoutError):
    method: str
    path: str
    timeout_seconds: float

    @override
    def __str__(self) -> str:
        return (
            f"FeatureJet API {self.method} {self.path} timed out after "
            f"{self.timeout_seconds:g}s"
        )
