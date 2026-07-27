from __future__ import annotations

import socket
from typing import Final

import httpx2
from pydantic import ValidationError

from featurejet.errors import FeatureJetConfigurationError, redact_secret
from featurejet.types import ErrorEnvelope, FeatureJetModel, JsonObject

LIMITS: Final = httpx2.Limits(
    max_connections=200,
    max_keepalive_connections=40,
    keepalive_expiry=30.0,
)
SOCKET_OPTIONS: Final[list[tuple[int, int, int]]] = [
    (socket.IPPROTO_TCP, socket.TCP_NODELAY, 1),
]


def validate_config(base_url: str, api_key: str, timeout_seconds: float) -> None:
    if base_url.strip() == "":
        raise FeatureJetConfigurationError("base_url")
    if api_key.strip() == "":
        raise FeatureJetConfigurationError("api_key")
    if timeout_seconds <= 0:
        raise FeatureJetConfigurationError("timeout_seconds")


def default_transport() -> httpx2.BaseTransport:
    return httpx2.HTTPTransport(
        http2=True,
        retries=0,
        limits=LIMITS,
        socket_options=SOCKET_OPTIONS,
    )


def model_body(model: FeatureJetModel, *, exclude_unset: bool) -> JsonObject:
    return model.model_dump(mode="json", exclude_unset=exclude_unset)


def parse_error(response: httpx2.Response, api_key: str) -> ErrorEnvelope:
    try:
        envelope = ErrorEnvelope.model_validate_json(response.content)
    except ValidationError:
        return ErrorEnvelope.model_validate(
            {
                "error": {
                    "code": "http_error",
                    "message": redact_secret(response.text, api_key),
                },
            },
        )
    return ErrorEnvelope.model_validate(
        {
            "error": {
                "code": redact_secret(envelope.error.code, api_key),
                "message": redact_secret(envelope.error.message, api_key),
            },
        },
    )


def parse_retry_after(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except ValueError:
        return None
