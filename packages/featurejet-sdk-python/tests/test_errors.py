from __future__ import annotations

import httpx2
import pytest
from featurejet import (
    FeatureJetApiError,
    FeatureJetClient,
    FeatureJetClientConfig,
    FeatureJetConfigurationError,
    FeatureJetRateLimitError,
    FeatureJetTimeoutError,
)

from .conftest import make_client


@pytest.mark.parametrize(
    ("status", "code", "message"),
    [
        (401, "auth_required", "request failed"),
        (404, "not_found", "request failed"),
        (422, "validation_error", "request validation failed"),
    ],
)
def test_api_error_envelope_is_mapped(status: int, code: str, message: str) -> None:
    client = make_client(
        lambda _: httpx2.Response(
            status, json={"error": {"code": code, "message": message}}
        )
    )
    with pytest.raises(FeatureJetApiError) as captured:
        _ = client.list_boards()
    assert captured.value.status_code == status
    assert captured.value.error_code == code
    assert captured.value.message == message
    assert captured.value.method == "GET"
    assert captured.value.path == "/api/v1/boards"
    assert str(captured.value) == (
        f"FeatureJet API GET /api/v1/boards returned {status} {code}: {message}"
    )


def test_rate_limit_error_exposes_retry_after() -> None:
    client = make_client(
        lambda _: httpx2.Response(
            429,
            headers={"Retry-After": "17"},
            json={"error": {"code": "rate_limited", "message": "slow down"}},
        )
    )
    with pytest.raises(FeatureJetRateLimitError) as captured:
        _ = client.list_boards()
    assert captured.value.retry_after == 17
    assert captured.value.status_code == 429
    assert captured.value.method == "GET"
    assert captured.value.path == "/api/v1/boards"
    assert str(captured.value) == (
        "FeatureJet API GET /api/v1/boards returned 429 rate_limited: slow down"
    )


def test_timeout_is_mapped() -> None:
    def timeout(request: httpx2.Request) -> httpx2.Response:
        message = "timed out"
        raise httpx2.ReadTimeout(message, request=request)

    client = make_client(timeout)
    with pytest.raises(FeatureJetTimeoutError) as captured:
        _ = client.list_boards()
    assert captured.value.timeout_seconds == 10.0
    assert captured.value.__cause__ is None
    assert captured.value.__context__ is None


@pytest.mark.parametrize("field_value", ["", "   "])
def test_blank_api_key_is_rejected(field_value: str) -> None:
    with pytest.raises(FeatureJetConfigurationError):
        _ = FeatureJetClient(
            FeatureJetClientConfig(base_url="https://api.example", api_key=field_value)
        )
