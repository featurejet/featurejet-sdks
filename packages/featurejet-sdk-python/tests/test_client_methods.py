from __future__ import annotations

import json
from datetime import UTC, datetime
from typing import TYPE_CHECKING

import httpx2
import pytest
from featurejet import (
    AddEvidenceRequest,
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
    PostClaimResponse,
    PostListResponse,
    PostPublic,
    ProposeStatusRequest,
    ShipStatsResponse,
    VoteListResponse,
)
from pydantic import ValidationError

from .conftest import API_KEY, RequestCapture, make_client

if TYPE_CHECKING:
    from featurejet.types import FeatureJetModel, JsonObject
    from pydantic import JsonValue

NOW = datetime(2026, 7, 10, tzinfo=UTC).isoformat().replace("+00:00", "Z")
BOARD = {
    "id": 1,
    "slug": "feedback",
    "name": "Feedback",
    "description": "Ideas",
    "welcome_message": "Welcome",
    "published": True,
    "created_at": NOW,
    "logo_url": None,
}
POST = {
    "id": 7,
    "title": "Dark mode",
    "body": "Please add it",
    "status": "open",
    "vote_count": 3,
    "voter_has_voted": False,
    "following": False,
    "is_admin": True,
    "hidden": False,
    "pinned": False,
    "roadmap_estimate": None,
    "shipped_at": None,
    "created_at": NOW,
    "attachments": [],
    "tags": [{"id": 2, "name": "UI", "slug": "ui", "color": None}],
}


def assert_request(request: httpx2.Request, method: str, path: str) -> None:
    assert request.method == method
    assert request.url.path == path
    assert request.headers["Authorization"] == f"Bearer {API_KEY}"


@pytest.mark.parametrize(
    ("method_name", "arguments", "response_json", "model", "method", "path"),
    [
        (
            "list_boards",
            (),
            {"boards": [BOARD]},
            BoardListResponse,
            "GET",
            "/api/v1/boards",
        ),
        (
            "get_board",
            ("feedback",),
            BOARD,
            BoardAdmin,
            "GET",
            "/api/v1/boards/feedback",
        ),
        (
            "get_post",
            ("feedback", 7),
            POST,
            PostPublic,
            "GET",
            "/api/v1/boards/feedback/posts/7",
        ),
        (
            "list_votes",
            ("feedback", 7),
            {"post_id": 7, "vote_count": 3},
            VoteListResponse,
            "GET",
            "/api/v1/boards/feedback/posts/7/votes",
        ),
        (
            "list_comments",
            ("feedback", 7),
            {"comments": []},
            CommentListResponse,
            "GET",
            "/api/v1/boards/feedback/posts/7/comments",
        ),
        (
            "get_roadmap",
            ("feedback",),
            {"posts": [POST], "total": 1},
            PostListResponse,
            "GET",
            "/api/v1/boards/feedback/roadmap",
        ),
    ],
)
def test_simple_public_methods(  # noqa: PLR0913 -- pytest parameter columns.
    capture: RequestCapture,
    method_name: str,
    arguments: tuple[str | int, ...],
    response_json: JsonObject,
    model: type[FeatureJetModel],
    method: str,
    path: str,
) -> None:
    client = make_client(capture.handler(httpx2.Response(200, json=response_json)))
    result = getattr(client, method_name)(*arguments)
    assert_request(capture.requests[0], method, path)
    assert isinstance(result, model)


def test_list_posts_sends_all_filters(capture: RequestCapture) -> None:
    client = make_client(
        capture.handler(httpx2.Response(200, json={"posts": [POST], "total": 1}))
    )
    result = client.list_posts(
        "feedback",
        status="planned",
        q="dark",
        tag="ui",
        sort="new",
        limit=25,
        offset=50,
    )
    request = capture.requests[0]
    assert_request(request, "GET", "/api/v1/boards/feedback/posts")
    assert dict(request.url.params) == {
        "status": "planned",
        "q": "dark",
        "tag": "ui",
        "sort": "new",
        "limit": "25",
        "offset": "50",
    }
    assert isinstance(result, PostListResponse)


def test_create_board_sends_typed_body(capture: RequestCapture) -> None:
    client = make_client(capture.handler(httpx2.Response(201, json=BOARD)))
    result = client.create_board(
        BoardCreateRequest(slug="feedback", name="Feedback", description="Ideas")
    )
    request = capture.requests[0]
    assert_request(request, "POST", "/api/v1/boards")
    assert json.loads(request.content) == {
        "slug": "feedback",
        "name": "Feedback",
        "description": "Ideas",
    }
    assert isinstance(result, BoardAdmin)


def test_publish_and_unpublish_board_post_to_the_visibility_routes(
    capture: RequestCapture,
) -> None:
    client = make_client(capture.handler(httpx2.Response(200, json=BOARD)))
    published = client.publish_board("feedback")
    unpublished = client.unpublish_board("feedback")
    assert_request(capture.requests[0], "POST", "/api/v1/boards/feedback/publish")
    assert_request(capture.requests[1], "POST", "/api/v1/boards/feedback/unpublish")
    assert isinstance(published, BoardAdmin)
    assert isinstance(unpublished, BoardAdmin)


def test_create_post_sends_typed_body(capture: RequestCapture) -> None:
    client = make_client(capture.handler(httpx2.Response(201, json=POST)))
    result = client.create_post(
        "feedback",
        ApiPostCreateRequest(title="Dark mode", body="Please add it", tags=["UI"]),
    )
    request = capture.requests[0]
    assert_request(request, "POST", "/api/v1/boards/feedback/posts")
    assert json.loads(request.content) == {
        "title": "Dark mode",
        "body": "Please add it",
        "status": "open",
        "tags": ["UI"],
        "pinned": False,
    }
    assert isinstance(result, PostPublic)


def test_create_comment_sends_typed_body(capture: RequestCapture) -> None:
    comment_json: dict[str, JsonValue] = {
        "id": 9,
        "body": "Shipped in 1.4, thanks for flagging this!",
        "is_admin": True,
        "hidden": False,
        "vote_count": 0,
        "voter_has_voted": False,
        "reaction_counts": {},
        "own_reactions": [],
        "voter_blocked": False,
        "parent_comment_id": None,
        "created_at": NOW,
        "attachments": [],
        "replies": [],
    }
    client = make_client(capture.handler(httpx2.Response(201, json=comment_json)))
    result = client.create_comment(
        "feedback",
        7,
        ApiCommentCreateRequest(body="Shipped in 1.4, thanks for flagging this!"),
    )
    request = capture.requests[0]
    assert_request(request, "POST", "/api/v1/boards/feedback/posts/7/comments")
    assert json.loads(request.content) == {
        "body": "Shipped in 1.4, thanks for flagging this!",
        "parent_comment_id": None,
    }
    assert isinstance(result, Comment)
    assert result.is_admin is True


def test_create_comment_sends_parent_comment_id(capture: RequestCapture) -> None:
    comment_json: dict[str, JsonValue] = {
        "id": 10,
        "body": "Replying inline",
        "is_admin": True,
        "vote_count": 0,
        "parent_comment_id": 9,
        "created_at": NOW,
    }
    client = make_client(capture.handler(httpx2.Response(201, json=comment_json)))
    result = client.create_comment(
        "feedback",
        7,
        ApiCommentCreateRequest(body="Replying inline", parent_comment_id=9),
    )
    request = capture.requests[0]
    assert_request(request, "POST", "/api/v1/boards/feedback/posts/7/comments")
    assert json.loads(request.content) == {
        "body": "Replying inline",
        "parent_comment_id": 9,
    }
    assert result.parent_comment_id == 9


def test_comment_request_validates_body_length() -> None:
    with pytest.raises(ValidationError):
        _ = ApiCommentCreateRequest(body="")
    with pytest.raises(ValidationError):
        _ = ApiCommentCreateRequest(body="x" * 5001)


def test_post_request_normalizes_and_validates_tag_names() -> None:
    request = ApiPostCreateRequest(title="Dark mode", tags=["  UI  "])
    assert request.tags == ["UI"]
    with pytest.raises(ValidationError):
        _ = ApiPostCreateRequest(title="Dark mode", tags=[" "])
    with pytest.raises(ValidationError):
        _ = ApiPostPatchRequest(tags=["x" * 51])


def test_response_models_ignore_additive_fields(capture: RequestCapture) -> None:
    client = make_client(
        capture.handler(
            httpx2.Response(200, json={"boards": [{**BOARD, "future_field": True}]}),
        ),
    )
    result = client.list_boards()
    assert result.boards[0].slug == "feedback"


def test_update_post_sends_only_explicit_fields(capture: RequestCapture) -> None:
    client = make_client(
        capture.handler(httpx2.Response(200, json={**POST, "status": "shipped"}))
    )
    result = client.update_post(
        "feedback", 7, ApiPostPatchRequest(status="shipped", notify_voters=False)
    )
    request = capture.requests[0]
    assert_request(request, "PATCH", "/api/v1/boards/feedback/posts/7")
    assert json.loads(request.content) == {"status": "shipped", "notify_voters": False}
    assert isinstance(result, PostPublic)


def test_delete_post_accepts_empty_204(capture: RequestCapture) -> None:
    client = make_client(capture.handler(httpx2.Response(204)))
    assert client.delete_post("feedback", 7) is None
    assert_request(capture.requests[0], "DELETE", "/api/v1/boards/feedback/posts/7")


CLAIM = {
    "post_id": 7,
    "agent_label": "overnight-agent",
    "claimed_at": NOW,
    "expires_at": NOW,
}


def test_get_queue_sends_limit(capture: RequestCapture) -> None:
    client = make_client(
        capture.handler(httpx2.Response(200, json={"posts": [POST], "total": 1}))
    )
    result = client.get_queue("feedback", limit=3)
    request = capture.requests[0]
    assert_request(request, "GET", "/api/v1/boards/feedback/queue")
    assert dict(request.url.params) == {"limit": "3"}
    assert isinstance(result, PostListResponse)
    assert result.posts[0].queue_rank is None


def test_claim_post_sends_defaults_and_parses_claim(capture: RequestCapture) -> None:
    client = make_client(capture.handler(httpx2.Response(200, json=CLAIM)))
    result = client.claim_post("feedback", 7)
    request = capture.requests[0]
    assert_request(request, "POST", "/api/v1/boards/feedback/posts/7/claim")
    assert json.loads(request.content) == {"ttl_seconds": 3600, "agent_label": None}
    assert isinstance(result, PostClaimResponse)
    assert result.post_id == 7
    assert result.agent_label == "overnight-agent"


def test_claim_post_sends_ttl_and_label(capture: RequestCapture) -> None:
    client = make_client(capture.handler(httpx2.Response(200, json=CLAIM)))
    client.claim_post(
        "feedback",
        7,
        ClaimPostRequest(ttl_seconds=7200, agent_label="overnight-agent"),
    )
    assert json.loads(capture.requests[0].content) == {
        "ttl_seconds": 7200,
        "agent_label": "overnight-agent",
    }


def test_claim_request_validates_ttl_bounds() -> None:
    with pytest.raises(ValidationError):
        ClaimPostRequest(ttl_seconds=0)
    with pytest.raises(ValidationError):
        ClaimPostRequest(ttl_seconds=86401)


def test_release_post_accepts_empty_204(capture: RequestCapture) -> None:
    client = make_client(capture.handler(httpx2.Response(204)))
    assert client.release_post("feedback", 7) is None
    assert_request(
        capture.requests[0], "DELETE", "/api/v1/boards/feedback/posts/7/claim"
    )


def test_add_evidence_sends_typed_body_and_parses_post(
    capture: RequestCapture,
) -> None:
    evidence = [
        {
            "kind": "pr",
            "ref": "https://github.com/acme/app/pull/12",
            "label": "PR #12",
            "added_at": NOW,
            "key": "ledger:run-42:done:0:pr",
        }
    ]
    client = make_client(
        capture.handler(
            httpx2.Response(201, json={**POST, "implementation_evidence": evidence})
        )
    )
    result = client.add_evidence(
        "feedback",
        7,
        AddEvidenceRequest(
            kind="pr",
            ref="https://github.com/acme/app/pull/12",
            label="PR #12",
            action_key="ledger:run-42:done:0:pr",
        ),
    )
    request = capture.requests[0]
    assert_request(request, "POST", "/api/v1/boards/feedback/posts/7/evidence")
    assert json.loads(request.content) == {
        "kind": "pr",
        "ref": "https://github.com/acme/app/pull/12",
        "label": "PR #12",
        "action_key": "ledger:run-42:done:0:pr",
    }
    assert isinstance(result, PostPublic)
    assert result.implementation_evidence[0].kind == "pr"
    assert result.implementation_evidence[0].label == "PR #12"
    assert result.implementation_evidence[0].key == "ledger:run-42:done:0:pr"


def test_propose_status_sends_typed_body_and_parses_proposal(
    capture: RequestCapture,
) -> None:
    proposal = {
        "status": "shipped",
        "note": "Merged in abc1234; please verify.",
        "proposed_at": NOW,
        "proposed_by_api_key_id": 3,
        "action_key": "ledger:run-42:review:0:proposal",
    }
    client = make_client(
        capture.handler(httpx2.Response(200, json={**POST, "proposal": proposal}))
    )
    result = client.propose_status(
        "feedback",
        7,
        ProposeStatusRequest(
            status="shipped",
            note="Merged in abc1234; please verify.",
            action_key="ledger:run-42:review:0:proposal",
        ),
    )
    request = capture.requests[0]
    assert_request(request, "POST", "/api/v1/boards/feedback/posts/7/propose-status")
    assert json.loads(request.content) == {
        "status": "shipped",
        "note": "Merged in abc1234; please verify.",
        "action_key": "ledger:run-42:review:0:proposal",
    }
    assert isinstance(result, PostPublic)
    assert result.status == "open"  # the post is untouched until confirmed
    assert result.proposal is not None
    assert result.proposal.status == "shipped"
    assert result.proposal.proposed_by_api_key_id == 3
    assert result.proposal.action_key == "ledger:run-42:review:0:proposal"


def test_propose_status_request_validates_status_and_note() -> None:
    with pytest.raises(ValidationError):
        ProposeStatusRequest(status="done")  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        ProposeStatusRequest(status="shipped", note="x" * 5001)


def test_evidence_request_validates_kind_and_ref() -> None:
    with pytest.raises(ValidationError):
        AddEvidenceRequest(kind="screenshot", ref="x")  # type: ignore[arg-type]
    with pytest.raises(ValidationError):
        AddEvidenceRequest(kind="commit", ref="")


def test_patch_request_carries_queue_rank_and_evidence(
    capture: RequestCapture,
) -> None:
    client = make_client(
        capture.handler(httpx2.Response(200, json={**POST, "queue_rank": 2}))
    )
    result = client.update_post(
        "feedback",
        7,
        ApiPostPatchRequest(queue_rank=2, notify_voters=False),
    )
    assert json.loads(capture.requests[0].content) == {
        "queue_rank": 2,
        "notify_voters": False,
    }
    assert result.queue_rank == 2


def test_list_comments_parses_populated_nested_attachments(
    capture: RequestCapture,
) -> None:
    payload: dict[str, JsonValue] = {
        "comments": [
            {
                "id": 11,
                "body": "A detailed reply",
                "is_admin": True,
                "hidden": False,
                "vote_count": 4,
                "voter_has_voted": True,
                "reaction_counts": {"thumbs_up": 2},
                "own_reactions": ["thumbs_up"],
                "voter_blocked": False,
                "parent_comment_id": None,
                "created_at": NOW,
                "attachments": [
                    {
                        "id": 19,
                        "url": "https://cdn.example/comment-image.png",
                        "content_type": "image/png",
                    }
                ],
                "replies": [],
            }
        ]
    }
    client = make_client(capture.handler(httpx2.Response(200, json=payload)))

    result = client.list_comments("feedback", 7)

    comment = result.comments[0]
    attachment = comment.attachments[0]
    assert comment.id == 11
    assert comment.body == "A detailed reply"
    assert comment.reaction_counts == {"thumbs_up": 2}
    assert comment.own_reactions == ["thumbs_up"]
    assert attachment.id == 19
    assert attachment.url == "https://cdn.example/comment-image.png"
    assert attachment.content_type == "image/png"


def test_get_changelog_sends_pagination(capture: RequestCapture) -> None:
    client = make_client(
        capture.handler(httpx2.Response(200, json={"posts": [POST], "total": 1}))
    )
    result = client.get_changelog("feedback", limit=10, offset=20)
    request = capture.requests[0]
    assert_request(request, "GET", "/api/v1/boards/feedback/changelog")
    assert dict(request.url.params) == {"limit": "10", "offset": "20"}
    assert isinstance(result, PostListResponse)


def test_get_ship_stats_sends_period(capture: RequestCapture) -> None:
    payload: dict[str, JsonValue] = {
        "period": "week",
        "period_label": "This week",
        "shipped_count": 1,
        "voter_count": 3,
        "posts": [PostPublic.model_validate(POST).model_dump(mode="json")],
    }
    client = make_client(capture.handler(httpx2.Response(200, json=payload)))
    result = client.get_ship_stats("feedback", period="week")
    request = capture.requests[0]
    assert_request(request, "GET", "/api/v1/boards/feedback/ship-stats")
    assert dict(request.url.params) == {"period": "week"}
    assert isinstance(result, ShipStatsResponse)


def test_get_analytics_sends_period(capture: RequestCapture) -> None:
    payload: dict[str, JsonValue] = {
        "period": "90d",
        "totals": {"posts": 1, "votes": 3, "comments": 0, "voters": 2},
        "status_breakdown": {
            "open": 1,
            "planned": 0,
            "in_progress": 0,
            "shipped": 0,
            "declined": 0,
        },
        "posts_over_time": [],
        "votes_over_time": [],
        "top_requests": [],
        "ship_velocity": {
            "shipped_total": 0,
            "shipped_per_week": 0.0,
            "shipped_per_month": 0.0,
        },
        "engagement": {"comments_per_post": 0.0, "posts_with_votes_percent": 100.0},
    }
    client = make_client(capture.handler(httpx2.Response(200, json=payload)))
    result = client.get_analytics("feedback", period="90d")
    request = capture.requests[0]
    assert_request(request, "GET", "/api/v1/boards/feedback/analytics")
    assert dict(request.url.params) == {"period": "90d"}
    assert isinstance(result, BoardAnalyticsResponse)


def test_get_analytics_parses_populated_buckets(capture: RequestCapture) -> None:
    payload: dict[str, JsonValue] = {
        "period": "30d",
        "totals": {"posts": 2, "votes": 5, "comments": 1, "voters": 4},
        "status_breakdown": {
            "open": 1,
            "planned": 1,
            "in_progress": 0,
            "shipped": 0,
            "declined": 0,
        },
        "posts_over_time": [{"date": "2026-07-09", "post_count": 2}],
        "votes_over_time": [{"date": "2026-07-09", "vote_count": 5}],
        "top_requests": [
            {
                "id": 7,
                "title": "Dark mode",
                "status": "planned",
                "vote_count": 5,
                "comment_count": 1,
                "created_at": NOW,
                "shipped_at": None,
            }
        ],
        "ship_velocity": {
            "shipped_total": 0,
            "shipped_per_week": 0.0,
            "shipped_per_month": 0.0,
        },
        "engagement": {"comments_per_post": 0.5, "posts_with_votes_percent": 100.0},
    }
    client = make_client(capture.handler(httpx2.Response(200, json=payload)))

    result = client.get_analytics("feedback", period="30d")

    assert result.posts_over_time[0].date == "2026-07-09"
    assert result.posts_over_time[0].post_count == 2
    assert result.votes_over_time[0].date == "2026-07-09"
    assert result.votes_over_time[0].vote_count == 5
    assert result.top_requests[0].id == 7
    assert result.top_requests[0].status == "planned"
    assert result.top_requests[0].comment_count == 1
