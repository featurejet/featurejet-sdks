import { describe, expect, it, vi } from "vitest"
import { FeatureJetClient } from "../src/index.js"

const apiKey = "fj_live_test_secret"

type RecordedRequest = {
  readonly url: URL
  readonly init: RequestInit
}

function jsonResponse(body: unknown, status = 200, headers?: HeadersInit): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json", ...headers },
  })
}

function recordingFetch(response: Response): {
  readonly fetch: typeof fetch
  readonly requests: readonly RecordedRequest[]
} {
  const requests: RecordedRequest[] = []
  const fetchMock = vi.fn(async (input: string | URL | Request, init?: RequestInit) => {
    requests.push({ url: new URL(input.toString()), init: init ?? {} })
    return response
  })
  return { fetch: fetchMock, requests }
}

function clientWith(response: Response): {
  readonly client: FeatureJetClient
  readonly requests: readonly RecordedRequest[]
} {
  const fake = recordingFetch(response)
  return {
    client: new FeatureJetClient({
      baseUrl: "https://example.test/",
      apiKey,
      fetch: fake.fetch,
    }),
    requests: fake.requests,
  }
}

function onlyRequest(requests: readonly RecordedRequest[]): RecordedRequest {
  expect(requests).toHaveLength(1)
  const request = requests[0]
  if (request === undefined) throw new TypeError("expected one request")
  return request
}

function expectRequest(
  request: RecordedRequest,
  method: string,
  path: string,
  query: Record<string, string> = {},
): void {
  expect(request.init.method).toBe(method)
  expect(request.url.pathname).toBe(path)
  expect(Object.fromEntries(request.url.searchParams)).toStrictEqual(query)
  expect(new Headers(request.init.headers).get("Authorization")).toBe(`Bearer ${apiKey}`)
}

const post = {
  id: 42,
  title: "Dark mode",
  body: "Please add it",
  status: "planned",
  vote_count: 7,
  voter_has_voted: false,
  following: false,
  is_admin: true,
  hidden: false,
  pinned: true,
  roadmap_estimate: "Q3",
  shipped_at: null,
  created_at: "2026-07-10T12:00:00Z",
  attachments: [{ id: 9, url: "https://cdn.example/post.png", content_type: "image/png" }],
  tags: [{ id: 3, name: "UI", slug: "ui", color: "#123456" }],
}

describe("FeatureJetClient request surface", () => {
  it("listBoards sends GET /api/v1/boards", async () => {
    const fixture = { boards: [] }
    const { client, requests } = clientWith(jsonResponse(fixture))
    await expect(client.listBoards()).resolves.toStrictEqual(fixture)
    expectRequest(onlyRequest(requests), "GET", "/api/v1/boards")
  })

  it("getBoard encodes the slug", async () => {
    const fixture = {
      id: 1,
      slug: "my board",
      name: "Board",
      description: "",
      welcome_message: "",
      published: true,
      created_at: "2026-07-10T12:00:00Z",
      logo_url: null,
    }
    const { client, requests } = clientWith(jsonResponse(fixture))
    await expect(client.getBoard("my board")).resolves.toStrictEqual(fixture)
    expectRequest(onlyRequest(requests), "GET", "/api/v1/boards/my%20board")
  })

  it("createBoard sends the request body", async () => {
    const fixture = {
      id: 2,
      slug: "feedback",
      name: "Feedback",
      description: "Ideas",
      welcome_message: "",
      published: false,
      created_at: "2026-07-10T12:00:00Z",
      logo_url: null,
    }
    const { client, requests } = clientWith(jsonResponse(fixture, 201))
    await expect(
      client.createBoard({ slug: "feedback", name: "Feedback", description: "Ideas" }),
    ).resolves.toStrictEqual(fixture)
    const request = onlyRequest(requests)
    expectRequest(request, "POST", "/api/v1/boards")
    expect(JSON.parse(String(request.init.body))).toStrictEqual({
      slug: "feedback",
      name: "Feedback",
      description: "Ideas",
    })
    expect(new Headers(request.init.headers).get("Content-Type")).toBe("application/json")
  })

  it("publishBoard posts to the publish route", async () => {
    const fixture = {
      id: 2,
      slug: "feedback",
      name: "Feedback",
      description: "Ideas",
      welcome_message: "",
      published: true,
      created_at: "2026-07-10T12:00:00Z",
      logo_url: null,
    }
    const { client, requests } = clientWith(jsonResponse(fixture))
    await expect(client.publishBoard("feedback")).resolves.toStrictEqual(fixture)
    expectRequest(onlyRequest(requests), "POST", "/api/v1/boards/feedback/publish")
  })

  it("unpublishBoard posts to the unpublish route and encodes the slug", async () => {
    const fixture = {
      id: 2,
      slug: "my board",
      name: "Feedback",
      description: "Ideas",
      welcome_message: "",
      published: false,
      created_at: "2026-07-10T12:00:00Z",
      logo_url: null,
    }
    const { client, requests } = clientWith(jsonResponse(fixture))
    await expect(client.unpublishBoard("my board")).resolves.toStrictEqual(fixture)
    expectRequest(onlyRequest(requests), "POST", "/api/v1/boards/my%20board/unpublish")
  })

  it("listPosts sends all filters and pagination", async () => {
    const fixture = { posts: [post], total: 1 }
    const { client, requests } = clientWith(jsonResponse(fixture))
    await expect(
      client.listPosts("feedback", {
        status: "in_progress",
        q: "dark mode",
        tag: "ui",
        sort: "new",
        limit: 25,
        offset: 50,
      }),
    ).resolves.toStrictEqual(fixture)
    expectRequest(onlyRequest(requests), "GET", "/api/v1/boards/feedback/posts", {
      status: "in_progress",
      q: "dark mode",
      tag: "ui",
      sort: "new",
      limit: "25",
      offset: "50",
    })
  })

  it("listPosts sends Python-compatible defaults", async () => {
    const { client, requests } = clientWith(jsonResponse({ posts: [], total: 0 }))
    await client.listPosts("feedback")
    expectRequest(onlyRequest(requests), "GET", "/api/v1/boards/feedback/posts", {
      sort: "top",
      limit: "100",
      offset: "0",
    })
  })

  it("createPost sends the full body including defaults", async () => {
    const { client, requests } = clientWith(jsonResponse(post, 201))
    await expect(client.createPost("feedback", { title: "Dark mode" })).resolves.toStrictEqual(post)
    const request = onlyRequest(requests)
    expectRequest(request, "POST", "/api/v1/boards/feedback/posts")
    expect(JSON.parse(String(request.init.body))).toStrictEqual({
      title: "Dark mode",
      body: "",
      status: "open",
      tags: [],
      pinned: false,
    })
    expect(new Headers(request.init.headers).get("Content-Type")).toBe("application/json")
  })

  it("getPost sends its resource path", async () => {
    const { client, requests } = clientWith(jsonResponse(post))
    await client.getPost("feedback", 42)
    expectRequest(onlyRequest(requests), "GET", "/api/v1/boards/feedback/posts/42")
  })

  it("updatePost sends only supplied fields", async () => {
    const { client, requests } = clientWith(jsonResponse(post))
    await client.updatePost("feedback", 42, { status: "shipped", notify_voters: false })
    const request = onlyRequest(requests)
    expectRequest(request, "PATCH", "/api/v1/boards/feedback/posts/42")
    expect(JSON.parse(String(request.init.body))).toStrictEqual({
      status: "shipped",
      notify_voters: false,
    })
  })

  it("deletePost accepts a 204 response", async () => {
    const { client, requests } = clientWith(new Response(null, { status: 204 }))
    await expect(client.deletePost("feedback", 42)).resolves.toBeUndefined()
    expectRequest(onlyRequest(requests), "DELETE", "/api/v1/boards/feedback/posts/42")
  })

  it("listVotes sends its resource path", async () => {
    const fixture = { post_id: 42, vote_count: 7 }
    const { client, requests } = clientWith(jsonResponse(fixture))
    await expect(client.listVotes("feedback", 42)).resolves.toStrictEqual(fixture)
    expectRequest(onlyRequest(requests), "GET", "/api/v1/boards/feedback/posts/42/votes")
  })

  it("listComments parses populated nested attachments and replies", async () => {
    const attachment = { id: 11, url: "https://cdn.example/comment.png", content_type: "image/png" }
    const reply = {
      id: 2,
      body: "Reply",
      is_admin: true,
      hidden: false,
      vote_count: 1,
      voter_has_voted: false,
      reaction_counts: { "👍": 1 },
      own_reactions: [],
      voter_blocked: false,
      parent_comment_id: 1,
      created_at: "2026-07-10T12:01:00Z",
      attachments: [attachment],
      replies: [],
    }
    const comment = {
      ...reply,
      id: 1,
      body: "Top level",
      parent_comment_id: null,
      replies: [reply],
    }
    const fixture = { comments: [comment] }
    const { client, requests } = clientWith(jsonResponse(fixture))
    await expect(client.listComments("feedback", 42)).resolves.toStrictEqual(fixture)
    expectRequest(onlyRequest(requests), "GET", "/api/v1/boards/feedback/posts/42/comments")
  })

  it("createComment sends the body with a null parent by default", async () => {
    const comment = {
      id: 9,
      body: "Shipped in 1.4, thanks for flagging this!",
      is_admin: true,
      hidden: false,
      vote_count: 0,
      voter_has_voted: false,
      reaction_counts: {},
      own_reactions: [],
      voter_blocked: false,
      parent_comment_id: null,
      created_at: "2026-07-10T12:02:00Z",
      attachments: [],
      replies: [],
    }
    const { client, requests } = clientWith(jsonResponse(comment, 201))
    await expect(
      client.createComment("feedback", 42, { body: "Shipped in 1.4, thanks for flagging this!" }),
    ).resolves.toStrictEqual(comment)
    const request = onlyRequest(requests)
    expectRequest(request, "POST", "/api/v1/boards/feedback/posts/42/comments")
    expect(JSON.parse(String(request.init.body))).toStrictEqual({
      body: "Shipped in 1.4, thanks for flagging this!",
      parent_comment_id: null,
    })
    expect(new Headers(request.init.headers).get("Content-Type")).toBe("application/json")
  })

  it("createComment sends a supplied parent_comment_id", async () => {
    const comment = {
      id: 10,
      body: "Replying inline",
      is_admin: true,
      parent_comment_id: 9,
      created_at: "2026-07-10T12:03:00Z",
    }
    const { client, requests } = clientWith(jsonResponse(comment, 201))
    await client.createComment("feedback", 42, { body: "Replying inline", parent_comment_id: 9 })
    const request = onlyRequest(requests)
    expectRequest(request, "POST", "/api/v1/boards/feedback/posts/42/comments")
    expect(JSON.parse(String(request.init.body))).toStrictEqual({
      body: "Replying inline",
      parent_comment_id: 9,
    })
  })

  it("getQueue sends its resource path with an optional limit", async () => {
    const fixture = { posts: [post], total: 1 }
    const { client, requests } = clientWith(jsonResponse(fixture))
    await expect(client.getQueue("feedback", { limit: 3 })).resolves.toStrictEqual(fixture)
    expectRequest(onlyRequest(requests), "GET", "/api/v1/boards/feedback/queue", {
      limit: "3",
    })
  })

  it("getQueue omits the limit query when not given", async () => {
    const { client, requests } = clientWith(jsonResponse({ posts: [], total: 0 }))
    await client.getQueue("feedback")
    expectRequest(onlyRequest(requests), "GET", "/api/v1/boards/feedback/queue")
  })

  it("claimPost sends an empty body by default and parses the claim", async () => {
    const fixture = {
      post_id: 42,
      agent_label: null,
      claimed_at: "2026-07-18T09:00:00Z",
      expires_at: "2026-07-18T10:00:00Z",
    }
    const { client, requests } = clientWith(jsonResponse(fixture))
    await expect(client.claimPost("feedback", 42)).resolves.toStrictEqual(fixture)
    const request = onlyRequest(requests)
    expectRequest(request, "POST", "/api/v1/boards/feedback/posts/42/claim")
    expect(JSON.parse(String(request.init.body))).toStrictEqual({})
  })

  it("claimPost sends ttl_seconds and agent_label when given", async () => {
    const fixture = {
      post_id: 42,
      agent_label: "overnight",
      claimed_at: "2026-07-18T09:00:00Z",
      expires_at: "2026-07-18T11:00:00Z",
    }
    const { client, requests } = clientWith(jsonResponse(fixture))
    await client.claimPost("feedback", 42, { ttl_seconds: 7200, agent_label: "overnight" })
    expect(JSON.parse(String(onlyRequest(requests).init.body))).toStrictEqual({
      ttl_seconds: 7200,
      agent_label: "overnight",
    })
  })

  it("releasePost sends DELETE on the claim path and accepts a 204", async () => {
    const { client, requests } = clientWith(new Response(null, { status: 204 }))
    await expect(client.releasePost("feedback", 42)).resolves.toBeUndefined()
    expectRequest(onlyRequest(requests), "DELETE", "/api/v1/boards/feedback/posts/42/claim")
  })

  it("addEvidence sends the typed body and parses the updated post", async () => {
    const evidence = {
      kind: "pr",
      ref: "https://github.com/acme/app/pull/12",
      label: "PR #12",
      added_at: "2026-07-18T09:00:00Z",
      key: "ledger:run-42:done:0:pr",
    }
    const fixture = { ...post, implementation_evidence: [evidence] }
    const { client, requests } = clientWith(jsonResponse(fixture, 201))
    await expect(
      client.addEvidence("feedback", 42, {
        kind: "pr",
        ref: "https://github.com/acme/app/pull/12",
        label: "PR #12",
        actionKey: "ledger:run-42:done:0:pr",
      }),
    ).resolves.toStrictEqual(fixture)
    const request = onlyRequest(requests)
    expectRequest(request, "POST", "/api/v1/boards/feedback/posts/42/evidence")
    expect(JSON.parse(String(request.init.body))).toStrictEqual({
      kind: "pr",
      ref: "https://github.com/acme/app/pull/12",
      label: "PR #12",
      action_key: "ledger:run-42:done:0:pr",
    })
  })

  it("proposeStatus sends the typed body and parses the pending proposal", async () => {
    const proposal = {
      status: "shipped",
      note: "Merged in abc1234; please verify.",
      proposed_at: "2026-07-19T09:00:00Z",
      proposed_by_api_key_id: 3,
      action_key: "ledger:run-42:review:0:proposal",
    }
    const fixture = { ...post, proposal }
    const { client, requests } = clientWith(jsonResponse(fixture))
    await expect(
      client.proposeStatus("feedback", 42, {
        status: "shipped",
        note: "Merged in abc1234; please verify.",
        actionKey: "ledger:run-42:review:0:proposal",
      }),
    ).resolves.toStrictEqual(fixture)
    const request = onlyRequest(requests)
    expectRequest(request, "POST", "/api/v1/boards/feedback/posts/42/propose-status")
    expect(JSON.parse(String(request.init.body))).toStrictEqual({
      status: "shipped",
      note: "Merged in abc1234; please verify.",
      action_key: "ledger:run-42:review:0:proposal",
    })
  })

  it("proposeStatus defaults the note to null", async () => {
    const { client, requests } = clientWith(jsonResponse(post))
    await client.proposeStatus("feedback", 42, { status: "shipped" })
    expect(JSON.parse(String(onlyRequest(requests).init.body))).toStrictEqual({
      status: "shipped",
      note: null,
    })
  })

  it("updatePost carries queue_rank and implementation_evidence", async () => {
    const { client, requests } = clientWith(jsonResponse({ ...post, queue_rank: 2 }))
    await client.updatePost("feedback", 42, {
      queue_rank: 2,
      implementation_evidence: [{ kind: "commit", ref: "abc1234" }],
      notify_voters: false,
    })
    expect(JSON.parse(String(onlyRequest(requests).init.body))).toStrictEqual({
      queue_rank: 2,
      implementation_evidence: [{ kind: "commit", ref: "abc1234" }],
      notify_voters: false,
    })
  })

  it("getRoadmap sends its resource path", async () => {
    const { client, requests } = clientWith(jsonResponse({ posts: [post], total: 1 }))
    await client.getRoadmap("feedback")
    expectRequest(onlyRequest(requests), "GET", "/api/v1/boards/feedback/roadmap")
  })

  it("getChangelog sends pagination", async () => {
    const { client, requests } = clientWith(jsonResponse({ posts: [post], total: 1 }))
    await client.getChangelog("feedback", { limit: 5, offset: 10 })
    expectRequest(onlyRequest(requests), "GET", "/api/v1/boards/feedback/changelog", {
      limit: "5",
      offset: "10",
    })
  })

  it("getShipStats sends its period", async () => {
    const fixture = {
      period: "week",
      period_label: "Past week",
      shipped_count: 1,
      voter_count: 7,
      posts: [post],
    }
    const { client, requests } = clientWith(jsonResponse(fixture))
    await expect(client.getShipStats("feedback", { period: "week" })).resolves.toStrictEqual(
      fixture,
    )
    expectRequest(onlyRequest(requests), "GET", "/api/v1/boards/feedback/ship-stats", {
      period: "week",
    })
  })

  it("getAnalytics parses populated time buckets", async () => {
    const fixture = {
      period: "90d",
      totals: { posts: 2, votes: 7, comments: 3, voters: 4 },
      status_breakdown: { open: 1, planned: 1, in_progress: 0, shipped: 0, declined: 0 },
      posts_over_time: [{ date: "2026-07-09", post_count: 2 }],
      votes_over_time: [{ date: "2026-07-09", vote_count: 7 }],
      top_requests: [
        {
          id: 42,
          title: "Dark mode",
          status: "planned",
          vote_count: 7,
          comment_count: 3,
          created_at: "2026-07-10T12:00:00Z",
          shipped_at: null,
        },
      ],
      ship_velocity: { shipped_total: 0, shipped_per_week: 0, shipped_per_month: 0 },
      engagement: { comments_per_post: 1.5, posts_with_votes_percent: 100 },
    }
    const { client, requests } = clientWith(jsonResponse(fixture))
    await expect(client.getAnalytics("feedback", { period: "90d" })).resolves.toStrictEqual(fixture)
    expectRequest(onlyRequest(requests), "GET", "/api/v1/boards/feedback/analytics", {
      period: "90d",
    })
  })
})
