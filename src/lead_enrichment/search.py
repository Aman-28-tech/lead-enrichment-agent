"""Optionally corroborate missing founder profiles using a fixed search endpoint.

Search results are untrusted snippets. A unique profile needs full-name and company
matches; no returned URL is browsed, and search failures cannot fail extraction.
"""

import asyncio
import re

import httpx

from .browser import HTTP_URL
from .config import Settings
from .evidence import folded
from .models import Evidence, Leader
from .processing import INJECTION, clean, profile


class FounderSearch:
    def __init__(self, settings: Settings, client: httpx.AsyncClient) -> None:
        self.settings = settings
        self.client = client

    async def supplement(self, domain: str, people: list[Leader]) -> list[str]:
        key = self.settings.tavily_api_key
        if not key:
            return []
        founders = [
            person
            for person in people
            if person.linkedin_url is None and re.search(r"\bfounder\b", person.title, re.I)
        ]
        warnings = []
        for person in founders[: self.settings.max_profile_searches]:
            try:
                async with asyncio.timeout(8):
                    response = await self.client.post(
                        "https://api.tavily.com/search",
                        headers={"Authorization": f"Bearer {key.get_secret_value()}"},
                        json={
                            "query": f'"{person.name}" "{domain}" LinkedIn founder',
                            "include_domains": ["linkedin.com"],
                            "max_results": 5,
                        },
                    )
                response.raise_for_status()
                candidates = _matches(response.json()["results"], domain, person.name)
            except (TimeoutError, httpx.HTTPError, ValueError, KeyError, TypeError):
                warnings.append("founder_search_unavailable")
                continue
            if len(candidates) == 1:
                url, excerpt = next(iter(candidates.items()))
                linked = HTTP_URL.validate_python(url)
                person.linkedin_url = linked
                person.linkedin_evidence = Evidence(
                    url=linked, quote=excerpt, origin="search_result"
                )
            elif candidates:
                warnings.append("founder_search_ambiguous")
        return warnings


def _matches(results: object, domain: str, name: str) -> dict[str, str]:
    if not isinstance(results, list):
        return {}
    company = re.escape(domain.split(".")[0]).replace(r"\-", r"[-\s]+")
    matches = {}
    for item in results:
        if not isinstance(item, dict) or not isinstance(item.get("url"), str):
            continue
        url = profile(item["url"])
        title = clean(str(item.get("title", "")))[:150]
        summary = clean(str(item.get("content", "")))[:550]
        combined = f"{title} — {summary}" if title and summary else title or summary
        # Store a single excerpt in which both matches are still visible after truncation.
        excerpt = combined[:260].strip()
        if (
            url
            and not INJECTION.search(combined)
            and f" {folded(name)} " in f" {folded(excerpt)} "
            and re.search(rf"\b{company}\b", excerpt, re.I)
            and re.search(r"\b(?:founder|CEO|CTO)\b", excerpt, re.I)
        ):
            matches[url] = excerpt
    return matches
