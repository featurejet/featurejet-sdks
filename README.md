# FeatureJet SDKs

Official client libraries for the [FeatureJet](https://featurejet.com) public
developer API.

FeatureJet is a hosted customer-feedback board: users post and vote on feature
requests with verified-email voting, and teams publish a public roadmap and
changelog. Everything the dashboard can do is available over the REST API, so
these SDKs — and any MCP client — can drive a board programmatically.

## Packages

| Package | Registry | Source |
|---|---|---|
| `featurejet` | [PyPI](https://pypi.org/project/featurejet/) | [packages/featurejet-sdk-python](packages/featurejet-sdk-python) |
| `@featurejet/sdk` | [npm](https://www.npmjs.com/package/@featurejet/sdk) | [packages/featurejet-sdk-node](packages/featurejet-sdk-node) |

### Python

```bash
pip install featurejet
```

### Node.js

```bash
npm install @featurejet/sdk
```

Each package has its own README with a quickstart and the full method surface.

## Authentication

API keys are minted in the FeatureJet dashboard and begin with `fj_live_`. Both
SDKs send the key as an `Authorization: Bearer` header and redact it from error
messages — the Python package ships a dedicated test suite
(`tests/test_no_secret_logging.py`) that pins this behaviour.

Read a key from the environment rather than committing it:

```bash
export FEATUREJET_API_KEY="fj_live_..."
```

## MCP

FeatureJet also runs a hosted MCP server at `mcp.featurejet.com` (Streamable
HTTP, Bearer auth), so an MCP-compatible agent can read posts, votes, and
analytics, file feature requests, and work the top-voted planned item. See the
[MCP documentation](https://featurejet.com/docs/mcp).

The API, both SDKs, and hosted MCP access are included in the single flat plan —
there is no higher tier to unlock them.

## Documentation

- [API reference](https://featurejet.com/docs/api)
- [SDK guides](https://featurejet.com/docs/sdks)
- [MCP server](https://featurejet.com/docs/mcp)

## Feedback

We run our own roadmap on FeatureJet. Feature requests and bug reports are
welcome at [feedback.featurejet.com](https://feedback.featurejet.com) — or open
an issue here.

## License

MIT. See the LICENSE file in each package.
