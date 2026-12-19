from contextlib import asynccontextmanager
from pathlib import Path

import pytest
from playwright.async_api import TimeoutError as PlaywrightTimeout

from lead_enrichment.browser import Site
from lead_enrichment.cli import write_output
from lead_enrichment.config import Settings
from lead_enrichment.models import (
    Citation,
    Draft,
    DraftLeader,
    ProseCitation,
    ProseClaim,
    Result,
    Usage,
)
from lead_enrichment.pipeline import run_batch
from lead_enrichment.provider import Extraction

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures"


@pytest.fixture
def fixture_site(monkeypatch):
    hits = []

    @asynccontextmanager
    async def create(browser, domain, settings):
        context = await browser.new_context()
        page = await context.new_page()
        navigate = page.goto

        async def goto(url, **kwargs):
            if url.endswith("/company"):
                raise PlaywrightTimeout("fixture navigation timeout")
            return await navigate(url, **kwargs)

        monkeypatch.setattr(page, "goto", goto)

        async def allowed(url):
            return "/private" not in url

        async def serve(route):
            url = route.request.url
            hits.append(url)
            if "broken.com" in url:
                await route.fulfill(status=403, body="Forbidden")
            elif url.endswith("/contact"):
                if hits.count(url) == 1:
                    await route.fulfill(status=429, headers={"Retry-After": "0"})
                else:
                    await route.fulfill(
                        status=200,
                        content_type="text/html",
                        body=(
                            '<main><p>Contact <a href="mailto:sales@example.com">'
                            "sales@example.com</a>.</p></main>"
                        ),
                    )
            elif url.endswith("/pricing"):
                await route.fulfill(status=404, body="Not found")
            else:
                file = "leadership.html" if url.endswith("/leadership") else "company.html"
                await route.fulfill(path=FIXTURES / file)

        try:
            await context.route("**/*", serve)
            yield Site(page, domain, settings, allowed)
        finally:
            await context.close()

    monkeypatch.setattr("lead_enrichment.pipeline.site_session", create)
    return hits


class FixtureExtractor:
    def __init__(self, primary_invalid=False):
        self.primary_invalid = primary_invalid

    async def extract(self, domain, context, *, profile_only=False):
        usage = Usage(requests=1, prompt_tokens=50, completion_tokens=10, total_tokens=60)
        if profile_only:
            claims = []
            for sentence in (
                "Fixture Systems builds device monitoring software for operations teams.",
                "Its dashboard alerts operators when connected devices go offline.",
            ):
                source_id = next(
                    source for source, unit in context.sources.items() if sentence in unit.text
                )
                claims.append(
                    ProseClaim(
                        text=sentence,
                        citation=ProseCitation(source_id=source_id, quote=None),
                    )
                )
            leaders = []
            if self.primary_invalid:
                role_id = next(
                    source
                    for source, unit in context.sources.items()
                    if "Mira Nolan | Co-founder and CEO" in unit.text
                )
                leaders.append(
                    DraftLeader(
                        name="Mira Nolan",
                        title="Co-founder and CEO",
                        linkedin_url=None,
                        citation=Citation(
                            source_id=role_id, quote="Mira Nolan | Co-founder and CEO"
                        ),
                    )
                )
            return Extraction(
                Draft(
                    overview=claims,
                    target_audience=ProseClaim(
                        text="Operations teams",
                        citation=ProseCitation(source_id=claims[0].citation.source_id, quote=None),
                    ),
                    contact_emails=[],
                    leadership=leaders,
                ),
                usage,
                [],
            )
        if self.primary_invalid:
            return Extraction(None, usage, ["llm_invalid_structured_reply"])
        assert "JavaScript rendered customer coverage" in context.serialized
        assert "CSS hidden material" not in context.serialized
        assert "SVG has no business evidence" not in context.serialized
        assert "injection.org" not in context.serialized
        assert "Internal page" not in context.serialized
        source_id, unit = next(
            (source, unit)
            for source, unit in context.sources.items()
            if "operations teams." in unit.text
        )
        draft = Draft(
            overview=[],
            target_audience=ProseClaim(
                text="Operations teams",
                citation=ProseCitation(source_id=source_id, quote=unit.text),
            ),
            contact_emails=[],
            leadership=[],
        )
        return Extraction(
            draft,
            usage,
            [],
        )


@pytest.mark.parametrize("primary_invalid", [False, True])
async def test_js_batch_retry_timeout_partial_and_atomic_report(
    fixture_site, tmp_path, primary_invalid
):
    settings = Settings(
        _env_file=None,
        min_page_interval_s=0.1,
        render_wait_ms=200,
        page_timeout_s=10,
        max_depth=1,
        context_tokens=1100,
    )
    results = await run_batch(
        ["broken.com", "www.example.com", "localhost", "example.com"],
        settings,
        extractor=FixtureExtractor(primary_invalid),
    )
    bad, good, invalid, duplicate = results
    assert bad.status == "failed"
    assert bad.pages_visited[0].status_code == 403
    assert good.status == ("success" if primary_invalid else "partial")
    assert good.target_audience == "Operations teams"
    assert good.company_overview and "device monitoring" in good.company_overview
    assert good.usage.total_tokens == 120
    assert "overview_recovered_with_focused_retry" in good.warnings
    assert ("audience_recovered_with_focused_retry" in good.warnings) is primary_invalid
    assert ("leadership_recovered_with_focused_retry" in good.warnings) is primary_invalid
    assert [contact.email for contact in good.contact_emails] == ["sales@example.com"]
    assert good == duplicate
    assert invalid.status == "failed"
    assert fixture_site.count("https://example.com/contact") == 2
    assert any(visit.status_code == 404 for visit in good.pages_visited)
    assert any(visit.outcome == "timeout" for visit in good.pages_visited)
    count = next(visit.attempts for visit in good.pages_visited if visit.url.path == "/contact")
    assert count == 2
    path = tmp_path / "report.json"
    write_output(path, results)
    from pydantic import TypeAdapter

    assert TypeAdapter(list[Result]).validate_json(path.read_bytes()) == results
    assert list(tmp_path.iterdir()) == [path]
    assert path.stat().st_mode & 0o444 == 0o444
    sales_quote = good.contact_emails[0].evidence.quote
    assert sales_quote.count("sales@example.com") == 1
    assert "mailto:" not in sales_quote.lower()
