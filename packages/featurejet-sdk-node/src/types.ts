export type PostStatus = "open" | "planned" | "in_progress" | "shipped" | "declined"
export type PostSort = "top" | "new"
export type EvidenceKind = "branch" | "commit" | "pr" | "transcript" | "url"
export type ShipStatsPeriod = "week" | "month"
export type AnalyticsPeriod = "30d" | "90d"

export interface FeatureJetClientOptions {
  readonly baseUrl?: string
  readonly apiKey: string
  readonly timeoutMs?: number
  readonly fetch?: typeof fetch
}

export interface Attachment {
  readonly id: number
  readonly url: string
  readonly content_type: string
}

export interface Tag {
  readonly id: number
  readonly name: string
  readonly slug: string
  readonly color: string | null
}

export interface BoardAdmin {
  readonly id: number
  readonly slug: string
  readonly name: string
  readonly description: string
  readonly welcome_message: string
  readonly published: boolean
  readonly created_at: string
  readonly logo_url: string | null
}

export interface BoardListResponse {
  readonly boards: readonly BoardAdmin[]
}

export interface BoardCreateRequest {
  readonly slug: string
  readonly name: string
  readonly description?: string
}

export interface ApiPostCreateRequest {
  readonly title: string
  readonly body?: string
  readonly status?: PostStatus
  readonly tags?: readonly string[]
  readonly pinned?: boolean
}

export interface EvidenceItem {
  readonly kind: EvidenceKind
  readonly ref: string
  readonly label: string | null
  readonly added_at: string
  readonly key?: string
}

/** PATCH full-replacement input; omit added_at to have the server stamp it. */
export interface EvidenceItemInput {
  readonly kind: EvidenceKind
  readonly ref: string
  readonly label?: string | null
  readonly added_at?: string | null
  readonly key?: string | null
}

export interface AddEvidenceRequest {
  readonly kind: EvidenceKind
  readonly ref: string
  readonly label?: string | null
  /** Stable bridge action identity; retries with the same payload are no-ops. */
  readonly actionKey?: string
}

export interface PostClaim {
  readonly agent_label: string | null
  readonly claimed_at: string
  readonly expires_at: string
}

export interface PostClaimResponse extends PostClaim {
  readonly post_id: number
}

export interface ClaimPostRequest {
  /** Lease length in seconds; server default 3600, max 86400. */
  readonly ttl_seconds?: number
  readonly agent_label?: string | null
}

/** Pending status proposal on a post (developer-API responses only). */
export interface PostProposal {
  readonly status: PostStatus
  readonly note: string | null
  readonly proposed_at: string
  readonly proposed_by_api_key_id: number
  readonly action_key?: string
}

export interface ProposeStatusRequest {
  readonly status: PostStatus
  readonly note?: string | null
  /** Stable bridge action identity retained after human resolution. */
  readonly actionKey?: string
}

export interface ApiPostPatchRequest {
  readonly title?: string
  readonly body?: string
  readonly status?: PostStatus
  readonly tags?: readonly string[]
  readonly pinned?: boolean
  /** Owner-curated queue position (lower = sooner); null clears the rank. */
  readonly queue_rank?: number | null
  /** Full replacement of the post's evidence list ([] clears). */
  readonly implementation_evidence?: readonly EvidenceItemInput[]
  readonly notify_voters?: boolean
}

export interface ApiCommentCreateRequest {
  readonly body: string
  readonly parent_comment_id?: number | null
}

export interface PostPublic {
  readonly id: number
  readonly title: string
  readonly body: string
  readonly status: PostStatus
  readonly vote_count: number
  readonly voter_has_voted: boolean
  readonly following: boolean
  readonly is_admin: boolean
  readonly hidden: boolean
  readonly pinned: boolean
  readonly roadmap_estimate: string | null
  readonly shipped_at: string | null
  readonly created_at: string
  /** Owner-curated queue position (lower = sooner); null when unranked. */
  readonly queue_rank: number | null
  /** Public implementation evidence rendered on the post page. */
  readonly implementation_evidence: readonly EvidenceItem[]
  /** Active claim; populated on developer-API responses only. */
  readonly claim: PostClaim | null
  /** Pending status proposal; populated on developer-API responses only. */
  readonly proposal: PostProposal | null
  readonly attachments: readonly Attachment[]
  readonly tags: readonly Tag[]
}

export interface PostListResponse {
  readonly posts: readonly PostPublic[]
  readonly total: number
}

export interface VoteListResponse {
  readonly post_id: number
  readonly vote_count: number
}

export interface Comment {
  readonly id: number
  readonly body: string
  readonly is_admin: boolean
  readonly hidden: boolean
  readonly vote_count: number
  readonly voter_has_voted: boolean
  readonly reaction_counts: Readonly<Record<string, number>>
  readonly own_reactions: readonly string[]
  readonly voter_blocked: boolean
  readonly parent_comment_id: number | null
  readonly created_at: string
  readonly attachments: readonly Attachment[]
  readonly replies: readonly Comment[]
}

export interface CommentListResponse {
  readonly comments: readonly Comment[]
}

export interface ShipStatsResponse {
  readonly period: ShipStatsPeriod
  readonly period_label: string
  readonly shipped_count: number
  readonly voter_count: number
  readonly posts: readonly PostPublic[]
}

export interface AnalyticsTotals {
  readonly posts: number
  readonly votes: number
  readonly comments: number
  readonly voters: number
}

export interface AnalyticsStatusBreakdown {
  readonly open: number
  readonly planned: number
  readonly in_progress: number
  readonly shipped: number
  readonly declined: number
}

export interface PostTimeBucket {
  readonly date: string
  readonly post_count: number
}

export interface VoteTimeBucket {
  readonly date: string
  readonly vote_count: number
}

export interface TopRequestMetric {
  readonly id: number
  readonly title: string
  readonly status: PostStatus
  readonly vote_count: number
  readonly comment_count: number
  readonly created_at: string
  readonly shipped_at: string | null
}

export interface ShipVelocity {
  readonly shipped_total: number
  readonly shipped_per_week: number
  readonly shipped_per_month: number
}

export interface EngagementMetrics {
  readonly comments_per_post: number
  readonly posts_with_votes_percent: number
}

export interface BoardAnalyticsResponse {
  readonly period: AnalyticsPeriod
  readonly totals: AnalyticsTotals
  readonly status_breakdown: AnalyticsStatusBreakdown
  readonly posts_over_time: readonly PostTimeBucket[]
  readonly votes_over_time: readonly VoteTimeBucket[]
  readonly top_requests: readonly TopRequestMetric[]
  readonly ship_velocity: ShipVelocity
  readonly engagement: EngagementMetrics
}

export interface ListPostsOptions {
  readonly status?: PostStatus
  readonly q?: string
  readonly tag?: string
  readonly sort?: PostSort
  readonly limit?: number
  readonly offset?: number
}

export interface PaginationOptions {
  readonly limit?: number
  readonly offset?: number
}

export interface QueueOptions {
  readonly limit?: number
}

export interface ShipStatsOptions {
  readonly period?: ShipStatsPeriod
}

export interface AnalyticsOptions {
  readonly period?: AnalyticsPeriod
}
