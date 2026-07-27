export interface FeatureJetApiErrorInput {
  readonly statusCode: number
  readonly errorCode: string
  readonly message: string
  readonly method: string
  readonly path: string
}

export class FeatureJetConfigurationError extends Error {
  override readonly name: string = "FeatureJetConfigurationError"
  readonly fieldName: string

  constructor(fieldName: string) {
    super(`FeatureJet SDK requires a valid ${fieldName}`)
    this.fieldName = fieldName
  }
}

export class FeatureJetApiError extends Error {
  override readonly name: string = "FeatureJetApiError"
  readonly statusCode: number
  readonly errorCode: string
  readonly method: string
  readonly path: string

  constructor(input: FeatureJetApiErrorInput) {
    super(input.message)
    this.statusCode = input.statusCode
    this.errorCode = input.errorCode
    this.method = input.method
    this.path = input.path
  }
}

export class FeatureJetRateLimitError extends FeatureJetApiError {
  override readonly name: string = "FeatureJetRateLimitError"
  readonly retryAfter: number | null

  constructor(input: FeatureJetApiErrorInput, retryAfter: number | null) {
    super(input)
    this.retryAfter = retryAfter
  }
}

export class FeatureJetTimeoutError extends Error {
  override readonly name: string = "FeatureJetTimeoutError"
  readonly method: string
  readonly path: string
  readonly timeoutMs: number

  constructor(method: string, path: string, timeoutMs: number) {
    super(`FeatureJet API ${method} ${path} timed out after ${timeoutMs}ms`)
    this.method = method
    this.path = path
    this.timeoutMs = timeoutMs
  }
}

export function redactSecret(value: string, secret: string): string {
  return secret === "" ? value : value.replaceAll(secret, "[REDACTED]")
}
