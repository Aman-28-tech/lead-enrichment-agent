# Implementation plan and acceptance matrix

Source: SoftwareBrio's four-page **AI Engineer Intern — Practical Take-Home Assignment** and the accompanying `opencode.md` engineering brief. Initial workspace inspection found only those two files, Python 3.13 and `uv`; no source repository, Docker CLI, or configured LLM endpoint.

| ID | Requirement / rubric | Implementation | Acceptance check |
| --- | --- | --- | --- |
| R1 | List input; automate browsing (30%) | `cli.py`, `pipeline.py`, `browser.py`, `discovery.py` | Run the CLI with the three required domains. A Chromium fixture renders delayed JS and exposes links after load. |
| R2 | Relevant navigation and bounds (30%; bonus) | Canonical URLs, breadth frontier scored against missing evidence, page/depth/time limits | Tests cover deduplication, prioritization and depth; live evidence comes from discovered pages. |
| R3 | Public pages only; failure resilience (20%) | `network.py`, non-persistent contexts, robots checks, retries, typed diagnostics | Reject private destinations, disallowed pages and out-of-scope redirects; bounded timeouts and 429 retries; a broken domain cannot stop peers. |
| R4 | Clean, compact LLM context (25%) | `browser.py`, `processing.py` | Send only ranked, deduplicated text and public link candidates; test token limits and an injection fixture. |
| R5 | Strict structured LLM extraction (25%) | `provider.py`, `models.py`, `evidence.py` | Strict JSON Schema plus Pydantic; malformed replies receive bounded repair; retain only source-supported claims, with missing fields null/empty. |
| R6 | Provenance, explainable confidence and costs | `evidence.py`, `pipeline.py`, `models.py` | Check source snippets, confidence endpoints, status, visited URLs, timings and observed provider usage; unpriced costs stay null. |
| R7 | Optional conditional founder LinkedIn search | `search.py` | Disabled without credentials; fixture verifies matching and rejection of ambiguous results. |
| R8 | Quality and deployment (15%) | `pyproject.toml`, CI, Dockerfile, README and `docs/` | Install cleanly, run Ruff, Mypy and Pytest, validate JSON, and scan project files for accidentally committed credentials. |
| R9 | Three-domain generated sample and measured evaluation | `outputs/output.json`, `docs/EVALUATION.md` | Run actual browser and model on Postman, Supabase and Vapi; inspect each retained field against its excerpts; record limitations. |
| R10 | Submission and walkthrough (10%) | GitHub project, `docs/DEMO.md`, and a 2–3 minute walkthrough | Show code, a real CLI run and output. Candidate confirms eligibility, answers the 50/50 question and includes their LinkedIn URL in the submission email. |

## Phases

1. Establish the package structure, architecture, decisions and contract.
2. Implement safe browsing, content processing, provider, evidence verification and the batch CLI.
3. Exercise normal and failed paths with fixture Chromium and mocked HTTP/model responses; configure quality gates.
4. Run a real model and the three targets, inspect evidence, and record runtime, coverage and usage.
5. Verify clean install and output, finish deployment and walkthrough materials, then prepare the submission.

Failure scenarios considered up front: unreachable browser or site, disallowed robots path, DNS/private redirect, off-site redirect, transient HTTP failures, CAPTCHA, sparse rendered DOM, malformed or injected model output, missing person-to-profile association, and interrupted output writes.
