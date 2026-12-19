# Autonomous Lead Enrichment Agent

Enter company domains and get validated company intelligence as JSON. An async
Playwright crawler discovers pages that can fill gaps in the available evidence.
An OpenAI-compatible model receives clean, token-bounded excerpts. A validation
step checks citations and identifiers before saving results.

[Live sample output](outputs/output.json) · [Walkthrough recording](https://github.com/Aman-28-tech/lead-enrichment-agent/releases/download/v1.1.0/walkthrough.mp4) ·
[Measured evaluation](docs/EVALUATION.md) ·
[Architecture](docs/ARCHITECTURE.md) · [Requirements matrix](docs/IMPLEMENTATION_PLAN.md)

## Quick start

Requires Python 3.11–3.13, `uv`, and either a hosted or local OpenAI-compatible
chat-completions endpoint. From the repository root:

```sh
uv sync --locked
uv run playwright install --only-shell chromium
cp .env.example .env
```

On a Playwright-supported Linux distribution (such as Ubuntu 24.04 or Debian
12), install Chromium system packages with
`uv run playwright install --with-deps --only-shell chromium`.

**Hosted LLM:** put the endpoint's `/v1` base URL, exact model ID and its key
in `.env` (`LLM_BASE_URL`, `LLM_MODEL`, `LLM_API_KEY`). Use a model that supports
JSON Schema for best results. `LLM_FORMAT=auto` falls back to JSON mode or
prompted JSON if the endpoint explicitly rejects a format.

**Local LLM:** with [llama.cpp](https://github.com/ggml-org/llama.cpp/releases), download a Qwen
Instruct GGUF. For example, the
[Qwen3-4B-Instruct-2507 Q4_K_M build](https://huggingface.co/unsloth/Qwen3-4B-Instruct-2507-GGUF)
can run on a machine with 8 GB RAM:

```sh
llama-server -m Qwen3-4B-Instruct-2507-Q4_K_M.gguf --alias qwen3-4b-instruct \
  --host 127.0.0.1 --port 8080 --ctx-size 8192 --parallel 1
```

Set `LLM_BASE_URL=http://127.0.0.1:8080/v1` and `LLM_MODEL=qwen3-4b-instruct`
in `.env`. A local server needs no API key. You can also use Ollama's `/v1` endpoint
with its exact installed model ID.

```sh
uv run lead-enrich postman.com supabase.com vapi.ai --output outputs/my-run.json
```

The default output path is `outputs/output.json`. Pass a distinct path to preserve
the checked-in sample. To call the pipeline from Python, use
`await lead_enrichment.pipeline.run_batch(["example.com"], Settings())` with
`Settings` from `lead_enrichment.config`; the function returns a list of Pydantic results.

## Reading the report

The output retains input order. Each record includes the overview (two sentences
or `null`), audience, generic business contacts, leadership and any supported personal
LinkedIn profiles, evidence excerpts and URLs, page outcomes, elapsed processing
time, token usage, estimated cost when configured, and warnings.
`context_tokens` totals the application-tokenized evidence sent for the initial
extraction and any focused recovery request; `usage` reports provider counters.

- `success`: overview, audience, at least one contact, and at least one leader.
- `partial`: at least one of those fields was grounded.
- `failed`: none of those fields could be grounded; check `warnings` and `pages_visited`.

The CLI exits `0` when at least one domain produced data, `1` when all domains
failed, or `2` on configuration/output errors. Duplicate normalized domains run
once but still produce a result per input entry.

Confidence adds field coverage weights: overview 0.29, audience 0.22, contact
0.16, leadership 0.28, and a leadership profile 0.05. Each receives credit only
with evidence, scaled by its source (1.00 official page, 0.85 official
blog/news/press path, 0.65 corroborated search result). This is a completeness
and provenance heuristic, not a probability of factual accuracy.

## Configuration and quality checks

`.env.example` lists the settings. `MAX_PAGES`, `MAX_DEPTH`, `CRAWL_TIMEOUT_S`,
`CONCURRENCY` and `CONTEXT_TOKENS` control work. Keep concurrency at `1` or `2` for
small local models. Setting `LLM_REPAIR_ATTEMPTS=0` disables both structured
reply repair and the focused retry. `TAVILY_API_KEY` enables a bounded external lookup only for
already identified founders with a missing LinkedIn profile. Without configured
token prices, `estimated_cost_usd` is `null`; returned token counts remain available.

```sh
uv run ruff check .
uv run ruff format --check .
uv run mypy
uv run pytest
```

See [testing](docs/TESTING.md), [container deployment](docs/DEPLOYMENT.md),
[repository structure](STRUCTURE.md), [QA report](docs/QA_REPORT.md), and the
[walkthrough script](docs/DEMO.md).
