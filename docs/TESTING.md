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
The batch fixture checks focused recovery after both a valid incomplete reply and
a malformed structured reply, and aggregation of both model calls in one usage
record. The focused-schema fixture verifies that sourced phrases become two
sentences with verbatim evidence. Grounding tests check that whole-excerpt references stay field-scoped,
length-bounded, and subject to numeric and lexical support checks.
Provider tests verify that a schema-invalid item does not invalidate other
fields in a parseable reply. Extractive fallback tests reject customer pages
and leaders whose title or employer is not explicitly supported.

The tokenizer downloads the public `o200k_base` vocabulary on first use unless it
is cached. The fixture suite never contacts a company website or a model service.

To exercise real Chromium sessions and the configured LLM, opt into the live suite:

```sh
uv run pytest -m live -s
```

This may incur model charges on hosted endpoints. To save a real report, run
the CLI rather than the live test. Chromium sandboxing is on by default; CI
disables it in the ephemeral job running deterministic fixtures.
