import pytest

from lead_enrichment.config import Settings
from lead_enrichment.pipeline import run_batch


@pytest.mark.live
async def test_live_assignment_domains():
    domains = ["postman.com", "supabase.com", "vapi.ai"]
    results = await run_batch(domains, Settings())
    assert [result.domain for result in results] == domains
    for result in results:
        assert result.status in {"success", "partial"}
        assert (
            result.company_overview
            or result.target_audience
            or result.contact_emails
            or result.leadership
        )
        assert result.usage.requests > 0
