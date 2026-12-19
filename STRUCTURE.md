# Project structure

| Path | Responsibility |
| --- | --- |
| `src/lead_enrichment/cli.py`, `config.py` | CLI, environment validation, atomic JSON export. |
| `src/lead_enrichment/pipeline.py` | Batch lifecycle, concurrency, adaptive frontier, failure isolation and output assembly. |
| `src/lead_enrichment/browser.py`, `network.py`, `discovery.py` | Render pages, scope egress and robots rules, normalize and prioritize links. |
| `src/lead_enrichment/processing.py`, `evidence.py` | Clean and rank text, budget context, validate citations and assemble grounded data. |
| `src/lead_enrichment/models.py`, `provider.py`, `search.py` | Typed contracts, OpenAI-compatible extraction, optional founder profile lookup. |
| `tests/` | Deterministic unit and browser/CLI integration checks, local fixtures, opt-in live check. |
| `docs/` | Requirements traceability, architecture, decisions, tests, deployment, measured evaluation and demo. |
| `outputs/output.json` | Sample batch output generated from the specified live targets. |
| `pyproject.toml`, `uv.lock`, `.github/workflows/`, `Dockerfile` | Locked development and runtime dependencies, verification and container packaging. |

The CLI validates configuration and feeds domains to bounded workers. Each worker normalizes the target, discovers and renders relevant documents, builds a compact evidence inventory, calls the model, checks citations and optional search results, and produces a validated record. The CLI writes all records in input order.
