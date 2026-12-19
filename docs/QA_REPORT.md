# QA & Submission Audit Report

**Project:** `lead-enrichment-agent` (SoftwareBrio AI Engineer Intern Take-Home Assignment)  
**Verified release:** `v1.1.0` (`a34e965`) — baseline audited: `v1.0.0` (`39ee7e7`)  
**Date:** December 19, 2026

## 1. Requirement Coverage

Evaluated against `AI Engineer Intern.pdf` (4 pages):

| Requirement / Rubric | Weight | Status | Verification |
| --- | ---: | --- | --- |
| Domain list input & headless browsing (`postman.com`, `supabase.com`, `vapi.ai`) | 30% | Met | Async Playwright Chromium with isolated contexts, dynamic link discovery, canonicalization, deduplication, gap-directed frontier, and page/depth/time budgets. |
| Context pre-processing & token optimization (no raw HTML) | 25% | Met | DOM snapshot strips `script`, `style`, `svg`, `template`, `noscript`, `nav`, `dialog`, and hidden nodes; ranked JSON units are bounded with `tiktoken` (`o200k_base`). |
| Strict structured LLM outputs (overview, ICP, emails, leadership, confidence 0.0–1.0) | 25% | Met | Strict Pydantic `Draft`/`Result` contracts, JSON Schema with `json`/`text` fallback, partial-field salvage for valid envelopes, exact-quote/whole-excerpt grounding, and explainable completeness confidence. |
| Fallback & resilience (404, bot blockers, timeouts, 429, isolated failures) | 20% | Met | Bounded retries with `Retry-After`, robots compliance, fail-closed DNS-pinned loopback CONNECT proxy, per-domain isolation, and atomic JSON writes. |
| Code quality, modular structure, type safety & docs | 15% | Met | 12 cohesive typed modules (`mypy --strict`), Ruff lint/format, `pyproject.toml`, `uv.lock`, `.env.example`, `README.md`, `STRUCTURE.md`, and `docs/*`. |
| Bonus: Conditional search for founder LinkedIn URLs | Bonus | Met | Optional Tavily integration (`search.py`), disabled cleanly without credentials; rejects ambiguous/unverified matches. |
| Bonus: Dynamic gap-directed navigation | Bonus | Met | Deterministic frontier replans after each page based on unmet topic gaps without granting browser control to the LLM. |
| Bonus: Token & estimated API cost tracking | Bonus | Met | Per-domain provider token counters and flat-rate USD cost estimates (`null` when unpriced or incomplete). |
| Deliverable: Sample `outputs/output.json` | Required | Met | Live 3-domain run from `a34e965` (`12/12` field groups, all `success`, strict schema valid; see [EVALUATION.md](EVALUATION.md)). |
| Deliverable: 2–3 minute walkthrough video | Required | Met | Updated 2:25 recording uploaded to release [`v1.1.0`](https://github.com/Aman-28-tech/lead-enrichment-agent/releases/download/v1.1.0/walkthrough.mp4). |
| Deliverable: Submission email, LinkedIn URL & 50/50 TPM answer | Required | Candidate action | Documented in [DEMO.md](DEMO.md); sent directly by the candidate. |

## 2. Issues Found & Resolved

### Audit fixes (retained in `v1.1.0`)

| Severity | Location | Issue & Root Cause | Fix & Verification |
| --- | --- | --- | --- |
| **High** | `browser.py` (`SNAPSHOT`) | SVG `<a>` elements expose `a.href` as `SVGAnimatedString`, causing `a.href.slice is not a function` and dropping HTTP `200` `postman.com/product` as `error`. | Added `rawHrefOf(a)` and safe `innerText` fallback. Fixture includes `<svg><a href="/pricing">...</a></svg>`. Live `postman.com/product` recovered to `ok 200` (186 blocks). |
| **High** | `processing.py` (`THIRD_PARTY`) | `/solutions/` and `/careers/` were excluded from `THIRD_PARTY`, tagging 11 customer CEO testimonials and job postings on `supabase.com` as `leadership`. | Added `solutions?\|careers?` to `THIRD_PARTY` and regression tests in `test_extraction.py`. Live re-check moved all 11 items to `third_party_role` (`0` `leadership`). |
| **Medium** | `browser.py` (`SNAPSHOT`) | Unconditional appending of `aLabel` and `mailto:` href polluted evidence quotes and bypassed deduplication. | Append only when absent case-insensitively from card text and strip `mailto:`. Verified in `test_batch.py` and live `postman.com/company/contact-sales`. |
| **Medium** | `network.py` (`Robots.allows`, `scoped_proxy`) | Timed-out `robots.txt` fetches were uncached (causing repeated stalls); `403` proxy responses returned without awaiting `drain()`. | Cached `False` fail-closed on `TimeoutError` and added bounded `drain()` (1 s). Added `test_robots_timeout_is_cached_fail_closed`. |
| **Medium** | `evidence.py`, `search.py` | Hyphenated domains (e.g., `acme-corp.com`) failed to match folded text (`acme corp`). | Normalized hyphens in `_owns_role` and `_matches`. Added `test_hyphenated_domain_ownership_and_search_match`. |
| **Medium** | `tests/integration/test_live.py` | Asserted `company_overview or target_audience`, conflicting with the documented `partial` contract. | Asserted at least one grounded field across overview, audience, contacts, or leadership. |
| **Low** | `cli.py` (`write_output`) | `NamedTemporaryFile` created reports with mode `0600`. | Set `os.chmod(temporary, 0o644)` before atomic replace; verified in `test_batch.py`. |

### Final extraction-quality pass (`ed0bcf2`–`a34e965`)

Reproduced root causes using the local `Qwen3-4B-Instruct-2507-Q4_K_M` model via `llama-server` (JSON Schema mode):

- **Vapi:** Primary replies bundled unsupported compliance claims or returned non-verbatim quotes and multi-sentence blocks; relevant orchestration text sat late in the narrow retry context.
- **Supabase:** Valid HTTP `200` replies failed the strict `Draft` contract, which previously skipped the focused recovery pass.
- **Postman:** A 428-character overview sentence exceeded the 220-character limit and discarded otherwise valid leadership entries in the same reply.
- **Ranking:** Broad keyword matches could outrank explicit audience phrasing, and dropping a leadership tag did not keep third-party text out of the prompt.

Targeted improvements implemented and covered by regression tests:

- Allow overview and audience to reference short, field-marked excerpts by ID; copy source text verbatim and apply stricter lexical thresholds to whole-excerpt selections. Bad explicit quotes are never silently swapped for whole excerpts.
- Rank explicit audience wording higher, keep third-party role blocks out of model context, and add overview labels to descriptive homepage features.
- Request string/array limits in JSON Schema mode and salvage individually valid fields from parseable JSON envelopes before normal grounding.
- Focus the single recovery pass on short offer, capability, and audience phrases (plus up to three shortlisted leadership excerpts when leadership is missing); never overwrite accepted fields or run after a provider outage.
- Add a conservative extractive fallback (first-party home/company product statements or explicit single-sentence appointments) only after both model passes leave a gap. Preserves original excerpts and does not infer titles, audiences, or profile links.

## 3. Noted Trade-Offs (Unchanged)

| Severity | Location | Note |
| --- | --- | --- |
| **Medium** | `pipeline.py` | Setting `LLM_REPAIR_ATTEMPTS=0` disables both JSON reply repair and the focused recovery pass (documented in `README.md`). |
| **Medium** | `processing.py` | `GENERIC` email regex intentionally excludes compliance-only mailboxes such as `legal@`, `privacy@`, `abuse@`, and `security@` (present on `supabase.com/contact-us`). |
| **Low** | `provider.py` | `FormatUnsupported` checks specific substrings (`response_format`, `json_schema`, `json_object`, `structured output`). |
| **Low** | `processing.py` | `INJECTION` regex covers common English patterns only; primary defense is zero tool access, strict schema validation, and exact grounding (covered by `test_paraphrased_injection_cannot_fabricate_email_or_claim`). |
| **Low** | `models.py` | `ABBREVIATIONS` omits a few less common abbreviations (`vs.`, `etc.`, `jr.`, `sr.`). |

*Ruled out during audit:* Pydantic v2 evaluates `bool(SecretStr(""))` as `False`, so blank `LLM_API_KEY=` / `TAVILY_API_KEY=` entries do not send empty Bearer headers.

## 4. Real Extraction Results

Baseline (`39ee7e7`) → Final (`a34e965`), same local `Qwen3-4B-Instruct-2507-Q4_K_M` model, 30/30 HTTP `200` page visits, optional search disabled (`$0.00` metered model charges):

| Domain | Status | Field groups | Confidence | Provider tokens | Duration |
| --- | --- | ---: | ---: | ---: | ---: |
| `postman.com` | `success` → `success` | 4/4 → 4/4 | 0.951 → 0.907 | 4,343 → 6,017 | 134.30 s → 132.83 s |
| `supabase.com` | `partial` → `success` | 2/4 → 4/4 | 0.398 → 0.908 | 6,471 → 5,698 | 151.27 s → 115.33 s |
| `vapi.ai` | `partial` → `success` | 3/4 → 4/4 | 0.618 → 0.908 | 6,074 → 5,644 | 111.95 s → 72.84 s |
| **Batch** | **1/3 → 3/3 success** | **9/12 → 12/12** | — | **16,888 → 17,359** | **248.32 s → 192.52 s** |

All 22 evidence items in the current `outputs/output.json` were verified against 12 official pages (see [EVALUATION.md](EVALUATION.md) for per-site details).

## 5. Verification & Deployment

- **Quality checks:** Ruff lint, Ruff format, strict Mypy (`src/`), and Pytest (52 deterministic offline tests) pass locally.
- **CI & Docker:** [GitHub Actions run `50466847275`](https://github.com/Aman-28-tech/lead-enrichment-agent/actions/runs/50466847275) (`ed0bcf2`) and the `v1.1.0` / `main` runs (`a34e965`) passed `quality (3.11)`, `quality (3.13)`, and `container` (`docker build` + `--help` smoke test). Docker CLI is not installed on the local development host.
- **Release assets:** Verified `walkthrough.mp4` (3,129,818 bytes, 2:25) published on release `v1.1.0`.
- **Hosted deployment:** Intentionally omitted — this is a single-shot batch CLI requiring no web server, database, or paid cloud services.
- **Repository hygiene:** Internal prompts/planning notes are excluded via `.gitignore`; tracked files scanned clean for credentials and machine-specific paths.

## 6. Remaining Limitations

- All three final overviews used the extractive fallback after model-generated summaries failed strict grounding; stronger hosted JSON-Schema models should improve pure model-extractive quality.
- `supabase.com` and `vapi.ai` still report `null` LinkedIn URLs because optional external search (`TAVILY_API_KEY`) was disabled.
- First-party HTTPS scope, depth/page budgets, and bot protections limit recall; verbatim excerpts confirm provenance, not external factual verification or complete org charts.
- Local Docker execution was not run directly (verified via GitHub Actions).

## 7. Submission Checklist

- [x] Core requirements and bonus features implemented and verified.
- [x] Audit defects fixed with regression tests; Ruff, Mypy, and 52/52 tests pass.
- [x] Genuine 3-domain `outputs/output.json` (`12/12` field groups) validated and verified.
- [x] Updated 2:25 walkthrough video uploaded on release `v1.1.0`.
- [x] Repository cleaned of internal prompts/planning docs and scanned for secrets/paths.
- [x] GitHub Actions CI green on Python 3.11, Python 3.13, and Docker container build.
- [ ] Candidate sends submission email to `support@softwarebrio.com` with subject `[AI Intern Submission] - [Your Full Name]`, GitHub link, `v1.1.0` walkthrough link, LinkedIn URL, eligibility confirmation, and explicit **Yes / No** answer to the 50/50 TPM screening question.
