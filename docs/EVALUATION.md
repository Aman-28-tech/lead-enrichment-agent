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
LLM_FORMAT=schema LLM_TIMEOUT_S=180 MAX_PAGES=10 CRAWL_TIMEOUT_S=85 CONTEXT_TOKENS=3200 \
LLM_INPUT_USD_PER_MILLION=0 LLM_OUTPUT_USD_PER_MILLION=0 \
uv run lead-enrich postman.com supabase.com vapi.ai -o outputs/reproduction.json
```

The model was local, so the token rates are explicitly zero. No external
profile search was enabled. Public pages can change between runs.

## Findings from the initial run

An initial three-domain run exposed a precision issue: a model can quote a
customer executive's exact name and title and still assign the executive to the
wrong company. The validator was tightened to reject customer/contact page
attributions and investor sections. Off-page leadership citations now need
company ownership declared in the quote, and ranking prioritizes first-party
company and announcement content. The regression suite includes this failure.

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
