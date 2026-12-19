# Architecture

`CLI → bounded domain workers → scoped Chromium → ranked evidence → OpenAI-compatible endpoint → validated, source-backed JSON`

Each worker opens one non-persistent browser context and crawls independently. A deterministic frontier replans after each page based on gaps in company description, audience, contact and leadership signals. No model can issue browser commands. A failed domain produces its own record; results retain input order.

The browser extracts text blocks and a link inventory from the rendered DOM. Page fragments become indexed evidence units. The model sees only token-bounded, field-labeled excerpts and has no credentials or tools. The validator resolves exact quotes against the supplied units. For overview and audience, the model can also cite an entire short excerpt tagged for that field by ID; the validator copies it verbatim and requires higher lexical support than a quoted span. Contact addresses and profile links still need deterministic matches.

A loopback HTTPS CONNECT proxy restricts browser egress to the site's host family, validates all DNS answers, and connects to a vetted literal address while Chromium verifies the site's TLS certificate. Request filtering blocks unrelated resources and applies cached robots rules to documents. Untrusted website URLs never become LLM or search endpoints.

When an OS resolver supplies a synthesized NAT64 address alongside the identical
public IPv4 destination, only the IPv4 address is used. The proxy never dials the
synthetic address.

Provider calls have their own timeouts, retry and repair budgets. Model token counters are consumed per domain, and priced only when an operator supplies rates. Atomic replacement avoids leaving a half-written final report.

A parseable reply with the expected top-level keys may retain individually valid
fields after dropping invalid fields or list entries. The remaining draft is
validated against the complete schema and then grounded normally.

If the full reply leaves a gap, one focused pass can select short offer,
capability, and audience phrases from a smaller set of descriptive excerpts.
The app renders offer and capability as two sentences and validates the
citations. If leadership is missing and credible candidates were crawled, up to
three leadership excerpts also go into the focused prompt; those claims still
need exact names, titles, and quotes. The pass can run after a malformed reply,
cannot replace any accepted fields, and does not run after a provider outage.
Its usage is added to the same record.

If model recovery still leaves an overview or leadership gap, a conservative
extractive fallback can use two qualifying product sentences from first-party
home or company pages, or an explicit company appointment. The fallback
preserves the source wording and makes only limited grammatical edits; it
does not guess an audience, a title, or a profile link.
