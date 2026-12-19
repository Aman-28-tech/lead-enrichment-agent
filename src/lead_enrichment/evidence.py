"""Ground model claims in exact displayed excerpts and compute coverage confidence.

Exact identifiers receive stronger checks than summaries. Lexical support is a
conservative filter for prose, not semantic entailment or a correctness guarantee.
"""

import re
from dataclasses import dataclass, field
from urllib.parse import urlsplit

from .browser import HTTP_URL
from .discovery import in_scope
from .models import Contact, Draft, Evidence, Leader, ProseClaim, sentence_count
from .processing import (
    AUDIENCE,
    MAX_WHOLE_EXCERPT,
    ROLE,
    THIRD_PARTY,
    Context,
    Unit,
    clean,
    emails,
    leadership_source,
    profile,
)

STOP = set(
    "about all also and are because been being both built can company does each for from has have "
    "helps into its more most offer offers one only other over platform provides service such than "
    "that the their them these they this those through together tools use used users using was "
    "were what when where which who will with work works would your you an as at be by in is it "
    "of on or so to we".split()
)
WORD = re.compile(r"[^\W_]+", re.UNICODE)
LINK = re.compile(r"https://(?:(?:www|[a-z]{2})\.)?linkedin\.com/in/[a-z0-9_-]+/?", re.I)
TYPOGRAPHIC = str.maketrans("\u2018\u2019\u201c\u201d\u2013\u2014\u2011", "''\"\"---")


@dataclass
class Grounded:
    overview: str | None = None
    overview_evidence: list[Evidence] = field(default_factory=list)
    audience: str | None = None
    audience_evidence: Evidence | None = None
    contacts: list[Contact] = field(default_factory=list)
    leaders: list[Leader] = field(default_factory=list)
    rejected: int = 0


def source(unit: Unit, quote: str) -> Evidence:
    return Evidence(url=HTTP_URL.validate_python(unit.url), quote=quote, origin="company_site")


def exact_quote(context: Context, source_id: str, quote: str) -> tuple[Unit, str] | None:
    unit = context.sources.get(source_id)
    needle = clean(quote)
    if unit is None or len(needle) < 8:
        return None
    # Preserve original casing in published evidence.
    match = re.search(
        re.escape(needle.translate(TYPOGRAPHIC)), unit.text.translate(TYPOGRAPHIC), flags=re.I
    )
    return (unit, unit.text[match.start() : match.end()]) if match else None


def _terms(text: str) -> set[str]:
    return {
        word.rstrip("s")
        for word in WORD.findall(text.casefold())
        if len(word) > 2 and word not in STOP
    }


def _supported(claim: ProseClaim, context: Context, field: str) -> Evidence | None:
    citation = claim.citation
    if citation.quote is None:
        unit = context.sources.get(citation.source_id)
        if (
            unit is None
            or field not in unit.tags
            or "third_party_role" in unit.tags
            or not 8 <= len(unit.text) <= MAX_WHOLE_EXCERPT
        ):
            return None
        return source(unit, unit.text) if _supports_text(claim.text, unit.text, 0.65) else None
    match = exact_quote(context, citation.source_id, citation.quote)
    if not match:
        # Recover a miscited ID only if the verbatim excerpt resolves to one source page.
        if citation.source_id not in context.sources:
            return None
        matches = {
            candidate[0].url: candidate
            for source_id in context.sources
            if (candidate := exact_quote(context, source_id, citation.quote))
        }
        if len(matches) != 1:
            return None
        match = next(iter(matches.values()))
    unit, quote = match
    return source(unit, quote) if _supports_text(claim.text, quote, 0.48) else None


def _supports_text(text: str, quote: str, threshold: float) -> bool:
    terms = _terms(text)
    return (
        bool(terms)
        and len(terms & _terms(quote)) / len(terms) >= threshold
        and not (set(re.findall(r"\d+", text)) - set(re.findall(r"\d+", quote)))
    )


def folded(text: str) -> str:
    return " ".join(WORD.findall(text.casefold()))


def _occurs(value: str, text: str) -> bool:
    return f" {folded(value)} " in f" {folded(text)} "


def _profile_candidates(name: str, records: list[Unit]) -> dict[str, Evidence]:
    profiles: dict[str, Evidence] = {}
    parts = folded(name).split()
    if len(parts) < 2:
        return profiles
    for unit in records:
        for raw in LINK.findall(unit.text):
            url = profile(raw)
            if not url:
                continue
            slug = urlsplit(url).path.split("/")[-1].lower()
            # Require either a full-name slug, or the name in a short card/link with one profile.
            explicit = _occurs(name, unit.text) and len(LINK.findall(unit.text)) == 1
            named_slug = any(
                re.fullmatch(re.escape(separator.join(parts)) + r"(?:-[a-z0-9]+)?", slug)
                for separator in ("", "-")
            )
            if explicit or named_slug:
                position = unit.text.find(raw)
                quote = unit.text[max(0, position - 135) : position + len(raw) + 15].strip()[-260:]
                profiles[url] = source(unit, quote)
    return profiles


def _contacts(records: list[Unit], domain: str) -> list[Contact]:
    seen: dict[str, Contact] = {}
    for unit in records:
        for email in sorted(emails(unit.text)):
            if email in seen or not in_scope(email.split("@")[-1], domain):
                continue
            match = re.search(re.escape(email), unit.text, re.I)
            quote = (
                unit.text[max(0, match.start() - 65) : match.end() + 65].strip()[:260]
                if match
                else email
            )
            # Percent-encoded link addresses should cite the original encoded URL instead.
            if not match:
                quote = next(
                    (word[:260] for word in unit.text.split() if email in emails(word)), ""
                )
            if len(quote) >= 8:
                seen[email] = Contact(email=email, evidence=source(unit, quote))
    return list(seen.values())[:20]


def _owns_role(domain: str, unit: Unit, title: str, quote: str) -> bool:
    path = urlsplit(unit.url).path
    if THIRD_PARTY.search(path) or "third_party_role" in unit.tags:
        return False
    brand = re.escape(folded(domain.split(".")[0]))
    words = folded(quote)
    role = re.escape(folded(title))
    if re.search(rf"\b(?:{role} (?:at|of) {brand}|{brand}(?: s)? {role})\b", words, re.I):
        return True
    if re.search(rf"\b(?:joined|joins) {brand} as (?:the |its )?{role}\b", words, re.I):
        return True
    if re.search(r"\b(?:at|from)\s+[A-Z]", title) and not re.search(rf"\b{brand}\b", title, re.I):
        return False
    return "company_byline" in unit.tags or leadership_source(unit.url)


def ground(draft: Draft | None, context: Context, records: list[Unit], domain: str) -> Grounded:
    result = Grounded(contacts=_contacts(records, domain))
    if draft is None:
        return result
    if len(draft.overview) == 2:
        claims = draft.overview
        excerpt_a, excerpt_b = (_supported(claim, context, "overview") for claim in claims)
        texts = [claim.text for claim in claims]
        if (
            excerpt_a
            and excerpt_b
            and folded(texts[0]) != folded(texts[1])
            and all(sentence_count(text) == 1 and text[-1] in ".!?" for text in texts)
        ):
            result.overview = " ".join(texts)
            result.overview_evidence = [excerpt_a, excerpt_b]
        else:
            result.rejected += 1
    elif draft.overview:
        result.rejected += 1
    if draft.target_audience:
        proof = _supported(draft.target_audience, context, "audience")
        audience = draft.target_audience.text
        if proof and AUDIENCE.search(audience) and not re.search(r"\d", audience):
            result.audience = draft.target_audience.text
            result.audience_evidence = proof
        else:
            result.rejected += 1
    for claim in draft.contact_emails:
        match = exact_quote(context, claim.citation.source_id, claim.citation.quote)
        if not match or claim.text.lower() not in emails(match[1]):
            result.rejected += 1
    seen: set[str] = set()
    for person in draft.leadership:
        name_key = folded(person.name)
        if name_key in seen:
            continue
        match = exact_quote(context, person.citation.source_id, person.citation.quote)
        if (
            not match
            or len(name_key.split()) < 2
            or not ROLE.search(person.title)
            or not _occurs(person.name, match[1])
            or not _occurs(person.title, match[1])
            or not _owns_role(domain, match[0], person.title, match[1])
        ):
            result.rejected += 1
            continue
        unit, quote = match
        linked = _profile_candidates(person.name, records)
        selected = next(iter(linked)) if len(linked) == 1 else None
        if person.linkedin_url and profile(person.linkedin_url) != selected:
            result.rejected += 1
        result.leaders.append(
            Leader(
                name=person.name,
                title=person.title,
                evidence=source(unit, quote),
                linkedin_url=HTTP_URL.validate_python(selected) if selected else None,
                linkedin_evidence=linked.get(selected) if selected else None,
            )
        )
        seen.add(name_key)
    return result


def confidence(data: Grounded) -> float:
    def quality(item: Evidence) -> float:
        if item.origin == "search_result":
            return 0.65
        path = item.url.path or "/"
        return 0.85 if re.search(r"/(?:blog|press|news)(?:[-/]|$)", path) else 1.0

    overview = min((quality(item) for item in data.overview_evidence), default=0)
    audience = quality(data.audience_evidence) if data.audience_evidence else 0
    contact = max((quality(item.evidence) for item in data.contacts), default=0)
    leader = max((quality(item.evidence) for item in data.leaders), default=0)
    profile_quality = max(
        (quality(person.linkedin_evidence) for person in data.leaders if person.linkedin_evidence),
        default=0,
    )
    return round(
        0.29 * overview + 0.22 * audience + 0.16 * contact + 0.28 * leader + 0.05 * profile_quality,
        3,
    )
