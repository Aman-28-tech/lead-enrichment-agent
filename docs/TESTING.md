# Testing

Run from the project root:

```sh
uv sync --locked
uv run playwright install --only-shell chromium
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
```

The default suite serves local HTML fixtures through Chromium's network
interceptor. It exercises JavaScript rendering, cleaning, link deduplication,
404 and 403 outcomes, rate-limit retry, a simulated navigation timeout, batch failure
isolation, strict output round-trip and atomic export. The proxy and robots
unit tests exercise network guards and policy separately. HTTPX mocks cover
structured-format fallback, malformed-reply repair, usage and rate limits.
The batch fixture also checks recovery from a missing overview using focused
evidence, and aggregation of both model calls in the same usage record.

The tokenizer downloads the public `o200k_base` vocabulary on first use unless it
is cached. The fixture suite never contacts a company website or a model service.

To exercise real Chromium sessions and the configured LLM, opt into the live suite:

```sh
uv run pytest -m live -s
```

This may incur model charges on hosted endpoints. To save a real report, run
the CLI rather than the live test. Chromium sandboxing is on by default; CI
disables it in the ephemeral job running deterministic fixtures.
