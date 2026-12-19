"""Strict contracts for model replies and saved reports, with explicit missing values."""

import re
from typing import Annotated, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, HttpUrl, field_validator, model_validator

Short = Annotated[str, Field(min_length=1, max_length=220)]
Quote = Annotated[str, Field(min_length=8, max_length=260)]
Nonnegative = Annotated[int, Field(ge=0)]

# A practical English boundary rule, with common abbreviations and decimal numbers retained.
ABBREVIATIONS = {
    "inc.",
    "ltd.",
    "co.",
    "corp.",
    "u.s.",
    "u.k.",
    "mr.",
    "ms.",
    "dr.",
    "e.g.",
    "i.e.",
}


def sentence_count(text: str) -> int:
    candidates = re.split(r"(?<=[.!?])\s+", text.strip())
    return sum(
        bool(part)
        and (index == len(candidates) - 1 or part.split()[-1].lower() not in ABBREVIATIONS)
        for index, part in enumerate(candidates)
    )


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, str_strip_whitespace=True)


class Citation(Contract):
    source_id: Annotated[str, Field(pattern=r"^S[1-9][0-9]*$", max_length=8)]
    quote: Quote


class DraftClaim(Contract):
    text: Short
    citation: Citation


class ProseCitation(Contract):
    source_id: Annotated[str, Field(pattern=r"^S[1-9][0-9]*$", max_length=8)]
    quote: Quote | None


class ProseClaim(Contract):
    text: Short
    citation: ProseCitation


class DraftLeader(Contract):
    name: Annotated[str, Field(min_length=2, max_length=100)]
    title: Short
    linkedin_url: Annotated[str, Field(max_length=250)] | None
    citation: Citation


class Draft(Contract):
    overview: Annotated[list[ProseClaim], Field(max_length=2)]
    target_audience: ProseClaim | None
    contact_emails: Annotated[list[DraftClaim], Field(max_length=10)]
    leadership: Annotated[list[DraftLeader], Field(max_length=8)]


class SourcedPhrase(Contract):
    phrase: Annotated[str, Field(min_length=3, max_length=150)]
    source_id: Annotated[str, Field(pattern=r"^S[1-9][0-9]*$", max_length=8)]

    @field_validator("phrase")
    @classmethod
    def validate_phrase(cls, value: str) -> str:
        phrase = value.rstrip(".!? ")
        if not any(character.isalpha() for character in phrase) or sentence_count(phrase) != 1:
            raise ValueError("expected a single phrase")
        return phrase

    def claim(self, prefix: str = "") -> ProseClaim:
        return ProseClaim(
            text=f"{prefix}{self.phrase}." if prefix else self.phrase,
            citation=ProseCitation(source_id=self.source_id, quote=None),
        )


class ProfileDraft(Contract):
    offer: SourcedPhrase | None
    capability: SourcedPhrase | None
    audience: SourcedPhrase | None
    leadership: Annotated[list[DraftLeader], Field(max_length=2)]

    def to_draft(self) -> Draft:
        overview = []
        if (
            self.offer
            and self.capability
            and self.offer.phrase.casefold() != self.capability.phrase.casefold()
        ):
            overview = [
                self.offer.claim("The company offers "),
                self.capability.claim("It also offers "),
            ]
        return Draft(
            overview=overview,
            target_audience=self.audience.claim() if self.audience else None,
            contact_emails=[],
            leadership=self.leadership,
        )


class Evidence(Contract):
    url: HttpUrl
    quote: Quote
    origin: Literal["company_site", "search_result"]


class Contact(Contract):
    email: Annotated[str, Field(pattern=r"^[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,}$")]
    evidence: Evidence


class Leader(Contract):
    name: Short
    title: Short
    linkedin_url: HttpUrl | None = None
    evidence: Evidence
    linkedin_evidence: Evidence | None = None

    @model_validator(mode="after")
    def require_profile_evidence(self) -> Self:
        if (self.linkedin_url is None) != (self.linkedin_evidence is None):
            raise ValueError("a LinkedIn profile and its evidence must appear together")
        return self


class Usage(Contract):
    requests: Nonnegative = 0
    responses_with_usage: Nonnegative = 0
    prompt_tokens: Nonnegative | None = None
    completion_tokens: Nonnegative | None = None
    total_tokens: Nonnegative | None = None
    estimated_cost_usd: Annotated[float, Field(ge=0, allow_inf_nan=False)] | None = None

    def combined_with(self, other: "Usage") -> "Usage":
        def observed(a: int | None, b: int | None) -> int | None:
            return None if a is None and b is None else (a or 0) + (b or 0)

        costs = self.estimated_cost_usd, other.estimated_cost_usd
        return Usage(
            requests=self.requests + other.requests,
            responses_with_usage=self.responses_with_usage + other.responses_with_usage,
            prompt_tokens=observed(self.prompt_tokens, other.prompt_tokens),
            completion_tokens=observed(self.completion_tokens, other.completion_tokens),
            total_tokens=observed(self.total_tokens, other.total_tokens),
            estimated_cost_usd=round(costs[0] + costs[1], 8)
            if costs[0] is not None and costs[1] is not None
            else None,
        )


class Visit(Contract):
    url: HttpUrl
    final_url: HttpUrl | None = None
    status_code: Annotated[int, Field(ge=100, le=599)] | None = None
    outcome: Literal["ok", "blocked", "error", "timeout", "empty"]
    attempts: Annotated[int, Field(ge=1, le=4)]


class Result(Contract):
    domain: Annotated[str, Field(min_length=1, max_length=253)] | None
    company_overview: Annotated[str, Field(max_length=441)] | None = None
    overview_evidence: Annotated[list[Evidence], Field(max_length=2)] = Field(default_factory=list)
    target_audience: Short | None = None
    audience_evidence: Evidence | None = None
    contact_emails: list[Contact] = Field(default_factory=list)
    leadership: list[Leader] = Field(default_factory=list)
    confidence_score: Annotated[float, Field(ge=0, le=1)] = 0.0
    status: Literal["success", "partial", "failed"] = "failed"
    pages_visited: list[Visit] = Field(default_factory=list)
    duration_seconds: Annotated[float, Field(ge=0, allow_inf_nan=False)]
    context_tokens: Nonnegative = 0
    usage: Usage = Field(default_factory=Usage)
    warnings: list[str] = Field(default_factory=list)

    @field_validator("company_overview")
    @classmethod
    def validate_overview(cls, value: str | None) -> str | None:
        if value is not None and (sentence_count(value) != 2 or value[-1] not in ".!?"):
            raise ValueError("company overview must contain exactly two complete sentences")
        return value

    @model_validator(mode="after")
    def validate_evidence(self) -> Self:
        if len(self.overview_evidence) != (2 if self.company_overview else 0):
            raise ValueError("each overview sentence requires an evidence excerpt")
        if (self.target_audience is None) != (self.audience_evidence is None):
            raise ValueError("target audience requires evidence")
        return self
