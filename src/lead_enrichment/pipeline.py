"""Coordinate bounded domain workers and gap-directed traversal.

Browser failures leave completed pages available for extraction. Each domain has
its own evidence and usage; one result is returned for every input, in input order.
"""

import asyncio
import logging
from collections.abc import Sequence
from time import monotonic

import httpx
from playwright.async_api import Browser, Error

from .browser import chromium, site_session
from .config import Settings
from .discovery import TOPICS, Link, canonical_url, domain_input
from .evidence import confidence, ground, recover_announced_leaders, recover_overview
from .models import Result, Usage, Visit
from .processing import Unit, build_context, encoding, units
from .provider import Extractor, OpenAIExtractor
from .search import FounderSearch

LOG = logging.getLogger(__name__)


async def _crawl(
    browser: Browser,
    domain: str,
    settings: Settings,
    visits: list[Visit],
    records: list[Unit],
    warnings: list[str],
) -> None:
    home = f"https://{domain}/"
    frontier = {home: Link(home, "", 0)}
    seen: set[str] = set()
    processed: set[str] = set()
    gaps = set(TOPICS)
    try:
        async with (
            asyncio.timeout(settings.crawl_timeout_s),
            site_session(browser, domain, settings) as site,
        ):
            while frontier and len(visits) < settings.max_pages:
                link = max(frontier.values(), key=lambda entry: entry.priority(gaps))
                del frontier[link.url]
                seen.add(link.url)
                outcome = await site.visit(link.url)
                visits.append(outcome.visit)
                if outcome.warning:
                    warnings.append(f"{outcome.warning}: {link.url}")
                if outcome.visit.status_code == 429:
                    warnings.append("site_rate_limited")
                    break
                if site.stop_reason:
                    warnings.append(site.stop_reason)
                    break
                document = outcome.document
                if document is None or document.url in processed:
                    continue
                processed.add(document.url)
                seen.add(document.url)
                frontier.pop(document.url, None)
                page_units = units(document)
                records.extend(page_units)
                for item in page_units:
                    if item.score >= 6 and len(item.text) >= 35:
                        gaps.difference_update(item.tags - {"leadership"})
                    if item.score >= 9 and "leadership" in item.tags and len(item.text) >= 25:
                        gaps.discard("leadership")
                if link.depth >= settings.max_depth:
                    continue
                for href, label in document.links:
                    canonical = canonical_url(href, document.url, domain)
                    if not canonical or canonical in seen:
                        continue
                    candidate = Link(canonical, label, link.depth + 1)
                    previous = frontier.get(canonical)
                    if candidate.priority(gaps) >= 3 and (
                        previous is None
                        or candidate.depth < previous.depth
                        or candidate.priority(gaps) > previous.priority(gaps)
                    ):
                        frontier[canonical] = candidate
    except TimeoutError:
        warnings.append("crawl_time_budget_exhausted")
    except Error:
        warnings.append("browser_context_unavailable")


def _seconds(start: float) -> float:
    return round(monotonic() - start, 3)


async def _enrich(
    domain: str,
    browser: Browser,
    settings: Settings,
    extractor: Extractor,
    search: FounderSearch,
) -> Result:
    start = monotonic()
    visits: list[Visit] = []
    records: list[Unit] = []
    warnings: list[str] = []
    await _crawl(browser, domain, settings, visits, records, warnings)
    context = build_context(records, settings.context_tokens, settings.context_encoding)
    context_tokens = context.tokens if context.sources else 0
    if context.sources:
        extraction = await extractor.extract(domain, context)
        warnings.extend(extraction.warnings)
        draft = extraction.draft
        usage = extraction.usage
    else:
        warnings.append("no_evidence_for_model")
        draft = None
        usage = Usage()
    data = ground(draft, context, records, domain)
    if data.rejected:
        warnings.append(f"unsupported_model_claims_dropped:{data.rejected}")
    usable_response = draft is not None or warnings[-1:] == ["llm_invalid_structured_reply"]
    recover_leaders = not data.leaders and any("leadership" in item.tags for item in records)
    if (
        usable_response
        and (data.overview is None or data.audience is None or recover_leaders)
        and settings.llm_repair_attempts
    ):
        retry_context = build_context(
            records,
            min(1100, settings.context_tokens),
            settings.context_encoding,
            profile_only=True,
            include_leadership=recover_leaders,
        )
        if retry_context.sources:
            retry = await extractor.extract(domain, retry_context, profile_only=True)
            usage = usage.combined_with(retry.usage)
            context_tokens += retry_context.tokens
            warnings.extend(retry.warnings)
            proof = ground(retry.draft, retry_context, records, domain)
            if data.overview is None:
                data.overview, data.overview_evidence = proof.overview, proof.overview_evidence
                if proof.overview:
                    warnings.append("overview_recovered_with_focused_retry")
            if data.audience is None:
                data.audience, data.audience_evidence = proof.audience, proof.audience_evidence
                warnings.append(
                    "audience_recovered_with_focused_retry"
                    if proof.audience
                    else "audience_unavailable_after_focused_retry"
                )
            if recover_leaders and proof.leaders:
                data.leaders = proof.leaders
                warnings.append("leadership_recovered_with_focused_retry")
        if data.overview is None:
            recover_overview(data, records, domain)
            warnings.append(
                "overview_recovered_from_exact_company_text"
                if data.overview
                else "overview_unavailable_after_focused_retry"
            )
        if recover_leaders and not data.leaders:
            recover_announced_leaders(data, records, domain)
            if data.leaders:
                warnings.append("leadership_recovered_from_company_announcement")
    warnings.extend(await search.supplement(domain, data.leaders))
    populated = sum(
        bool(item) for item in (data.overview, data.audience, data.contacts, data.leaders)
    )
    return Result(
        domain=domain,
        company_overview=data.overview,
        overview_evidence=data.overview_evidence,
        target_audience=data.audience,
        audience_evidence=data.audience_evidence,
        contact_emails=data.contacts,
        leadership=data.leaders,
        confidence_score=confidence(data),
        status="success" if populated == 4 else "partial" if populated else "failed",
        pages_visited=visits,
        context_tokens=context_tokens,
        duration_seconds=_seconds(start),
        usage=usage,
        warnings=list(dict.fromkeys(warnings)),
    )


async def run_batch(
    domains: Sequence[str],
    settings: Settings,
    extractor: Extractor | None = None,
) -> list[Result]:
    encoding(settings.context_encoding)
    normalized: list[str | None] = []
    for raw in domains:
        try:
            normalized.append(domain_input(raw))
        except (ValueError, UnicodeError):
            normalized.append(None)
    sites = list(dict.fromkeys(domain for domain in normalized if domain is not None))
    results: dict[str, Result] = {}
    batch_start = monotonic()
    if sites:
        gate = asyncio.Semaphore(settings.concurrency)
        try:
            async with (
                chromium(settings) as browser,
                httpx.AsyncClient(
                    trust_env=False,
                    timeout=settings.llm_timeout_s,
                    limits=httpx.Limits(max_connections=settings.concurrency),
                ) as client,
            ):
                model = extractor if extractor is not None else OpenAIExtractor(settings, client)
                search = FounderSearch(settings, client)

                async def run(domain: str) -> None:
                    async with gate:
                        started = monotonic()
                        LOG.info("Enriching %s", domain)
                        try:
                            result = await _enrich(domain, browser, settings, model, search)
                        except Exception as error:
                            # Report the type, not untrusted page text or provider error bodies.
                            LOG.error("%s failed (%s)", domain, type(error).__name__)
                            result = Result(
                                domain=domain,
                                duration_seconds=_seconds(started),
                                warnings=["domain_processing_error"],
                            )
                        results[domain] = result
                        LOG.info("%s: %s (%.2fs)", domain, result.status, result.duration_seconds)

                await asyncio.gather(*(run(site) for site in sites))
        except Error:
            LOG.error("Chromium unavailable; ensure Playwright's browser is installed")
            for site in sites:
                results.setdefault(
                    site,
                    Result(
                        domain=site,
                        duration_seconds=_seconds(batch_start),
                        warnings=["chromium_unavailable"],
                    ),
                )
    return [
        results[domain]
        if domain is not None
        else Result(
            domain=None,
            duration_seconds=0.0,
            warnings=["invalid_domain_input"],
        )
        for domain in normalized
    ]
