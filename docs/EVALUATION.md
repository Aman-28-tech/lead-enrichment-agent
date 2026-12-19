# Evaluation

## Method

- Run the packaged CLI against `postman.com`, `supabase.com`, and `vapi.ai` with
  Chromium and a real local OpenAI-compatible `llama-server`, using strict
  JSON Schema mode.
- Validate the saved JSON against `Result`, inspect resulting excerpts against
  official source pages, and count each populated output field once per domain.
  Fields marked `null` or `[]` are missing. This is a coverage check, not a recall
  benchmark against a complete set of known contacts and executives.
- Compare the actual provider token counters with the separate application
  context estimate. A token estimate is not a count of all scraped material
  or a billing counter.
- Use repeatable fixtures to test failures that a live sample might not
  encounter: 404, timeouts, 429, a blocked domain, malformed model replies,
  dangerous destinations, and untrusted content.

## Reproduce

The measured machine was Apple Silicon with 8 GB RAM, Python 3.13, Playwright
1.58.0, and `llama-server` b13494. The model was Unsloth's
`Qwen3-4B-Instruct-2507-Q4_K_M.gguf` at revision
`a06e946bb6b655725eafa393f4a9745d460374c9` (SHA-256
`3605803b982cb64aead44f6c1b2ae36e3acdb41d8e46c8a94c6533bc4c67e597`),
served with an 8,192-token context and one generation slot.

```sh
LLM_BASE_URL=http://127.0.0.1:8081/v1 LLM_MODEL=qwen3-4b-instruct \
LLM_FORMAT=schema LLM_TIMEOUT_S=180 MAX_PAGES=10 PAGE_TIMEOUT_S=15 CRAWL_TIMEOUT_S=85 CONTEXT_TOKENS=3200 \
LLM_INPUT_USD_PER_MILLION=0 LLM_OUTPUT_USD_PER_MILLION=0 \
uv run lead-enrich postman.com supabase.com vapi.ai -o outputs/reproduction.json
```

The model was local, so the token rates are explicitly zero. No external
profile search was enabled. Public pages can change between runs.

## Final QA run: December 19, 2026

The updated CLI generated [`outputs/output.json`](../outputs/output.json) with
**12 of 12 field groups populated**, up from 9 of 12 in `39ee7e7`. All three
domains returned `success`. The 30 page visits returned HTTP 200. The checked-in
file passed the strict `Result` schema, and 22 evidence items were independently
checked against text, descriptions, or profile links on 12 official pages.

| Domain | Field groups | Confidence | Provider tokens | Duration |
| --- | ---: | ---: | ---: | ---: |
| `postman.com` | 4/4 → 4/4 | 0.951 → 0.907 | 4,343 → 6,017 | 134.30 s → 132.83 s |
| `supabase.com` | 2/4 → 4/4 | 0.398 → 0.908 | 6,471 → 5,698 | 151.27 s → 115.33 s |
| `vapi.ai` | 3/4 → 4/4 | 0.618 → 0.908 | 6,074 → 5,644 | 111.95 s → 72.84 s |
| **Batch** | **9/12 → 12/12** | — | **16,888 → 17,359** | **248.32 s → 192.52 s** |

The model made six requests and reported 15,598 prompt and 1,761 completion
tokens. Metered model API charges were **$0.00**. Both runs used the same local
model and environment settings; network conditions, model queueing, and site
content can vary. These are observed run times, not a controlled speed benchmark.

- **Postman:** The [press page](https://www.postman.com/company/press-media)
  supplies both overview excerpts and three founders with LinkedIn profiles.
  The [product page](https://www.postman.com/product) supports a more specific
  audience. The confidence score decreased because the unchanged formula weights
  the press page below the previous about page. Counts in the overview are
  Postman's published figures.
- **Supabase:** Its [company page](https://supabase.com/company) and
  [homepage](https://supabase.com/) supply the overview. The
  [AI Builders page](https://supabase.com/solutions/ai-builders) supports
  one identified audience segment, not an exhaustive ICP.
- **Vapi:** The [homepage](https://vapi.ai/) supports both overview sentences
  and the developer audience. Its [appointment announcement](https://vapi.ai/blog/meet-nathalie-criou)
  explicitly identifies Nathalie Criou as VP of Product.

All three overviews used the extractive fallback after model-generated summaries
failed grounding. Vapi's role was recovered from its first-party announcement.
No unsupported provider draft was published. Supabase and Vapi still have null
LinkedIn URLs; optional external search was not configured for this run.

## Original submitted run: December 19, 2026

This section refers to the historical report at
[`39ee7e7`](https://github.com/Aman-28-tech/lead-enrichment-agent/blob/39ee7e7/outputs/output.json).

The CLI generated that report in **248.32 s**
of wall time. All 30 page outcomes were HTTP 200, and all three domains yielded
grounded data. Fields in the coverage column are overview, audience, generic
contact, and leadership; a LinkedIn URL is optional.

| Domain | Status | Coverage | Emails | People (with profiles) | Per-site duration | Model calls | Prompt / completion tokens |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| `postman.com` | Success | 4/4 | 3 | 3 (3) | 134.30 s | 1 | 3,718 / 625 |
| `supabase.com` | Partial | 2/4 | 1 | 1 (0) | 151.27 s | 2 | 5,632 / 839 |
| `vapi.ai` | Partial | 3/4 | 1 | 1 (0) | 111.95 s | 2 | 5,444 / 630 |

**Total:** 9 of 12 field groups populated, 16,888 provider tokens over five
requests, and $0.00 metered model API charges. The three workers had 3,196,
4,443 and 4,445 context tokens across their model passes, respectively. The
second pass uses its own smaller context budget. Per-site times include model
queueing and overlap; they do not add up to the batch wall time.
The saved JSON passed schema validation, and 17 evidence items were rechecked
against the rendered text or links on nine official pages.

- **Postman:** The [about page](https://www.postman.com/company/about-postman)
  supports the product description and developer audience. The
  [contact page](https://www.postman.com/company/contact-us) and
  [sales page](https://www.postman.com/company/contact-sales) list the addresses.
  The [press page](https://www.postman.com/company/press-media) identifies all
  three founders by role and links to their profiles.
- **Supabase:** The [contact page](https://supabase.com/contact-us) lists the
  events address. The [Series F post](https://supabase.com/blog/supabase-series-f)
  labels Paul Copplestone “CEO and Co-Founder.” The overview and audience were
  left null after validation; the output does not imply that the site lacks
  information about its product or users.
- **Vapi:** The [customers page](https://vapi.ai/customers) describes the
  audience, the [support page](https://docs.vapi.ai/support) lists the contact
  address, and the [announcement](https://vapi.ai/blog/meet-nathalie-criou)
  records Nathalie Criou joining as VP of Product. The overview was left null
  after the focused retry could not substantiate both sentences.

## Findings from the initial run

An initial three-domain run exposed a precision issue: a model can quote a
customer executive's exact name and title and still assign the executive to the
wrong company. The validator was tightened to reject customer/contact page
attributions and investor sections. Off-page leadership citations now need
company ownership declared in the quote or a byline on a first-party funding
announcement. The regression suite includes the misattribution failure.

A later run failed closed after trouble fetching Vapi's robots file. In a
subsequent run, the OS resolver returned DNS64 aliases alongside public IPv4
answers. The proxy now discards only aliases with a matching, independently
validated IPv4 answer. Private, unmatched, or otherwise unsafe answers still
cause rejection. Robots lookups retry transient errors within budget and
continue to treat explicit access denials as final.

## Known limits

- The first-party HTTPS scope, depth and page caps limit recall. Information
  behind login, bot challenges, out-of-scope redirects, or unpublished sources
  stays missing.
- Browser excerpts preserve rendered words but normalize whitespace, and adjacent
  name/title fields may be joined with `|`. Matching a rendered excerpt supports
  provenance; it does not independently confirm a company's claims, current
  personnel, or coverage of all team members.
- LinkedIn links require a supported same-site relationship or optional external
  corroboration. A missing link does not affect the domain's success status.
- The default context tokenizer estimates prompt size; the model's tokenizer
  and prompt wrapper are different. API spend estimates are flat token-rate
  estimates and omit compute, energy, search billing, and provider-specific
  discounts.

## Quality checks

- Local Ruff lint and format check, Mypy strict mode, and all 52 deterministic
  tests passed on the updated implementation. The updated source was also
  verified in [GitHub Actions](https://github.com/Aman-28-tech/lead-enrichment-agent/actions/runs/50466847275).
- GitHub Actions built the Docker image and executed its CLI help smoke test.
  The same workflow ran lint, typing checks and Chromium fixture tests on
  Ubuntu with Python 3.11 and 3.13.
- Repository files were checked for private keys, API token patterns and
  machine-specific paths. The shipped `.env.example` contains no credentials.
