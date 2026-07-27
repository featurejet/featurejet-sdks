from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field

import httpx2
import pytest
from featurejet import FeatureJetClient, FeatureJetClientConfig

API_KEY = "fj_live_test_secret"


@dataclass(frozen=True, slots=True)
class RequestCapture:
    requests: list[httpx2.Request] = field(default_factory=list)

    def handler(
        self, response: httpx2.Response
    ) -> Callable[[httpx2.Request], httpx2.Response]:
        def capture(request: httpx2.Request) -> httpx2.Response:
            self.requests.append(request)
            return response

        return capture


@pytest.fixture
def capture() -> RequestCapture:
    return RequestCapture()


def make_client(
    handler: Callable[[httpx2.Request], httpx2.Response],
) -> FeatureJetClient:
    return FeatureJetClient(
        FeatureJetClientConfig(
            base_url="https://api.example.test/",
            api_key=API_KEY,
            timeout_seconds=10.0,
        ),
        transport=httpx2.MockTransport(handler),
    )
