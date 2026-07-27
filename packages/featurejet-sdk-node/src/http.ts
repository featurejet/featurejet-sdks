import {
  FeatureJetApiError,
  FeatureJetRateLimitError,
  FeatureJetTimeoutError,
  redactSecret,
} from "./errors.js"

type HttpMethod = "GET" | "POST" | "PATCH" | "DELETE"

export interface RequestSpec {
  readonly method: HttpMethod
  readonly path: string
  readonly query?: Readonly<Record<string, string>>
  readonly body?: object
}

interface HttpTransportOptions {
  readonly baseUrl: string
  readonly apiKey: string
  readonly timeoutMs: number
  readonly fetch: typeof fetch
}

export class HttpTransport {
  readonly #options: HttpTransportOptions

  constructor(options: HttpTransportOptions) {
    this.#options = options
  }

  async request<ResponseT>(spec: RequestSpec): Promise<ResponseT> {
    const response = await this.send(spec)
    try {
      return await response.json()
    } catch (error) {
      const detail = error instanceof Error ? error.message : String(error)
      throw new FeatureJetApiError({
        statusCode: response.status,
        errorCode: "invalid_response",
        message: redactSecret(detail, this.#options.apiKey),
        method: spec.method,
        path: redactSecret(spec.path, this.#options.apiKey),
      })
    }
  }

  async send(spec: RequestSpec): Promise<Response> {
    const url = new URL(spec.path, `${this.#options.baseUrl}/`)
    for (const [key, value] of Object.entries(spec.query ?? {})) url.searchParams.set(key, value)
    const controller = new AbortController()
    let timedOut = false
    const timeout = setTimeout(() => {
      timedOut = true
      controller.abort()
    }, this.#options.timeoutMs)
    try {
      const init: RequestInit = {
        method: spec.method,
        headers: requestHeaders(this.#options.apiKey, spec.body !== undefined),
        signal: controller.signal,
      }
      if (spec.body !== undefined) init.body = JSON.stringify(spec.body)
      const response = await this.#options.fetch(url, init)
      if (response.ok) return response
      throw await this.apiError(response, spec)
    } catch (error) {
      if (timedOut) {
        throw new FeatureJetTimeoutError(
          spec.method,
          redactSecret(spec.path, this.#options.apiKey),
          this.#options.timeoutMs,
        )
      }
      if (error instanceof FeatureJetApiError) throw error
      const detail = error instanceof Error ? error.message : String(error)
      throw new FeatureJetApiError({
        statusCode: 0,
        errorCode: "transport_error",
        message: redactSecret(detail, this.#options.apiKey),
        method: spec.method,
        path: redactSecret(spec.path, this.#options.apiKey),
      })
    } finally {
      clearTimeout(timeout)
    }
  }

  private async apiError(response: Response, spec: RequestSpec): Promise<FeatureJetApiError> {
    const text = redactSecret(await response.text(), this.#options.apiKey)
    const parsed = parseError(text)
    const input = {
      statusCode: response.status,
      errorCode: parsed.code,
      message: parsed.message,
      method: spec.method,
      path: redactSecret(spec.path, this.#options.apiKey),
    }
    if (response.status === 429) {
      return new FeatureJetRateLimitError(
        input,
        parseRetryAfter(response.headers.get("Retry-After")),
      )
    }
    return new FeatureJetApiError(input)
  }
}

function requestHeaders(apiKey: string, hasBody: boolean): Headers {
  const headers = new Headers({ Authorization: `Bearer ${apiKey}`, Accept: "application/json" })
  if (hasBody) headers.set("Content-Type", "application/json")
  return headers
}

function parseError(text: string): { readonly code: string; readonly message: string } {
  try {
    const value: unknown = JSON.parse(text)
    if (typeof value === "object" && value !== null && "error" in value) {
      const detail = value.error
      if (
        typeof detail === "object" &&
        detail !== null &&
        "code" in detail &&
        "message" in detail &&
        typeof detail.code === "string" &&
        typeof detail.message === "string"
      ) {
        return { code: detail.code, message: detail.message }
      }
    }
  } catch {
    return { code: "http_error", message: text }
  }
  return { code: "http_error", message: text }
}

function parseRetryAfter(value: string | null): number | null {
  if (value === null || !/^\d+$/.test(value)) return null
  const seconds = Number(value)
  return Number.isSafeInteger(seconds) ? seconds : null
}
