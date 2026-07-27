from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import TracebackType
from typing import Generic, Literal, Self, TypeVar

import httpx2
from pydantic import ValidationError
from typing_extensions import override

from featurejet._http import (
    default_transport,
    model_body,
    parse_error,
    parse_retry_after,
    validate_config,
)
from featurejet.errors import (
    FeatureJetApiError,
    FeatureJetRateLimitError,
    FeatureJetTimeoutError,
    redact_secret,
)
from featurejet.types import (
    AddEvidenceRequest,
    AnalyticsPeriod,
    ApiCommentCreateRequest,
    ApiPostCreateRequest,
    ApiPostPatchRequest,
    BoardAdmin,
    BoardAnalyticsResponse,
    BoardCreateRequest,
    BoardListResponse,
    ClaimPostRequest,
    Comment,
    CommentListResponse,
    FeatureJetModel,
    JsonObject,
    PostClaimResponse,
    PostListResponse,
    PostPublic,
    PostSort,
    PostStatus,
    ProposeStatusRequest,
    ShipStatsPeriod,
    ShipStatsResponse,
    VoteListResponse,
)

ResponseModelT = TypeVar("ResponseModelT", bound=FeatureJetModel)
HttpMethod = Literal["GET", "POST", "PATCH", "DELETE"]


@dataclass(frozen=True, slots=True)
class FeatureJetClientConfig:
    base_url: str = "https://api.featurejet.com"
    api_key: str = field(repr=False, default="")
    timeout_seconds: float = 10.0


@dataclass(frozen=True, slots=True)
class RequestSpec(Generic[ResponseModelT]):
    method: HttpMethod
    path: str
    response_model: type[ResponseModelT]
    body: JsonObject | None = None
    query: Mapping[str, str] | None = None


class FeatureJetClient:
    def __init__(
        self,
        config: FeatureJetClientConfig,
        *,
        transport: httpx2.BaseTransport | None = None,
    ) -> None:
        validate_config(config.base_url, config.api_key, config.timeout_seconds)
        self._config: FeatureJetClientConfig = config
        timeout = httpx2.Timeout(
            connect=min(5.0, config.timeout_seconds),
            read=config.timeout_seconds,
            write=config.timeout_seconds,
            pool=min(10.0, config.timeout_seconds),
        )
        self._client: httpx2.Client = httpx2.Client(
            transport=transport or default_transport(),
            timeout=timeout,
            base_url=config.base_url.rstrip("/"),
            headers={"Authorization": f"Bearer {config.api_key}"},
            follow_redirects=True,
        )

    @override
    def __repr__(self) -> str:
        return (
            f"FeatureJetClient(base_url={self._config.base_url!r}, "
            f"timeout_seconds={self._config.timeout_seconds!r})"
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc_value: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        self.close()

    def list_boards(self) -> BoardListResponse:
        return self._request(RequestSpec("GET", "/api/v1/boards", BoardListResponse))

    def get_board(self, slug: str) -> BoardAdmin:
        return self._request(RequestSpec("GET", f"/api/v1/boards/{slug}", BoardAdmin))

    def create_board(self, request: BoardCreateRequest) -> BoardAdmin:
        return self._request(
            RequestSpec(
                "POST",
                "/api/v1/boards",
                BoardAdmin,
                body=model_body(request, exclude_unset=False),
            )
        )

    def publish_board(self, slug: str) -> BoardAdmin:
        """Publish a board so it serves at its public URL.

        OFF BY DEFAULT on the server. Taking a board public is a human
        decision, so unless the FeatureJet deployment has opted in this
        returns 403 ``publish_disabled`` and the owner publishes from the
        dashboard. Where it is enabled it requires a ``write``/``admin`` key
        AND an active subscription: an unentitled org gets a 403
        ``subscription_required``.
        """
        return self._request(
            RequestSpec("POST", f"/api/v1/boards/{slug}/publish", BoardAdmin)
        )

    def unpublish_board(self, slug: str) -> BoardAdmin:
        """Return a board to draft. Nothing is deleted; publish it to restore."""
        return self._request(
            RequestSpec("POST", f"/api/v1/boards/{slug}/unpublish", BoardAdmin)
        )

    def list_posts(  # noqa: PLR0913 -- mirrors the route's query parameters.
        self,
        slug: str,
        *,
        status: PostStatus | None = None,
        q: str | None = None,
        tag: str | None = None,
        sort: PostSort = "top",
        limit: int = 100,
        offset: int = 0,
    ) -> PostListResponse:
        query = optional_query(status=status, q=q, tag=tag)
        query.update({"sort": sort, "limit": str(limit), "offset": str(offset)})
        return self._request(
            RequestSpec(
                "GET", f"/api/v1/boards/{slug}/posts", PostListResponse, query=query
            )
        )

    def create_post(self, slug: str, request: ApiPostCreateRequest) -> PostPublic:
        return self._request(
            RequestSpec(
                "POST",
                f"/api/v1/boards/{slug}/posts",
                PostPublic,
                body=model_body(request, exclude_unset=False),
            )
        )

    def get_post(self, slug: str, post_id: int) -> PostPublic:
        return self._request(
            RequestSpec("GET", f"/api/v1/boards/{slug}/posts/{post_id}", PostPublic)
        )

    def update_post(
        self, slug: str, post_id: int, request: ApiPostPatchRequest
    ) -> PostPublic:
        return self._request(
            RequestSpec(
                "PATCH",
                f"/api/v1/boards/{slug}/posts/{post_id}",
                PostPublic,
                body=model_body(request, exclude_unset=True),
            )
        )

    def delete_post(self, slug: str, post_id: int) -> None:
        _ = self._send("DELETE", f"/api/v1/boards/{slug}/posts/{post_id}")

    def list_votes(self, slug: str, post_id: int) -> VoteListResponse:
        return self._request(
            RequestSpec(
                "GET", f"/api/v1/boards/{slug}/posts/{post_id}/votes", VoteListResponse
            )
        )

    def list_comments(self, slug: str, post_id: int) -> CommentListResponse:
        return self._request(
            RequestSpec(
                "GET",
                f"/api/v1/boards/{slug}/posts/{post_id}/comments",
                CommentListResponse,
            )
        )

    def create_comment(
        self, slug: str, post_id: int, request: ApiCommentCreateRequest
    ) -> Comment:
        return self._request(
            RequestSpec(
                "POST",
                f"/api/v1/boards/{slug}/posts/{post_id}/comments",
                Comment,
                body=model_body(request, exclude_unset=False),
            )
        )

    def get_queue(self, slug: str, *, limit: int = 10) -> PostListResponse:
        """Top UNCLAIMED posts in the board owner's curated build order."""
        return self._request(
            RequestSpec(
                "GET",
                f"/api/v1/boards/{slug}/queue",
                PostListResponse,
                query={"limit": str(limit)},
            )
        )

    def claim_post(
        self,
        slug: str,
        post_id: int,
        request: ClaimPostRequest | None = None,
    ) -> PostClaimResponse:
        """Atomically claim (or extend) the lease on a post before working it.

        Raises FeatureJetApiError with status 409 when another API key holds
        a live claim.
        """
        return self._request(
            RequestSpec(
                "POST",
                f"/api/v1/boards/{slug}/posts/{post_id}/claim",
                PostClaimResponse,
                body=model_body(request or ClaimPostRequest(), exclude_unset=False),
            )
        )

    def release_post(self, slug: str, post_id: int) -> None:
        """Release a post's claim (idempotent for the holder; 409 otherwise)."""
        _ = self._send("DELETE", f"/api/v1/boards/{slug}/posts/{post_id}/claim")

    def add_evidence(
        self, slug: str, post_id: int, request: AddEvidenceRequest
    ) -> PostPublic:
        """Append one implementation-evidence item (rendered publicly)."""
        body = model_body(request, exclude_unset=False)
        if request.action_key is None:
            _ = body.pop("action_key", None)
        return self._request(
            RequestSpec(
                "POST",
                f"/api/v1/boards/{slug}/posts/{post_id}/evidence",
                PostPublic,
                body=body,
            )
        )

    def propose_status(
        self, slug: str, post_id: int, request: ProposeStatusRequest
    ) -> PostPublic:
        """Propose a status change for the board owner to confirm.

        Nothing changes on the public board until a human confirms from the
        dashboard; a new proposal replaces any pending one. Works with
        propose-scoped keys (which cannot flip status directly).
        """
        body = model_body(request, exclude_unset=False)
        if request.action_key is None:
            _ = body.pop("action_key", None)
        return self._request(
            RequestSpec(
                "POST",
                f"/api/v1/boards/{slug}/posts/{post_id}/propose-status",
                PostPublic,
                body=body,
            )
        )

    def get_roadmap(self, slug: str) -> PostListResponse:
        return self._request(
            RequestSpec("GET", f"/api/v1/boards/{slug}/roadmap", PostListResponse)
        )

    def get_changelog(
        self, slug: str, *, limit: int = 100, offset: int = 0
    ) -> PostListResponse:
        return self._request(
            RequestSpec(
                "GET",
                f"/api/v1/boards/{slug}/changelog",
                PostListResponse,
                query={"limit": str(limit), "offset": str(offset)},
            )
        )

    def get_ship_stats(
        self, slug: str, *, period: ShipStatsPeriod = "month"
    ) -> ShipStatsResponse:
        return self._request(
            RequestSpec(
                "GET",
                f"/api/v1/boards/{slug}/ship-stats",
                ShipStatsResponse,
                query={"period": period},
            )
        )

    def get_analytics(
        self, slug: str, *, period: AnalyticsPeriod = "30d"
    ) -> BoardAnalyticsResponse:
        return self._request(
            RequestSpec(
                "GET",
                f"/api/v1/boards/{slug}/analytics",
                BoardAnalyticsResponse,
                query={"period": period},
            )
        )

    def _request(self, spec: RequestSpec[ResponseModelT]) -> ResponseModelT:
        response = self._send(spec.method, spec.path, body=spec.body, query=spec.query)
        try:
            return spec.response_model.model_validate_json(response.content)
        except ValidationError as exc:
            failure = FeatureJetApiError(
                response.status_code,
                "invalid_response",
                redact_secret(str(exc), self._config.api_key),
                spec.method,
                redact_secret(spec.path, self._config.api_key),
            )
        raise failure

    def _send(
        self,
        method: HttpMethod,
        path: str,
        *,
        body: JsonObject | None = None,
        query: Mapping[str, str] | None = None,
    ) -> httpx2.Response:
        safe_path = redact_secret(path, self._config.api_key)
        try:
            response = self._client.request(method, path, params=query, json=body)
        except httpx2.TimeoutException:
            failure: FeatureJetApiError | FeatureJetTimeoutError = (
                FeatureJetTimeoutError(method, safe_path, self._config.timeout_seconds)
            )
        except httpx2.HTTPError as exc:
            failure = FeatureJetApiError(
                0,
                "transport_error",
                redact_secret(str(exc), self._config.api_key),
                method,
                safe_path,
            )
        else:
            if response.is_success:
                return response
            error = parse_error(response, self._config.api_key)
            if response.status_code == 429:
                raise FeatureJetRateLimitError(
                    429,
                    error.error.code,
                    error.error.message,
                    method,
                    safe_path,
                    parse_retry_after(response.headers.get("Retry-After")),
                )
            raise FeatureJetApiError(
                response.status_code,
                error.error.code,
                error.error.message,
                method,
                safe_path,
            )
        raise failure


def optional_query(**values: str | None) -> dict[str, str]:
    return {key: value for key, value in values.items() if value is not None}
