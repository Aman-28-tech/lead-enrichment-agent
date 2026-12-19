# 2–3 minute walkthrough

[Download the 2:28 terminal walkthrough](https://github.com/Aman-28-tech/lead-enrichment-agent/releases/download/v1.0.0/walkthrough.mp4).
It shows a real run with compressed waiting time and synthesized narration.

| Time | Screen | Narration cues |
| --- | --- | --- |
| 0:00–0:20 | README and the sample row structure | “This takes company domains and produces structured, source-backed enrichment with explicit missing values.” |
| 0:20–0:45 | `pipeline.py`, then `browser.py` and `provider.py` | Point to the gap-directed link ranking, Chromium scope, strict model schema and local validation. Show configuration names without opening `.env`. |
| 0:45–1:10 | Terminal: `uv run lead-enrich postman.com supabase.com vapi.ai -o outputs/demo.json` | Use the configured endpoint. While it runs, explain bounded retries, isolated failures and why the model receives excerpts. Cut or speed up idle waiting if needed. |
| 1:10–1:55 | Terminal report / sample JSON | Open an overview citation, an exact contact example, and a leadership entry. Show a null field, page outcomes and token counters. |
| 1:55–2:25 | `docs/EVALUATION.md` and terminal quality checks | Explain the confidence score as evidence-weighted coverage. Show Ruff, Mypy and Pytest; call out site access and model limitations. |

## Submission

Send to `support@softwarebrio.com` with subject
`[AI Intern Submission] - [Your Full Name]`. Include the GitHub link, the 2–3 minute
recording link, your LinkedIn URL, and your own explicit **Yes** or **No** answer:

> Are you 100% comfortable spending roughly 50% of your time on technical project
> coordination—specifically testing code/deliverables submitted by other
> stakeholders, tracking deadlines/boards, and writing documentation alongside
> your AI engineering work?

Confirm that you meet the assignment eligibility criteria before submitting.
