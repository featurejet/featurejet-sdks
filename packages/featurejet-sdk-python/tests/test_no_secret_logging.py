from __future__ import annotations

import logging
import traceback

import httpx2
import pytest
from featurejet import FeatureJetApiError, FeatureJetClient, FeatureJetClientConfig


def test_api_key_is_redacted_from_error_repr_and_logs(
    caplog: pytest.LogCaptureFixture,
) -> None:
    api_key = "fj_live_never_expose_this"

    def handler(_: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(
            500, json={"error": {"code": "failure", "message": f"bad {api_key}"}}
        )

    client = FeatureJetClient(
        FeatureJetClientConfig(base_url="https://api.example", api_key=api_key),
        transport=httpx2.MockTransport(handler),
    )
    caplog.set_level(logging.DEBUG)
    with pytest.raises(FeatureJetApiError) as captured:
        _ = client.list_boards()
    assert api_key not in str(captured.value)
    assert api_key not in repr(captured.value)
    assert api_key not in repr(client)
    assert api_key not in repr(
        FeatureJetClientConfig(base_url="https://api.example", api_key=api_key),
    )
    assert api_key not in caplog.text
    assert captured.value.method == "GET"
    assert captured.value.path == "/api/v1/boards"


def test_api_key_is_redacted_from_invalid_response_traceback() -> None:
    api_key = "fj_live_invalid_response_secret"
    client = FeatureJetClient(
        FeatureJetClientConfig(base_url="https://api.example", api_key=api_key),
        transport=httpx2.MockTransport(
            lambda _: httpx2.Response(200, json={"boards": api_key}),
        ),
    )

    with pytest.raises(FeatureJetApiError) as captured:
        _ = client.list_boards()

    rendered = "".join(
        traceback.format_exception(
            type(captured.value),
            captured.value,
            captured.value.__traceback__,
        ),
    )
    assert api_key not in rendered
    assert captured.value.__cause__ is None
    assert captured.value.__context__ is None
    assert captured.value.method == "GET"
    assert captured.value.path == "/api/v1/boards"


def test_api_key_is_redacted_from_transport_error_traceback() -> None:
    api_key = "fj_live_transport_secret"

    def handler(request: httpx2.Request) -> httpx2.Response:
        message = f"connection failed for {api_key}"
        raise httpx2.ConnectError(message, request=request)

    client = FeatureJetClient(
        FeatureJetClientConfig(base_url="https://api.example", api_key=api_key),
        transport=httpx2.MockTransport(handler),
    )
    with pytest.raises(FeatureJetApiError) as captured:
        _ = client.list_boards()

    rendered = "".join(
        traceback.format_exception(
            type(captured.value),
            captured.value,
            captured.value.__traceback__,
        ),
    )
    assert api_key not in rendered
    assert captured.value.__cause__ is None
    assert captured.value.__context__ is None
    assert captured.value.method == "GET"
    assert captured.value.path == "/api/v1/boards"


def test_api_key_is_redacted_from_api_error_code() -> None:
    api_key = "fj_live_error_code_secret"
    client = FeatureJetClient(
        FeatureJetClientConfig(base_url="https://api.example", api_key=api_key),
        transport=httpx2.MockTransport(
            lambda _: httpx2.Response(
                500,
                json={"error": {"code": api_key, "message": "failure"}},
            ),
        ),
    )
    with pytest.raises(FeatureJetApiError) as captured:
        _ = client.list_boards()

    assert api_key not in captured.value.error_code
    assert api_key not in str(captured.value)
    assert api_key not in repr(captured.value)
    assert captured.value.method == "GET"
    assert captured.value.path == "/api/v1/boards"


def test_api_key_is_redacted_from_non_json_error_body() -> None:
    api_key = "fj_live_non_json_secret"
    client = FeatureJetClient(
        FeatureJetClientConfig(base_url="https://api.example", api_key=api_key),
        transport=httpx2.MockTransport(
            lambda _: httpx2.Response(502, text=f"upstream exposed {api_key}"),
        ),
    )

    with pytest.raises(FeatureJetApiError) as captured:
        _ = client.list_boards()

    assert captured.value.error_code == "http_error"
    assert captured.value.message == "upstream exposed [REDACTED]"
    assert api_key not in str(captured.value)
    assert captured.value.method == "GET"
    assert captured.value.path == "/api/v1/boards"


def test_api_key_is_redacted_from_error_request_path() -> None:
    api_key = "fj_live_path_secret"
    client = FeatureJetClient(
        FeatureJetClientConfig(base_url="https://api.example", api_key=api_key),
        transport=httpx2.MockTransport(
            lambda _: httpx2.Response(
                500,
                json={"error": {"code": "failure", "message": "request failed"}},
            ),
        ),
    )

    with pytest.raises(FeatureJetApiError) as captured:
        _ = client.get_board(api_key)

    rendered = "".join(
        traceback.format_exception(
            type(captured.value),
            captured.value,
            captured.value.__traceback__,
        ),
    )
    assert captured.value.path == "/api/v1/boards/[REDACTED]"
    assert api_key not in str(captured.value)
    assert api_key not in repr(captured.value)
    assert api_key not in rendered
