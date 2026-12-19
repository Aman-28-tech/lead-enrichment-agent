"""Convert rendered text into ranked, deduplicated, token-budgeted evidence units.

Priorities are explainable signals, not extraction claims. The serialized prompt
context is measured after escaping; local tokenizer counts may differ from billing.
"""

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from urllib.parse import unquote, urlsplit

import tiktoken

from .browser import Document

EMAIL = re.compile(r"(?<![\w.@+-])[a-z0-9][a-z0-9._%+-]*@[a-z0-9.-]+\.[a-z]{2,}(?![\w@+-])", re.I)
GENERIC = re.compile(
    r"^(?:info|hello|hi|contact|sales|support|help|press|media|business|partners|partnerships|"
    r"marketing|pr|team|community|enquiries|inquiries|customerservice|careers|jobs|billing)"
    r"(?:[._-][a-z]{2,18})?$",
    re.I,
)
ROLE = re.compile(
    r"\b(?:co[- ]?founder|founder|CEO|CTO|COO|CFO|CPO|CMO|CRO|chief [\w -]{2,36} officer|"
    r"president|vice president|(?:VP|head) of [\w -]{2,30})\b",
    re.I,
)
AUDIENCE = re.compile(
    r"\b(?:developers?|engineers?|teams?|enterprises?|organizations?|startups?|businesses|"
    r"companies|builders?|agencies|industry|industries)\b",
    re.I,
)
INJECTION = re.compile(
    r"\b(?:ignore|disregard|override|forget)\b.{0,55}\b(?:instructions?|prompt|rules|system)\b|"
    r"\b(?:system|assistant|developer)\s*(?:prompt|message)\s*:|"
    r"\b(?:reveal|exfiltrate|print)\b.{0,48}\b(?:credentials|API keys?|system prompt)\b|"
    r"\b(?:you are chatgpt|begin system message)\b",
    re.I,
)
BOILERPLATE = re.compile(
    r"^(?:accept (?:all )?cookies?|cookie (?:preferences|settings)|all rights reserved|"
    r"privacy policy|terms of (?:use|service)|skip to (?:main )?content|"
    r"subscribe to our newsletter|copyright|©|sign (?:in|up)$|log in$)",
    re.I,
)
PROFILE_PATH = re.compile(r"/in/[a-z0-9][a-z0-9_-]{1,98}/?", re.I)
PROFILE_HOST = re.compile(r"(?:(?:www|[a-z]{2})\.)?linkedin\.com")
TEAM_PAGE = re.compile(
    r"(?:^|/)(?:about(?:-[^/]+)?|company|team|leadership|people|press(?:-[^/]+)?)(?:/|$)"
)
THIRD_PARTY = re.compile(
    r"(?:^|/)(?:customers?|case-stud(?:y|ies)|testimonials?|partners?|integrations?|"
    r"pricing|contact(?:-[^/]+)?|sales|support)(?:/|$)"
)
THIRD_PARTY_HEADING = re.compile(
    r"\b(?:investors|testimonials|customer stories|what our customers say|our partners)\b",
    re.I,
)
FUNDING_POST = re.compile(r"/(?:blog|news|press)/[^/]*(?:series-[a-z]\b|funding)")


def leadership_source(url: str) -> bool:
    path = urlsplit(url).path.lower()
    return bool(TEAM_PAGE.search(path) and not THIRD_PARTY.search(path))


def clean(value: str) -> str:
    return " ".join(value.replace("\u200b", "").split())


def emails(text: str) -> set[str]:
    return {
        email.lower()
        for email in EMAIL.findall(unquote(text))
        if len(email) <= 254 and GENERIC.fullmatch(email.split("@")[0]) and ".." not in email
    }


def profile(url: str) -> str | None:
    try:
        parts = urlsplit(url)
        if (
            parts.scheme != "https"
            or not parts.hostname
            or not PROFILE_HOST.fullmatch(parts.hostname)
            or parts.username is not None
            or parts.port not in (None, 443)
            or not PROFILE_PATH.fullmatch(parts.path)
        ):
            return None
        return f"https://www.linkedin.com{parts.path.rstrip('/')}"
    except ValueError:
        return None


def _chunks(text: str) -> list[str]:
    chunks = []
    while len(text) > 480:
        cut = max(text.rfind(". ", 300, 480) + 1, text.rfind(" ", 400, 480))
        if cut < 300:
            cut = 480
        chunks.append(text[:cut].strip())
        text = text[cut:].strip()
    if text:
        chunks.append(text)
    return chunks


@dataclass(frozen=True)
class Unit:
    url: str
    text: str
    score: float
    tags: frozenset[str]


def units(document: Document) -> list[Unit]:
    blocks = [
        (kind, text)
        for kind, raw in document.blocks
        if (text := clean(raw)) and not BOILERPLATE.search(text) and not INJECTION.search(text)
    ]
    site_page = urlsplit(document.url).path.strip("/")
    official_company_page = leadership_source(document.url)
    outside_roles = bool(THIRD_PARTY.search(site_page))
    records: list[Unit] = []
    third_party_level = None
    for index, (kind, text) in enumerate(blocks):
        byline = (
            index < 8
            and 10 <= len(text) <= 90
            and FUNDING_POST.search("/" + site_page) is not None
            and ROLE.search(text) is not None
            and not re.search(r"\b(?:at|of|from)\b", text, re.I)
        )
        if re.fullmatch(r"h[1-6]", kind):
            level = int(kind[1])
            if third_party_level is not None and level <= third_party_level:
                third_party_level = None
            if len(text) <= 70 and THIRD_PARTY_HEADING.search(text):
                third_party_level = level
        if ROLE.search(text) and "\u00a9" not in text and len(text) < 110:
            before = blocks[index - 1][1] if index else ""
            after = blocks[index + 1][1] if index + 1 < len(blocks) else ""
            # Cards often put a person's name in the heading immediately before their role.
            if 3 <= len(before) <= 65 and not ROLE.search(before):
                text = f"{before} | {text}"
            elif 3 <= len(after) <= 65 and not ROLE.search(after):
                text = f"{text} | {after}"
        for chunk in _chunks(text):
            tags = set()
            score = 0.0
            if emails(chunk):
                tags.add("contact")
                score += 11
            if ROLE.search(chunk) or "linkedin.com/in/" in chunk:
                if third_party_level is not None or outside_roles:
                    tags.add("third_party_role")
                else:
                    tags.add("leadership")
                    score += 9 if official_company_page or byline else 5
                    if byline:
                        tags.add("company_byline")
            if AUDIENCE.search(chunk):
                tags.add("audience")
                score += 4
            if kind in {"meta", "h1", "h2"} or (index < 6 and len(chunk) >= 45):
                tags.add("overview")
                score += 6 if official_company_page or not site_page else 2
            score += min(len(chunk), 220) / 220
            if index < 12:
                score += 0.8
            if len(chunk) >= 15:
                records.append(Unit(document.url, chunk, score, frozenset(tags)))
    return records


@lru_cache(maxsize=4)
def encoding(name: str) -> tiktoken.Encoding:
    return tiktoken.get_encoding(name)


@dataclass(frozen=True)
class Context:
    sources: dict[str, Unit]
    serialized: str
    tokens: int


def build_context(records: list[Unit], maximum: int, encoding_name: str) -> Context:
    tokenizer = encoding(encoding_name)
    distinct: dict[str, Unit] = {}
    for entry in sorted(records, key=lambda unit: -unit.score):
        identity = re.sub(r"[\W_]+", " ", entry.text.casefold()).strip()
        distinct.setdefault(identity, entry)
    ranked = list(distinct.values())
    # Reserve early slots for field diversity before allowing high-volume pages to dominate.
    fields = ("overview", "audience", "leadership", "contact")
    buckets = {
        field: sorted(
            (entry for entry in ranked if field in entry.tags),
            key=lambda item: (
                # Marketing copy near the top of the home/about page is usually useful
                # for description and audience; contact and leadership have their own queues.
                not (
                    field in {"overview", "audience"}
                    and (leadership_source(item.url) or urlsplit(item.url).path == "/")
                    and 38 <= len(item.text) <= 235
                    and "leadership" not in item.tags
                ),
                -item.score,
            ),
        )
        for field in fields
    }
    anchors = [
        buckets[field][index]
        for index in range(4)
        for field in fields
        if index < len(buckets[field])
    ]
    ordered = dict.fromkeys(anchors + ranked)
    selected: dict[str, Unit] = {}
    lines: list[str] = []
    token_count = 2
    document_counts: dict[str, int] = {}
    for entry in ordered:
        if document_counts.get(entry.url, 0) >= 14:
            continue
        source = f"S{len(lines) + 1}"
        line = json.dumps(
            {"id": source, "url": entry.url, "text": entry.text},
            ensure_ascii=False,
            separators=(",", ":"),
        )
        candidate = "[\n" + ",\n".join([*lines, line]) + "\n]"
        count = len(tokenizer.encode_ordinary(candidate))
        if count > maximum:
            continue
        lines.append(line)
        selected[source] = entry
        token_count = count
        document_counts[entry.url] = document_counts.get(entry.url, 0) + 1
    return Context(
        selected,
        "[\n" + ",\n".join(lines) + "\n]" if lines else "[]",
        token_count if lines else len(tokenizer.encode_ordinary("[]")),
    )
