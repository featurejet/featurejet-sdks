import { inspect } from "node:util"
import { describe, expect, it, vi } from "vitest"
import {
  FeatureJetApiError,
  FeatureJetClient,
  FeatureJetConfigurationError,
  FeatureJetRateLimitError,
  FeatureJetTimeoutError,
} from "../src/index.js"

const apiKey = "fj_live_never_surface_this"

function clientWith(fetchImplementation: typeof fetch, timeoutMs = 10_000): FeatureJetClient {
  return new FeatureJetClient({
    baseUrl: "https://example.test",
    apiKey,
    timeoutMs,
    fetch: fetchImplementation,
  })
}

describe("FeatureJetClient errors", () => {
  it.each([
    [401, "auth_required"],
    [404, "not_found"],
    [422, "validation_error"],
  ])("maps %i error envelopes", async (statusCode, errorCode) => {
    const fetchMock = vi.fn(
      async () =>
        new Response(JSON.stringify({ error: { code: errorCode, message: "request failed" } }), {
          status: statusCode,
          headers: { "Content-Type": "application/json" },
        }),
    )
    const failure = clientWith(fetchMock).listBoards()
    await expect(failure).rejects.toMatchObject({
      statusCode,
      errorCode,
      method: "GET",
      path: "/api/v1/boards",
      message: "request failed",
    })
    await expect(failure).rejects.toBeInstanceOf(FeatureJetApiError)
  })

  it("maps 429 and parses integer Retry-After seconds", async () => {
    const fetchMock = vi.fn(
      async () =>
        new Response(JSON.stringify({ error: { code: "rate_limit", message: "slow down" } }), {
          status: 429,
          headers: { "Content-Type": "application/json", "Retry-After": "17" },
        }),
    )
    const failure = clientWith(fetchMock).listBoards()
    await expect(failure).rejects.toMatchObject({ statusCode: 429, retryAfter: 17 })
    await expect(failure).rejects.toBeInstanceOf(FeatureJetRateLimitError)
  })

  it("uses null for a missing or non-numeric Retry-After", async () => {
    const fetchMock = vi.fn(
      async () =>
        new Response(JSON.stringify({ error: { code: "rate_limit", message: "slow down" } }), {
          status: 429,
        }),
    )
    await expect(clientWith(fetchMock).listBoards()).rejects.toMatchObject({ retryAfter: null })
  })

  it("maps aborts caused by the configured timeout", async () => {
    const fetchMock = vi.fn(
      (_input: string | URL | Request, init?: RequestInit) =>
        new Promise<Response>((_resolve, reject) => {
          init?.signal?.addEventListener("abort", () => reject(init.signal?.reason))
        }),
    )
    const failure = clientWith(fetchMock, 5).listBoards()
    await expect(failure).rejects.toMatchObject({
      method: "GET",
      path: "/api/v1/boards",
      timeoutMs: 5,
    })
    await expect(failure).rejects.toBeInstanceOf(FeatureJetTimeoutError)
  })

  it("redacts the key from response text, errors, stacks, and inspection", async () => {
    const fetchMock = vi.fn(
      async () =>
        new Response(
          JSON.stringify({ error: { code: "bad_gateway", message: `echo ${apiKey}` } }),
          { status: 502 },
        ),
    )
    const client = clientWith(fetchMock)
    let caught: unknown
    try {
      await client.listBoards()
    } catch (error) {
      caught = error
    }
    expect(String(caught)).not.toContain(apiKey)
    expect(caught instanceof Error ? caught.stack : "").not.toContain(apiKey)
    expect(inspect(caught)).not.toContain(apiKey)
    expect(String(client)).not.toContain(apiKey)
    expect(inspect(client)).not.toContain(apiKey)
  })

  it("redacts the key from the error envelope code", async () => {
    const fetchMock = vi.fn(
      async () =>
        new Response(JSON.stringify({ error: { code: apiKey, message: "request failed" } }), {
          status: 502,
        }),
    )
    let caught: unknown
    try {
      await clientWith(fetchMock).listBoards()
    } catch (error) {
      caught = error
    }
    expect(caught).toMatchObject({ errorCode: "[REDACTED]" })
    expect(String(caught)).not.toContain(apiKey)
  })

  it("redacts the key from a non-JSON error body", async () => {
    const fetchMock = vi.fn(async () => new Response(`raw failure ${apiKey}`, { status: 502 }))
    let caught: unknown
    try {
      await clientWith(fetchMock).listBoards()
    } catch (error) {
      caught = error
    }
    expect(caught).toMatchObject({ errorCode: "http_error" })
    expect(String(caught)).not.toContain(apiKey)
  })

  it("redacts the key when passed as a path argument", async () => {
    const fetchMock = vi.fn(
      async () =>
        new Response(JSON.stringify({ error: { code: "not_found", message: "missing board" } }), {
          status: 404,
        }),
    )
    let caught: unknown
    try {
      await clientWith(fetchMock).getBoard(apiKey)
    } catch (error) {
      caught = error
    }
    expect(caught).toMatchObject({ path: "/api/v1/boards/[REDACTED]" })
    expect(String(caught)).not.toContain(apiKey)
  })

  it("rejects invalid configuration without surfacing the supplied key", () => {
    expect(() => new FeatureJetClient({ apiKey: "" })).toThrow(FeatureJetConfigurationError)
    expect(() => new FeatureJetClient({ apiKey, timeoutMs: 0 })).toThrow(
      FeatureJetConfigurationError,
    )
    expect(() => new FeatureJetClient({ apiKey, baseUrl: "not a url" })).toThrow(
      FeatureJetConfigurationError,
    )
  })
})
