import { readFile } from "node:fs/promises"
import { describe, expect, it } from "vitest"
import { VERSION } from "../src/index.js"

describe("VERSION", () => {
  it("matches package.json", async () => {
    const packageJson: unknown = JSON.parse(
      await readFile(new URL("../package.json", import.meta.url), "utf8"),
    )
    if (typeof packageJson !== "object" || packageJson === null || !("version" in packageJson)) {
      throw new TypeError("package.json has no version")
    }
    expect(VERSION).toBe(packageJson.version)
  })
})
