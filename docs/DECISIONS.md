# Decision log

| Phase | Decision | Trade-off |
| --- | --- | --- |
| Architecture | Use a deterministic gap-aware frontier and one extraction stage. | Replans on discovered evidence without the cost, unpredictability or tool access of an LLM browser controller. |
| Architecture | Use Chromium with isolated contexts and a scoped HTTPS proxy that pins validated DNS addresses. | Supports rendering while limiting cross-site access; sites reliant on third-party scripts or HTTP-only servers can have less coverage. |
| Architecture | Use OpenAI-compatible chat JSON Schema with a bounded compatibility fallback. | Works with hosted or local models; JSON compatibility mode requires stronger output checking after generation. |
| Architecture | Verify excerpts and exact identifiers, calculate confidence in application code, represent missing data explicitly. | A verbatim excerpt proves provenance, but does not by itself establish entailment, timeliness, or correctness. |
| Architecture | Opt-in external search for founder profiles only. | Sends a small public name/company query, and rejects ambiguous results rather than attaching the highest ranked profile. |
| Live review | Add source-ownership checks for leadership and reserve prompt space across fields. | The first run matched exact executive names from customer testimonials. An exact name/title pair alone is insufficient; reject testimonial/investor sections or require explicit company affiliation away from official team/about pages. |
| Live review | Use a local 4B Instruct model for the measured run. | Reproducible without paid credentials; runtime depends on the machine and label quality still requires evidence review. |
| Live review | Make one narrower overview request when a valid first reply lacks a grounded overview. | An extra request can recover a useful description without loosening citation checks; its token usage and runtime are included. |
| Live review | Drop redundant OS-synthesized NAT64 answers rather than dialing them. | Allows the verified IPv4 address to work on dual-stack networks; unmatched aliases and any private DNS answers still fail closed. |
| Final QA | Let prose cite a short, field-marked excerpt by ID. | Removes a copying step for the model. The saved proof is verbatim and whole-excerpt selections must meet a higher lexical threshold. |
| Final QA | Focus the existing recovery pass on overview and audience. | Can recover after an incomplete or malformed primary reply; it cannot overwrite validated fields or run after a provider outage. |
| Final QA | Fall back to exact first-party product language or an explicit leadership appointment after model recovery. | Improves recall when paraphrased model output fails grounding. Keeps original excerpts and the existing confidence calculation; site marketing claims are still attributed to their source. |
