# Architecture

`CLI → bounded domain workers → scoped Chromium → ranked evidence → OpenAI-compatible endpoint → validated, source-backed JSON`

Each worker opens one non-persistent browser context and crawls independently. A deterministic frontier replans after each page based on gaps in company description, audience, contact and leadership signals. No model can issue browser commands. A failed domain produces its own record; results retain input order.

The browser extracts text blocks and a link inventory from the rendered DOM. Page fragments become indexed evidence units. The model sees only a token-bounded JSON serialization of the relevant evidence and has no credentials or tools. The validator resolves source IDs and exact quotes against the supplied units; contact addresses and profile links also need deterministic matches.

A loopback HTTPS CONNECT proxy restricts browser egress to the site's host family, validates all DNS answers, and connects to a vetted literal address while Chromium verifies the site's TLS certificate. Request filtering blocks unrelated resources and applies cached robots rules to documents. Untrusted website URLs never become LLM or search endpoints.

When an OS resolver supplies a synthesized NAT64 address alongside the identical
public IPv4 destination, only the IPv4 address is used. The proxy never dials the
synthetic address.

Provider calls have their own timeouts, retry and repair budgets. Model token counters are consumed per domain, and priced only when an operator supplies rates. Atomic replacement avoids leaving a half-written final report.

If a valid reply cannot substantiate a two-sentence overview, one focused
pass can use a smaller set of descriptive excerpts. That pass cannot replace
contacts, audience, or leadership, and its usage is added to the same record.
