# QA & Independent Submission Audit Report

The independent audit below is retained as a historical record. Its original
environment limits, sample status, and checklist predate the final pass.

## Final extraction-quality pass

The local Qwen3-4B-Instruct-2507 model and llama.cpp server were available for
this pass. The server's health and model endpoints were checked; real inference
ran through the OpenAI-compatible `/v1` endpoint in JSON Schema mode. Environment
variables selected the model, endpoint, format, and zero metered rates.

The Antigravity changes were reviewed and tested before further edits. The
SVG and mailto snapshot fixes, third-party leadership exclusions, robots/proxy
handling, hyphenated brand matching, atomic output permissions, and corrected
live test contract are retained.

### Reproduced causes

- **Discovery:** the diagnostic run retrieved ten HTTP 200 pages for each of
  Supabase and Vapi. Both prompts contained usable first-party descriptions
  and audience evidence. Missing pages were not the cause of these nulls.
- **Vapi:** the primary reply bundled access controls and compliance with
  orchestration and monitoring but cited an excerpt that covered only the
  latter. The focused retry added uptime and latency claims yet returned a
  non-verbatim quote with a mismatched source ID. In a later replay, it
  returned two multi-sentence blocks instead of two individual sentences.
  The relevant monitoring/orchestration text was present but carried only
  an audience tag, putting it late in the narrow prompt.
- **Supabase:** the post-audit diagnostic got HTTP 200 on both primary model
  requests, but neither reply met the local Pydantic contract. The old
  pipeline skipped its focused pass when no valid `Draft` existed. On the
  earlier submitted run a focused pass did occur, but no two-sentence
  overview survived validation. Descriptive text was present in both runs.
- **Ranking:** broad developer-keyword matches could outrank explicit
  audience wording. Also, dropping a leadership tag did not necessarily
  keep the underlying customer or investor text out of the prompt.
- **Postman regression found during the pass:** One updated reply produced
  three plausible leadership items, but a 428-character overview sentence
  exceeded the 220-character contract and blocked the entire draft. The
  local validator was right to reject the overlength field; dropping all
  other fields was unnecessary.

### Changes and regression coverage

Overview and audience can now cite a short, field-marked excerpt by ID. The
validator copies the exact source text and applies a higher lexical threshold
to whole-excerpt citations. A bad explicit quote is never repaired by silently
substituting an entire excerpt. Contact, leadership, and profile evidence and
the confidence formula remain unchanged. Explicit audience wording ranks higher,
third-party role blocks stay out of model context, and one smaller focused
pass can fill missing overview and audience fields after an incomplete or
malformed reply. Descriptive home-page features now receive overview labels.
The provider requests string and array limits in schema mode. For a complete,
parseable JSON envelope with invalid fields or entries, it keeps only the
fields that pass the strict contract and then applies the usual grounding.
The focused pass selects short offer, capability, and audience phrases instead
of rewriting quoted paragraphs as summaries. Missing leadership can be
recovered from up to three shortlisted excerpts under the same exact-quote
and company-affiliation rules. When both model passes still leave a gap, a
limited extractive fallback uses qualifying statements from first-party
home/company pages or an explicit single-sentence leadership appointment.
It preserves the source wording and cites the original excerpts; it does not
pull from testimonials or infer job titles. Tests cover these recovery and
rejection paths.

Ruff lint and format, strict Mypy, and all 52 offline tests passed locally.
[GitHub Actions](https://github.com/Aman-28-tech/lead-enrichment-agent/actions/runs/50466847275)
passed on the production code revision, including the Python 3.11 and 3.13
checks and the Docker build and CLI smoke test.

The final three-domain run returned **12/12 field groups** in 192.52 seconds,
using 17,359 provider tokens. Both previously missing overviews are now present.
All 22 stored evidence items were independently rechecked on 12 official
pages. See [evaluation](EVALUATION.md) for the before/after confidence,
latency and usage. The old walkthrough predates these changes;
[the new 2:25 recording](DEMO.md) shows the actual current run and output.
Optional LinkedIn search was disabled; the Supabase and Vapi profile links
remain null. The candidate's personal screening answer and email submission
remain candidate actions.

## Independent audit (historical)

**Project:** `lead-enrichment-agent` (SoftwareBrio AI Engineer Intern Take-Home Assignment)

**Baseline audited:** commit `39ee7e7` (`main` / `v1.0.0`)

**Audit date:** December 19, 2026

**Environment:** macOS (Python 3.13.14, `uv`, Playwright 1.58.0 Chromium headless shell; no local Docker CLI, no local `llama-server`/`ollama`, no `LLM_API_KEY` or `TAVILY_API_KEY` configured; Chrome DevTools MCP unavailable because Chrome remote debugging was not active)

---

## 1. Requirement Coverage

Evaluated against all requirements and rubric criteria in `AI Engineer Intern.pdf` (4 pages):

| Requirement / Rubric | Weight | Status | Notes |
| --- | ---: | --- | --- |
| Domain list input & automated headless browsing (`postman.com`, `supabase.com`, `vapi.ai`) | 30% | Met | Async Playwright Chromium with isolated contexts, dynamic link discovery, canonicalization, deduplication, gap-directed frontier, configurable page/depth/time budgets. |
| Context pre-processing & token optimization (no raw HTML) | 25% | Met | `SNAPSHOT` extracts visible DOM text/links only (strips `script`, `style`, `svg`, `template`, `noscript`, `nav`, `dialog`, hidden elements). Ranked, deduplicated JSON units bounded by `tiktoken` (`o200k_base`). |
| Strict structured LLM outputs (overview, ICP, emails, leadership, confidence 0.0–1.0) | 25% | Met (with documented model limits) | Strict Pydantic `Draft`/`Result` contracts, JSON Schema preferred with bounded `json`/`text` fallback and repair attempts. Grounding validator verifies exact quotes/identifiers and computes explainable completeness-weighted confidence. |
| Fallback & resilience (404, bot blockers, timeouts, 429, isolated failures) | 20% | Met | Bounded retries with `Retry-After` support, robots compliance, fail-closed DNS-pinned loopback CONNECT proxy, per-domain failure isolation, atomic report writing. |
| Code quality, modular structure, type safety & docs | 15% | Met | 12 cohesive typed modules (`mypy --strict` clean), Ruff lint/format clean, `pyproject.toml`, `uv.lock`, `.env.example`, `README.md`, `STRUCTURE.md`, `docs/*`. |
| Bonus: Conditional search for founder LinkedIn URLs | Bonus | Met | Optional Tavily integration (`search.py`), disabled cleanly without credentials; rejects ambiguous/unverified matches. |
| Bonus: Dynamic gap-directed navigation | Bonus | Met | Deterministic frontier replans after each page based on unmet topic gaps (`overview`, `audience`, `contact`, `leadership`). No LLM browser control. |
| Bonus: Token & estimated API cost tracking | Bonus | Met | Per-domain provider token counters and rate-based USD cost estimate (`null` when unpriced or usage incomplete). |
| Deliverable: Sample `outputs/output.json` | Required | Met (limitations noted) | Generated genuinely from live 3-domain run in baseline `39ee7e7`. Passes `TypeAdapter(list[Result])`. See Section 4 for recall gaps (`supabase.com` and `vapi.ai` partial). |
| Deliverable: 2–3 minute walkthrough video | Required | Met | Local `outputs/walkthrough.mp4` (3,354,146 bytes) verified uploaded on GitHub release `v1.0.0` (`walkthrough.mp4`, SHA-256 `822e9beeb8635ccf395f65d67df7a7d6597f1beab9b6680853fd0e95cefdbddc`). |
| Deliverable: Email, LinkedIn URL, eligibility & 50/50 TPM answer | Required | Candidate action | Documented in `docs/DEMO.md`. Must be completed and sent directly by the candidate. |

---

## 2. Issues Discovered & Resolution Status

### Fixed in this audit

| Severity | Location | Issue & Root Cause | Fix & Verification |
| --- | --- | --- | --- |
| **High** | `src/lead_enrichment/browser.py` (`SNAPSHOT`) | **SVG `<a>` crash on live pages (`postman.com/product`):** On SVG anchor elements, `a.href` is an `SVGAnimatedString`, not a `string`. Calling `a.href.slice(0, 2050)` threw `TypeError: a.href.slice is not a function`, causing `Site._once` to catch `Error` and drop an HTTP `200` page as `outcome='error'` (`navigation_failed_or_blocked`). | Added `rawHrefOf(a)` helper returning `typeof a.href === 'string' ? a.href : (a.href?.baseVal \|\| '')`, skipped empty hrefs, and handled `undefined` `innerText` on SVG anchors. Added `<svg><a href="/pricing">...</a></svg>` to `tests/fixtures/company.html`. Live re-check on `https://www.postman.com/product`: improved from `error` (0 blocks) to **`ok 200` (186 blocks, `warning=None`)**. |
| **High** | `src/lead_enrichment/processing.py` (`THIRD_PARTY`) | **Customer testimonials & job postings polluted leadership queue (`supabase.com`):** `/solutions/` and `/careers/` were absent from `THIRD_PARTY`. Live crawl tagged 11 items from `/solutions/no-code`, `/solutions/ai-builders`, and `/careers` (e.g., customer CEOs Guillermo Rauch, Kevin Michael, Eric Simmons, Anton Osika; job titles like `Executive Assistant to the CEO`) as `leadership` with scores up to 10.1, driving `unsupported_model_claims_dropped:7`. | Added `solutions?\|careers?` to `THIRD_PARTY`. Added parametrized regression tests in `tests/unit/test_extraction.py`. Live re-check on `supabase.com` `/solutions/no-code`, `/solutions/ai-builders`, and `/careers`: changed from 11 `leadership` hits to **0 `leadership` tags, 11 `third_party_role` tags**. |
| **Medium** | `src/lead_enrichment/browser.py` (`SNAPSHOT`) | **Duplicate email / `mailto:` / `aria-label` pollution in `link` blocks:** Appending `aLabel` and `a.href.split('?')[0]` unconditionally created noisy quotes (e.g., `...help@postman.com help@postman.com mailto:help@postman.com`, repeated `Connect with Abhinav on LinkedIn →`) that bypassed exact-text deduplication and wasted prompt tokens. | Only append `aLabel` and `hrefValue` (stripping `mailto:`) when not already present case-insensitively in the card text. Verified by `test_batch.py` (`sales@example.com` appears once; `mailto:` absent) and live `postman.com/company/contact-sales` (`help@postman.com` clean, deduplicates with paragraph block). |
| **Medium** | `src/lead_enrichment/network.py` (`Robots.allows`, `scoped_proxy`) | **Uncached `robots.txt` timeouts & undrained 403:** When `Robots._fetch` timed out (`asyncio.timeout(12)` exceeding default `page_timeout_s=10`), `self.cache[host]` stayed empty, causing subsequent pages on the host to stall repeatedly. Also `scoped_proxy` returned immediately after writing `HTTP/1.1 403 Forbidden` without awaiting `drain()`. | Caught `TimeoutError` in `Robots.allows()` and cached `self.cache[host] = False` (fail-closed). Added bounded `drain()` (1s timeout) on proxy `403` replies. Added `test_robots_timeout_is_cached_fail_closed` in `tests/unit/test_discovery_network.py`. |
| **Medium** | `src/lead_enrichment/evidence.py` (`_owns_role`) & `src/lead_enrichment/search.py` (`_matches`) | **Hyphenated domain mismatch:** `brand = re.escape(domain.split(".")[0])` kept hyphens while `folded(quote)` converted hyphens to spaces, preventing ownership matching for domains such as `acme-corp.com`. | Used `re.escape(folded(domain.split(".")[0]))` in `evidence.py` and `.replace(r"\-", r"[-\s]+")` in `search.py`. Added `test_hyphenated_domain_ownership_and_search_match`. |
| **Medium** | `tests/integration/test_live.py` | **Assertion mismatch with `partial` contract:** Asserted `company_overview or target_audience`, which fails against valid `partial` records like the checked-in `supabase.com` output (both `null`, grounded contact + CEO). | Updated assertion to check that at least one grounded field (`company_overview`, `target_audience`, `contact_emails`, or `leadership`) is populated, matching the documented `partial` semantics. |
| **Low** | `src/lead_enrichment/cli.py` (`write_output`) | **Restrictive `0600` output permissions:** `NamedTemporaryFile` creates files with mode `0600`; the existing `outputs/output.json` has `-rw-------`, which can impede non-owner readers on mounted container outputs or CI artifacts. | Added `os.chmod(temporary, 0o644)` before atomic `temporary.replace(path)`. Verified by `test_batch.py` (`mode & 0o444 == 0o444`). Existing `outputs/output.json` was left unmodified because no LLM endpoint was available to regenerate it. |

### Noted (not changed to preserve intended design)

| Severity | Location | Observation |
| --- | --- | --- |
| **Medium** | `src/lead_enrichment/pipeline.py` (line 122) | The focused overview recovery pass is gated on `settings.llm_repair_attempts`. Setting `LLM_REPAIR_ATTEMPTS=0` also disables overview recovery. Left unchanged to avoid altering configuration behavior unexpectedly. |
| **Medium** | `src/lead_enrichment/processing.py` (`GENERIC` regex) | Excludes `legal@`, `privacy@`, `abuse@`, and `security@` (which appear on `supabase.com/contact-us`). Acceptable for business/lead contact enrichment, though it reduces total public email count. |
| **Low** | `src/lead_enrichment/provider.py` (line 211) | `FormatUnsupported` checks exact substrings (`response_format`, `json_schema`, `json_object`, `structured output`); providers phrasing rejection as `"response format"` with a space would not trigger fallback. |
| **Low** | `src/lead_enrichment/processing.py` (`INJECTION` regex) | Regex filtering catches common English prompt-injection phrases only. Real protection relies on isolation (no tool access for the LLM), Pydantic validation, and exact quote/identifier grounding. Verified by new regression test `test_paraphrased_injection_cannot_fabricate_email_or_claim`. |
| **Low** | `src/lead_enrichment/models.py` (`ABBREVIATIONS`) | English sentence splitter covers common abbreviations (`inc.`, `ltd.`, `u.s.`, etc.) but not `vs.`, `etc.`, `jr.`, or `sr.`. |

### False alarm ruled out during verification

- Verified that `bool(SecretStr(""))` is `False` in Pydantic v2, so empty `LLM_API_KEY=` / `TAVILY_API_KEY=` in `.env` does **not** send an empty Bearer header.

---

## 3. Actual Test & Quality Gate Results

### After fixes (local, macOS, Python 3.13.14)

- `uv run ruff format --check .`: **PASS** (`25 files already formatted`)
- `uv run ruff check .`: **PASS** (`All checks passed!`)
- `uv run mypy`: **PASS** (`Success: no issues found in 12 source files`)
- `uv run pytest -v`: **PASS** (`42 passed, 1 deselected in 4.02s`) — increased from 37 baseline tests to 42 with 5 new regression checks/cases (SVG `<a>` handling, `mailto:` deduplication, `0644` permissions, `/solutions/` & `/careers` leadership filtering, hyphenated domain matching, cached `robots.txt` timeout, paraphrased prompt-injection grounding).
- `outputs/output.json` schema check (`TypeAdapter(list[Result]).validate_json(...)`): **PASS** (3 records: `postman.com` success 0.951, `supabase.com` partial 0.398, `vapi.ai` partial 0.618).
- Secret & path scan (`git grep` for API keys, private keys, `/Users/`, `/home/`, `C:\Users`): **PASS** (no secrets or machine-specific paths in tracked files).

### Not re-run locally (environment limits)

- `uv run pytest -m live` and full CLI LLM re-run: **Blocked** locally — no `llama-server`, `ollama`, `LLM_API_KEY`, or `TAVILY_API_KEY` is installed/configured in this environment.
- Local `docker build` / `docker run`: **Blocked** locally — `docker` CLI is not installed on this machine.
- Chrome DevTools MCP browser verification: **Blocked** — `DevToolsActivePort` not found (Chrome remote debugging disabled). Independent live verification was performed using the project's Playwright headless Chromium and web search instead.

---

## 4. Real Extraction & Live Target Verification

### Checked-in `outputs/output.json` (generated by commit `39ee7e7`, Dec 19, 2026)

Public-source verification (via web search and live Playwright crawler diagnostics against the official pages) confirmed all **retained** claims are factually accurate and grounded in official pages:

- **`postman.com` (`success`, 0.951, 3 emails, 3 leaders with LinkedIn):**
  - Overview & audience match `https://www.postman.com/company/about-postman`.
  - `help@postman.com`, `info@postman.com`, and `info-jp@postman.com` verified on official Postman contact pages.
  - Abhinav Asthana (`CEO/Co-Founder`), Abhijit Kane (`Product Architect/Co-Founder`), and Ankit Sobti (`CTO/Co-Founder`) verified on `https://www.postman.com/company/press-media` with LinkedIn URLs.
- **`supabase.com` (`partial`, 0.398, 1 email, 1 leader, 0 LinkedIn):**
  - `help-events@supabase.com` verified on `https://supabase.com/contact-us` (event sponsorships). Compliance emails `legal@`, `privacy@`, `abuse@`, and `security@` are also listed on that page and intentionally filtered out by `GENERIC`.
  - Paul Copplestone (`CEO and Co-Founder`) verified on `https://supabase.com/blog/supabase-series-f`.
  - **Omission:** `company_overview` and `target_audience` are `null`, and co-founder/CTO Ant Wilson is absent. Live Playwright inspection confirmed clean overview/audience excerpts *were* present in the focused retry context (e.g., `supabase.com/company` and `supabase.com/`), so the `null` overview reflects conservative rejection of the local 4B model's phrasing/citations rather than missing website content.
- **`vapi.ai` (`partial`, 0.618, 1 email, 1 leader, 0 LinkedIn):**
  - `support@vapi.ai` verified on `https://docs.vapi.ai/support`.
  - `target_audience` quote verified on `https://vapi.ai/customers` (though phrased as marketing copy rather than a crisp ICP noun phrase).
  - Nathalie Criou (`VP of Product`) verified on `https://vapi.ai/blog/meet-nathalie-criou`.
  - **Omission:** `company_overview` is `null` (even though `vapi.ai/` clearly yielded `"Build, test, and deploy advanced voice AI agents in minutes with Vapi. The platform for developers creating conversational voice AI."`), and founders Jordan Dearsley (CEO) & Nikhil Gupta (CTO) were not captured from crawled first-party pages (external search was disabled).

### Independent live Playwright crawler diagnostic (Dec 19, 2026)

- Pre-fix crawl across all three domains reproduced the `postman.com/product` HTTP 200 snapshot crash, the duplicate `help@postman.com` / `mailto:` link text, and the 11 false-positive `leadership` tags on `supabase.com` `/solutions/` and `/careers`.
- Post-fix targeted live Playwright checks verified:
  - `https://www.postman.com/product`: `ok 200`, 186 blocks, `warning=None`.
  - `https://www.postman.com/company/contact-sales`: clean single `help@postman.com` without duplicate `mailto:` suffix.
  - `supabase.com` `/solutions/no-code`, `/solutions/ai-builders`, `/careers`: 0 `leadership` tags, 11 `third_party_role` tags.

---

## 5. Deployment Verification

- **GitHub Actions CI (baseline `39ee7e7`, run `50458227307`):** Verified via `gh run view 50458227307 --json jobs` — all 3 jobs succeeded:
  - `container` (`docker build -t lead-enrichment-agent .` + `docker run --rm lead-enrichment-agent --help`)
  - `quality (3.11)`
  - `quality (3.13)`
- **GitHub release asset:** Verified via `gh release view v1.0.0` — `walkthrough.mp4` uploaded (3,354,146 bytes, `video/mp4`).
- **Hosted deployment decision:** **Intentionally not deployed** to Railway or another hosted platform. The application is a single-shot batch CLI (`ENTRYPOINT ["lead-enrich"]`) with no web server or database requirement, and no LLM API key is configured in this environment. No paid services, Supabase, Clerk, or Vercel dependencies were provisioned.
- **Note:** Because changes in this audit have not yet been committed/pushed, CI should be re-triggered once committed to confirm the `container`, `quality (3.11)`, and `quality (3.13)` jobs remain green on the updated tree.

---

## 6. Remaining Risks

1. **LLM capability vs. strict grounding:** The local 4B Instruct model left `overview` `null` on `supabase.com` and `vapi.ai` despite strong excerpts in context. Re-running with a stronger JSON-Schema-capable hosted model (or tuned prompt) would likely improve field coverage while preserving provenance checks.
2. **Stale checked-in sample:** `outputs/output.json` reflects baseline commit `39ee7e7` (with `0600` local file mode) rather than a fresh post-fix LLM execution, because no LLM endpoint was available during this audit.
3. **First-party HTTPS scope:** Founders, LinkedIn URLs, and contact addresses published only off-site or behind bot challenges remain missing unless `TAVILY_API_KEY` is configured.
4. **Local Docker unverified:** Container build/run is verified via GitHub Actions on `39ee7e7`, not on the local host (no `docker` binary).

---

## 7. Final Submission Readiness Checklist

- [x] Assignment PDF, codebase, docs, and `outputs/output.json` audited end-to-end.
- [x] High- and medium-priority defects fixed minimally while preserving architecture.
- [x] Regression tests added; Ruff format, Ruff lint, Mypy `--strict`, and Pytest (42/42) pass.
- [x] Live Playwright verification confirms fixes on `postman.com` and `supabase.com`.
- [x] Tracked files scanned clean for secrets and machine-specific paths.
- [x] Baseline CI (`container`, `quality 3.11`, `quality 3.13`) and release video `v1.0.0` independently verified.
- [ ] Commit & push audit fixes to GitHub and verify green CI on the new commit.
- [ ] *(Optional)* Re-run `uv run lead-enrich postman.com supabase.com vapi.ai` with a configured LLM endpoint (ideally a stronger hosted model) to refresh `outputs/output.json` and reduce `null` overviews.
- [ ] Candidate sends submission email to `support@softwarebrio.com` with subject `[AI Intern Submission] - [Your Full Name]`, GitHub link, walkthrough video link, LinkedIn URL, eligibility confirmation, and explicit **Yes / No** answer to the 50/50 TPM screening question.
