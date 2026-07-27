import { FeatureJetConfigurationError } from "./errors.js"
import { HttpTransport, type RequestSpec } from "./http.js"
import type {
  AddEvidenceRequest,
  AnalyticsOptions,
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
  FeatureJetClientOptions,
  ListPostsOptions,
  PaginationOptions,
  PostClaimResponse,
  PostListResponse,
  PostPublic,
  ProposeStatusRequest,
  QueueOptions,
  ShipStatsOptions,
  ShipStatsResponse,
  VoteListResponse,
} from "./types.js"

const defaultBaseUrl = "https://api.featurejet.com"
const defaultTimeoutMs = 10_000

export class FeatureJetClient {
  readonly #http: HttpTransport

  constructor(options: FeatureJetClientOptions) {
    validateOptions(options)
    this.#http = new HttpTransport({
      baseUrl: normalizeBaseUrl(options.baseUrl ?? defaultBaseUrl),
      apiKey: options.apiKey,
      timeoutMs: options.timeoutMs ?? defaultTimeoutMs,
      fetch: options.fetch ?? globalThis.fetch,
    })
  }

  async listBoards(): Promise<BoardListResponse> {
    return this.request({ method: "GET", path: "/api/v1/boards" })
  }

  async getBoard(slug: string): Promise<BoardAdmin> {
    return this.request({ method: "GET", path: `/api/v1/boards/${segment(slug)}` })
  }

  async createBoard(request: BoardCreateRequest): Promise<BoardAdmin> {
    return this.request({ method: "POST", path: "/api/v1/boards", body: request })
  }

  /**
   * Publish a board so it serves at its public URL.
   *
   * OFF BY DEFAULT on the server. Taking a board public is a human decision,
   * so unless the FeatureJet deployment has opted in this returns a 403
   * `publish_disabled` and the owner publishes from the dashboard. Where it
   * is enabled it requires a `write`/`admin` key AND an active subscription:
   * an unentitled org gets a 403 `subscription_required`.
   */
  async publishBoard(slug: string): Promise<BoardAdmin> {
    return this.request({ method: "POST", path: `/api/v1/boards/${segment(slug)}/publish` })
  }

  /** Return a board to draft. Nothing is deleted; publish it to restore. */
  async unpublishBoard(slug: string): Promise<BoardAdmin> {
    return this.request({
      method: "POST",
      path: `/api/v1/boards/${segment(slug)}/unpublish`,
    })
  }

  async listPosts(slug: string, options: ListPostsOptions = {}): Promise<PostListResponse> {
    const query: Record<string, string> = {
      sort: options.sort ?? "top",
      limit: String(options.limit ?? 100),
      offset: String(options.offset ?? 0),
    }
    addOptionalQuery(query, "status", options.status)
    addOptionalQuery(query, "q", options.q)
    addOptionalQuery(query, "tag", options.tag)
    return this.request({ method: "GET", path: `/api/v1/boards/${segment(slug)}/posts`, query })
  }

  async createPost(slug: string, request: ApiPostCreateRequest): Promise<PostPublic> {
    return this.request({
      method: "POST",
      path: `/api/v1/boards/${segment(slug)}/posts`,
      body: {
        title: request.title,
        body: request.body ?? "",
        status: request.status ?? "open",
        tags: request.tags ?? [],
        pinned: request.pinned ?? false,
      },
    })
  }

  async getPost(slug: string, postId: number): Promise<PostPublic> {
    return this.request({ method: "GET", path: postPath(slug, postId) })
  }

  async updatePost(
    slug: string,
    postId: number,
    request: ApiPostPatchRequest,
  ): Promise<PostPublic> {
    return this.request({ method: "PATCH", path: postPath(slug, postId), body: request })
  }

  async deletePost(slug: string, postId: number): Promise<void> {
    await this.#http.send({ method: "DELETE", path: postPath(slug, postId) })
  }

  async listVotes(slug: string, postId: number): Promise<VoteListResponse> {
    return this.request({ method: "GET", path: `${postPath(slug, postId)}/votes` })
  }

  async listComments(slug: string, postId: number): Promise<CommentListResponse> {
    return this.request({ method: "GET", path: `${postPath(slug, postId)}/comments` })
  }

  async createComment(
    slug: string,
    postId: number,
    request: ApiCommentCreateRequest,
  ): Promise<Comment> {
    return this.request({
      method: "POST",
      path: `${postPath(slug, postId)}/comments`,
      body: {
        body: request.body,
        parent_comment_id: request.parent_comment_id ?? null,
      },
    })
  }

  /** Top UNCLAIMED posts in the board owner's curated build order. */
  async getQueue(slug: string, options: QueueOptions = {}): Promise<PostListResponse> {
    const query: Record<string, string> = {}
    if (options.limit !== undefined) query["limit"] = String(options.limit)
    return this.request({ method: "GET", path: `/api/v1/boards/${segment(slug)}/queue`, query })
  }

  /**
   * Atomically claim (or extend) the lease on a post before working it.
   * Rejects with a 409 FeatureJetApiError when another key holds a live claim.
   */
  async claimPost(
    slug: string,
    postId: number,
    request: ClaimPostRequest = {},
  ): Promise<PostClaimResponse> {
    return this.request({ method: "POST", path: `${postPath(slug, postId)}/claim`, body: request })
  }

  /** Release a post's claim (idempotent for the holder; 409 otherwise). */
  async releasePost(slug: string, postId: number): Promise<void> {
    await this.#http.send({ method: "DELETE", path: `${postPath(slug, postId)}/claim` })
  }

  /** Append one implementation-evidence item (rendered on the public post page). */
  async addEvidence(
    slug: string,
    postId: number,
    request: AddEvidenceRequest,
  ): Promise<PostPublic> {
    return this.request({
      method: "POST",
      path: `${postPath(slug, postId)}/evidence`,
      body: {
        kind: request.kind,
        ref: request.ref,
        label: request.label ?? null,
        ...(request.actionKey === undefined ? {} : { action_key: request.actionKey }),
      },
    })
  }

  /**
   * Propose a status change for the board owner to confirm. Nothing changes
   * on the public board until a human confirms from the dashboard; a new
   * proposal replaces any pending one. Works with propose-scoped keys
   * (which cannot flip status directly).
   */
  async proposeStatus(
    slug: string,
    postId: number,
    request: ProposeStatusRequest,
  ): Promise<PostPublic> {
    return this.request({
      method: "POST",
      path: `${postPath(slug, postId)}/propose-status`,
      body: {
        status: request.status,
        note: request.note ?? null,
        ...(request.actionKey === undefined ? {} : { action_key: request.actionKey }),
      },
    })
  }

  async getRoadmap(slug: string): Promise<PostListResponse> {
    return this.request({ method: "GET", path: `/api/v1/boards/${segment(slug)}/roadmap` })
  }

  async getChangelog(slug: string, options: PaginationOptions = {}): Promise<PostListResponse> {
    return this.request({
      method: "GET",
      path: `/api/v1/boards/${segment(slug)}/changelog`,
      query: { limit: String(options.limit ?? 100), offset: String(options.offset ?? 0) },
    })
  }

  async getShipStats(slug: string, options: ShipStatsOptions = {}): Promise<ShipStatsResponse> {
    return this.request({
      method: "GET",
      path: `/api/v1/boards/${segment(slug)}/ship-stats`,
      query: { period: options.period ?? "month" },
    })
  }

  async getAnalytics(
    slug: string,
    options: AnalyticsOptions = {},
  ): Promise<BoardAnalyticsResponse> {
    return this.request({
      method: "GET",
      path: `/api/v1/boards/${segment(slug)}/analytics`,
      query: { period: options.period ?? "30d" },
    })
  }

  private async request<ResponseT>(spec: RequestSpec): Promise<ResponseT> {
    return this.#http.request(spec)
  }
}

function validateOptions(options: FeatureJetClientOptions): void {
  if (options.apiKey.trim() === "") throw new FeatureJetConfigurationError("apiKey")
  if (
    options.timeoutMs !== undefined &&
    (!Number.isFinite(options.timeoutMs) || options.timeoutMs <= 0)
  ) {
    throw new FeatureJetConfigurationError("timeoutMs")
  }
  try {
    new URL(options.baseUrl ?? defaultBaseUrl)
  } catch {
    throw new FeatureJetConfigurationError("baseUrl")
  }
}

function normalizeBaseUrl(baseUrl: string): string {
  return baseUrl.replace(/\/+$/, "")
}

function segment(value: string): string {
  return encodeURIComponent(value)
}

function postPath(slug: string, postId: number): string {
  return `/api/v1/boards/${segment(slug)}/posts/${postId}`
}

function addOptionalQuery(query: Record<string, string>, key: string, value?: string): void {
  if (value !== undefined) query[key] = value
}
