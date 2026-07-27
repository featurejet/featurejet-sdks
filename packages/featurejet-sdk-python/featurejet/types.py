from __future__ import annotations

from datetime import datetime
from typing import Annotated, ClassVar, Literal, TypeAlias

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints

JsonObject: TypeAlias = dict[str, JsonValue]
PostStatus: TypeAlias = Literal["open", "planned", "in_progress", "shipped", "declined"]
PostSort: TypeAlias = Literal["top", "new"]
EvidenceKind: TypeAlias = Literal["branch", "commit", "pr", "transcript", "url"]
ShipStatsPeriod: TypeAlias = Literal["week", "month"]
AnalyticsPeriod: TypeAlias = Literal["30d", "90d"]
ApiTagName: TypeAlias = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=50),
]
ActionKey: TypeAlias = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=255),
]


class FeatureJetModel(BaseModel):
    model_config: ClassVar[ConfigDict] = ConfigDict(frozen=True)


class Attachment(FeatureJetModel):
    id: int
    url: str
    content_type: str


class Tag(FeatureJetModel):
    id: int
    name: str
    slug: str
    color: str | None = None


class BoardAdmin(FeatureJetModel):
    id: int
    slug: str
    name: str
    description: str
    welcome_message: str
    published: bool
    created_at: datetime
    logo_url: str | None = None


class BoardListResponse(FeatureJetModel):
    boards: list[BoardAdmin]


class BoardCreateRequest(FeatureJetModel):
    slug: str = Field(min_length=1, max_length=63)
    name: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=2000)


class ApiPostCreateRequest(FeatureJetModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(default="", max_length=10000)
    status: PostStatus = "open"
    tags: list[ApiTagName] = Field(default_factory=list, max_length=20)
    pinned: bool = False


class EvidenceItem(FeatureJetModel):
    kind: EvidenceKind
    ref: str
    label: str | None = None
    added_at: datetime
    key: ActionKey | None = None


class EvidenceItemInput(FeatureJetModel):
    # PATCH full-replacement input; added_at is optional (the server stamps
    # missing values and preserves supplied ones).
    kind: EvidenceKind
    ref: str = Field(min_length=1, max_length=1000)
    label: str | None = Field(default=None, min_length=1, max_length=200)
    added_at: datetime | None = None
    key: ActionKey | None = None


class AddEvidenceRequest(FeatureJetModel):
    kind: EvidenceKind
    ref: str = Field(min_length=1, max_length=1000)
    label: str | None = Field(default=None, min_length=1, max_length=200)
    action_key: ActionKey | None = None


class PostClaim(FeatureJetModel):
    agent_label: str | None = None
    claimed_at: datetime
    expires_at: datetime


class PostClaimResponse(PostClaim):
    post_id: int


class ClaimPostRequest(FeatureJetModel):
    ttl_seconds: int = Field(default=3600, ge=1, le=86400)
    agent_label: str | None = Field(default=None, min_length=1, max_length=120)


class PostProposal(FeatureJetModel):
    # The pending status proposal on a post (developer-API responses only;
    # public board reads never carry proposals).
    status: PostStatus
    note: str | None = None
    proposed_at: datetime
    proposed_by_api_key_id: int
    action_key: ActionKey | None = None


class ProposeStatusRequest(FeatureJetModel):
    status: PostStatus
    note: str | None = Field(default=None, min_length=1, max_length=5000)
    action_key: ActionKey | None = None


class ApiPostPatchRequest(FeatureJetModel):
    title: str | None = Field(default=None, min_length=1, max_length=200)
    body: str | None = Field(default=None, max_length=10000)
    status: PostStatus | None = None
    tags: list[ApiTagName] | None = Field(default=None, max_length=20)
    pinned: bool | None = None
    queue_rank: int | None = None
    implementation_evidence: list[EvidenceItemInput] | None = Field(
        default=None, max_length=50
    )
    notify_voters: bool = True


class ApiCommentCreateRequest(FeatureJetModel):
    body: str = Field(min_length=1, max_length=5000)
    parent_comment_id: int | None = None


class PostPublic(FeatureJetModel):
    id: int
    title: str
    body: str
    status: PostStatus
    vote_count: int
    voter_has_voted: bool = False
    following: bool = False
    is_admin: bool
    hidden: bool = False
    pinned: bool = False
    roadmap_estimate: str | None = None
    shipped_at: datetime | None = None
    created_at: datetime
    # Agent-operability surface (API >= Tier 1): owner queue position,
    # public implementation evidence, and the org's active claim (developer
    # API responses only; public board reads leave it None).
    queue_rank: int | None = None
    implementation_evidence: list[EvidenceItem] = Field(default_factory=list)
    claim: PostClaim | None = None
    # Pending status proposal (API >= Tier 2); developer-API responses only.
    proposal: PostProposal | None = None
    attachments: list[Attachment] = Field(default_factory=list)
    tags: list[Tag] = Field(default_factory=list)


class PostListResponse(FeatureJetModel):
    posts: list[PostPublic]
    total: int


class VoteListResponse(FeatureJetModel):
    post_id: int
    vote_count: int


class Comment(FeatureJetModel):
    id: int
    body: str
    is_admin: bool
    hidden: bool = False
    vote_count: int
    voter_has_voted: bool = False
    reaction_counts: dict[str, int] = Field(default_factory=dict)
    own_reactions: list[str] = Field(default_factory=list)
    voter_blocked: bool = False
    parent_comment_id: int | None
    created_at: datetime
    attachments: list[Attachment] = Field(default_factory=list)
    replies: list[Comment] = Field(default_factory=list)


class CommentListResponse(FeatureJetModel):
    comments: list[Comment]


class ShipStatsResponse(FeatureJetModel):
    period: ShipStatsPeriod
    period_label: str
    shipped_count: int
    voter_count: int
    posts: list[PostPublic]


class AnalyticsTotals(FeatureJetModel):
    posts: int
    votes: int
    comments: int
    voters: int


class AnalyticsStatusBreakdown(FeatureJetModel):
    open: int
    planned: int
    in_progress: int
    shipped: int
    declined: int


class PostTimeBucket(FeatureJetModel):
    date: str
    post_count: int


class VoteTimeBucket(FeatureJetModel):
    date: str
    vote_count: int


class TopRequestMetric(FeatureJetModel):
    id: int
    title: str
    status: PostStatus
    vote_count: int
    comment_count: int
    created_at: datetime
    shipped_at: datetime | None


class ShipVelocity(FeatureJetModel):
    shipped_total: int
    shipped_per_week: float
    shipped_per_month: float


class EngagementMetrics(FeatureJetModel):
    comments_per_post: float
    posts_with_votes_percent: float


class BoardAnalyticsResponse(FeatureJetModel):
    period: AnalyticsPeriod
    totals: AnalyticsTotals
    status_breakdown: AnalyticsStatusBreakdown
    posts_over_time: list[PostTimeBucket]
    votes_over_time: list[VoteTimeBucket]
    top_requests: list[TopRequestMetric]
    ship_velocity: ShipVelocity
    engagement: EngagementMetrics


class ErrorDetail(FeatureJetModel):
    code: str
    message: str


class ErrorEnvelope(FeatureJetModel):
    error: ErrorDetail
