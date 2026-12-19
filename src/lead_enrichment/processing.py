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
AUDIENCE_TERMS = (
    r"developers?|engineers?|teams?|enterprises?|organizations?|startups?|businesses|"
    r"companies|builders?|agencies|industry|industries"
)
AUDIENCE = re.compile(rf"\b(?:{AUDIENCE_TERMS})\b", re.I)
AUDIENCE_SIGNAL = re.compile(
    rf"\b(?:for|helps|serves|enables|built for|designed for)\s+(?:[\w-]+\s+){{0,3}}"
    rf"(?:{AUDIENCE_TERMS})\b|"
    r"\b(?:from\s+(?:small\s+)?businesses|for\s+(?:any|every)\s+size\s+project)\b",
    re.I,
)
DESCRIPTION = re.compile(
    r"\b(?:platform for|is (?:an?|the) [\w -]{0,45}(?:platform|tool|service|database)|"
    r"build(?:ing)?|deploy(?:ing)?|lets you|enables|provides|features|with a|"
    r"monitoring|orchestration|infrastructure|automation|configurability)\b",
    re.I,
)
PROSE_FIELDS = ("overview", "audience")
MAX_WHOLE_EXCERPT = 220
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
    r"solutions?|careers?|pricing|contact(?:-[^/]+)?|sales|support)(?:/|$)"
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
            homepage_feature = (
                not site_page and index < 35 and len(chunk) >= 45 and DESCRIPTION.search(chunk)
            )
            if kind in {"meta", "h1", "h2"} or (index < 6 and len(chunk) >= 45) or homepage_feature:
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


def _field_rank(item: Unit, field: str) -> float:
    if field not in PROSE_FIELDS:
        return item.score
    path = urlsplit(item.url).path
    first_party_description = path == "/" or leadership_source(item.url)
    if field == "audience":
        signal = AUDIENCE_SIGNAL.search(item.text)
    else:
        signal = DESCRIPTION.search(item.text)
    return (
        item.score
        + (6 if signal else 0)
        + (3 if first_party_description else 0)
        + (1 if 30 <= len(item.text) <= MAX_WHOLE_EXCERPT else 0)
        - (8 if "leadership" in item.tags else 0)
    )


def build_context(
    records: list[Unit],
    maximum: int,
    encoding_name: str,
    *,
    profile_only: bool = False,
    include_leadership: bool = False,
) -> Context:
    tokenizer = encoding(encoding_name)
    distinct: dict[str, Unit] = {}
    for entry in sorted(records, key=lambda unit: -unit.score):
        if "third_party_role" in entry.tags:
            continue
        identity = re.sub(r"[\W_]+", " ", entry.text.casefold()).strip()
        distinct.setdefault(identity, entry)
    ranked = list(distinct.values())
    focused_leaders: list[Unit] = []
    if profile_only:
        if include_leadership:
            focused_leaders = [item for item in ranked if "leadership" in item.tags][:3]
        ranked = focused_leaders + [
            item
            for item in ranked
            if set(PROSE_FIELDS).intersection(item.tags)
            and not {"contact", "leadership"}.intersection(item.tags)
            and len(item.text) <= MAX_WHOLE_EXCERPT
        ]
    # Reserve early slots for field diversity before allowing high-volume pages to dominate.
    fields = PROSE_FIELDS if profile_only else (*PROSE_FIELDS, "leadership", "contact")
    buckets = {
        field: sorted(
            (entry for entry in ranked if field in entry.tags),
            key=lambda item: -_field_rank(item, field),
        )
        for field in fields
    }
    anchors = [
        buckets[field][index]
        for index in range(10 if profile_only else 4)
        for field in fields
        if index < len(buckets[field])
    ]
    ordered = dict.fromkeys(anchors[:4] + focused_leaders + anchors[4:] + ranked)
    selected: dict[str, Unit] = {}
    lines: list[str] = []
    token_count = 2
    document_counts: dict[str, int] = {}
    for entry in ordered:
        if document_counts.get(entry.url, 0) >= 14:
            continue
        source = f"S{len(lines) + 1}"
        line = json.dumps(
            {
                "id": source,
                "url": entry.url,
                "text": entry.text,
                "fields": [
                    field
                    for field in (*PROSE_FIELDS, "leadership", "contact")
                    if field in entry.tags
                ],
            },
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
