# FeatureJet Python SDK

Official synchronous Python client for the FeatureJet public developer API.

## Install

```bash
pip install featurejet
```

## Quickstart

API keys are minted in the FeatureJet dashboard and begin with `fj_live_`.
The SDK sends the key as an `Authorization: Bearer` header.

```python
from featurejet import (
    ApiPostCreateRequest,
    FeatureJetClient,
    FeatureJetClientConfig,
)

with FeatureJetClient(
    FeatureJetClientConfig(api_key="fj_live_REPLACE_ME"),
) as client:
    posts = client.list_posts("feedback", limit=25, offset=0)
    for post in posts.posts:
        print(post.title, post.vote_count)

    created = client.create_post(
        "feedback",
        ApiPostCreateRequest(
            title="Dark mode",
            body="Please add a system theme",
            tags=["UI"],
        ),
    )
    print(created.id)
```

The default base URL is `https://api.featurejet.com`. Configure a different
host by passing `base_url` to `FeatureJetClientConfig`.

## Endpoints

| API endpoint | SDK method |
| --- | --- |
| `GET /api/v1/boards` | `list_boards()` |
| `GET /api/v1/boards/{slug}` | `get_board(slug)` |
| `POST /api/v1/boards` | `create_board(request)` |
| `POST /api/v1/boards/{slug}/publish` | `publish_board(slug)` |
| `POST /api/v1/boards/{slug}/unpublish` | `unpublish_board(slug)` |
| `GET /api/v1/boards/{slug}/posts` | `list_posts(slug, ...)` |
| `POST /api/v1/boards/{slug}/posts` | `create_post(slug, request)` |
| `GET /api/v1/boards/{slug}/posts/{id}` | `get_post(slug, post_id)` |
| `PATCH /api/v1/boards/{slug}/posts/{id}` | `update_post(slug, post_id, request)` |
| `DELETE /api/v1/boards/{slug}/posts/{id}` | `delete_post(slug, post_id)` |
| `GET /api/v1/boards/{slug}/posts/{id}/votes` | `list_votes(slug, post_id)` |
| `GET /api/v1/boards/{slug}/posts/{id}/comments` | `list_comments(slug, post_id)` |
| `POST /api/v1/boards/{slug}/posts/{id}/comments` | `create_comment(slug, post_id, request)` |
| `GET /api/v1/boards/{slug}/queue` | `get_queue(slug, ...)` |
| `POST /api/v1/boards/{slug}/posts/{id}/claim` | `claim_post(slug, post_id, request?)` |
| `DELETE /api/v1/boards/{slug}/posts/{id}/claim` | `release_post(slug, post_id)` |
| `POST /api/v1/boards/{slug}/posts/{id}/evidence` | `add_evidence(slug, post_id, request)` |
| `POST /api/v1/boards/{slug}/posts/{id}/propose-status` | `propose_status(slug, post_id, request)` |
| `GET /api/v1/boards/{slug}/roadmap` | `get_roadmap(slug)` |
| `GET /api/v1/boards/{slug}/changelog` | `get_changelog(slug, ...)` |
| `GET /api/v1/boards/{slug}/ship-stats` | `get_ship_stats(slug, ...)` |
| `GET /api/v1/boards/{slug}/analytics` | `get_analytics(slug, ...)` |

That is every public API operation except the read-only webhook listing
(`GET /api/v1/webhooks`), which has no SDK method yet.

`publish_board` is entitlement-gated exactly as the dashboard is: an
organization without an active subscription gets `403 subscription_required`.
`propose_status` records a *pending* proposal — nothing changes on the public
board and no voter is emailed until a human confirms it from the dashboard.

For at-least-once delivery, reuse the optional `action_key` on every
`add_evidence` or `propose_status` retry. Identical keyed retries return the
existing state, including after a proposal has been accepted or rejected.

Pagination is explicit: `list_posts` and `get_changelog` accept `limit` and
`offset`. The API defaults to 100 results and permits at most 500.

## Errors and rate limits

API error envelopes raise `FeatureJetApiError`. HTTP 429 responses raise the
`FeatureJetRateLimitError` subclass; its `retry_after` attribute contains the
integer `Retry-After` value when the response includes one. The public API is
limited to 120 requests per minute per API key. The SDK does not retry requests
automatically.
