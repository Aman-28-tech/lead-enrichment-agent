import asyncio

import httpx
import pytest

from lead_enrichment.discovery import Link, canonical_url, domain_input, request_host
from lead_enrichment.network import Robots, public_ip, resolve_public, retry_delay, scoped_proxy


@pytest.mark.parametrize(
    "raw",
    [
        "http://example.com",
        "https://a:b@example.com",
        "https://example.com:8443",
        "127.0.0.1",
        "foo.local",
        "https://example.com/about",
        "\\\\example.com",
        "localhost",
    ],
)
def test_invalid_company_origins(raw):
    with pytest.raises(ValueError):
        domain_input(raw)


def test_canonicalization_and_gap_priority():
    base = "https://example.com/"
    assert domain_input("HTTPS://WWW.Example.com./") == "example.com"
    assert canonical_url("/team/?utm_source=x&page=2#people", base, "example.com") == (
        "https://example.com/team?page=2"
    )
    assert canonical_url("/team#people", base, "example.com") == f"{base}team"
    assert canonical_url("https://example.com.evil.org", base, "example.com") is None
    assert request_host("https://docs.example.com/foo", "example.com") == "docs.example.com"
    assert request_host("https://example.com@127.0.0.1/", "example.com") is None
    leadership = Link(f"{base}leadership", "Leadership", 1)
    pricing = Link(f"{base}pricing", "Pricing", 1)
    assert leadership.priority({"leadership"}) > pricing.priority({"leadership"})
    assert pricing.priority({"audience"}) > leadership.priority({"audience"})


@pytest.mark.parametrize(
    "raw",
    [
        "127.0.0.1",
        "10.0.0.1",
        "100.64.0.1",
        "169.254.169.254",
        "224.0.0.1",
        "::1",
        "::ffff:8.8.8.8",
        "64:ff9b::a00:1",
        "2002:a00:1::1",
        "fe80::1%en0",
        "fd00::1",
    ],
)
def test_never_use_private_or_transition_address(raw):
    assert not public_ip(raw)


async def test_mixed_dns_answers_fail_closed(monkeypatch):
    async def mixed(*args, **kwargs):
        return [(0, 0, 0, "", ("8.8.8.8", 443)), (0, 0, 0, "", ("10.0.0.5", 443))]

    monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", mixed)
    with pytest.raises(ValueError):
        await resolve_public("example.com")


async def test_public_ipv4_is_used_instead_of_redundant_nat64(monkeypatch):
    async def aliases(*args, **kwargs):
        return [(0, 0, 0, "", ("8.8.8.8", 443)), (0, 0, 0, "", ("64:ff9b::808:808", 443))]

    monkeypatch.setattr(asyncio.get_running_loop(), "getaddrinfo", aliases)
    assert await resolve_public("example.com") == ("8.8.8.8",)


async def test_proxy_blocks_out_of_scope_tunnel_without_dialing(monkeypatch):
    async def unexpected(*args):
        pytest.fail("out-of-scope address must not reach DNS")

    monkeypatch.setattr("lead_enrichment.network.resolve_public", unexpected)
    async with scoped_proxy("example.com") as endpoint:
        async with httpx.AsyncClient(proxy=endpoint, trust_env=False) as client:
            with pytest.raises(httpx.ProxyError, match="403"):
                await client.get("https://other.org/")


async def test_robots_matching_caches_and_honors_wildcard():
    hits = []

    def serve(request):
        hits.append(request.url.path)
        return httpx.Response(200, text="User-agent: *\nDisallow: /private/*\nAllow: /private/open")

    async with httpx.AsyncClient(transport=httpx.MockTransport(serve)) as client:
        robots = Robots("example.com", client)
        assert await robots.allows("https://example.com/about")
        assert not await robots.allows("https://example.com/private/a")
        assert await robots.allows("https://example.com/private/open")
        assert not await robots.allows("https://example.org/about")
    assert hits == ["/robots.txt"]


@pytest.mark.parametrize(("initial", "hits", "allowed"), [(503, 2, True), (403, 1, False)])
async def test_robots_retries_temporary_errors_but_not_access_blocks(initial, hits, allowed):
    responses = []

    def serve(request):
        code = initial if not responses else 404
        responses.append(code)
        return httpx.Response(code)

    async with httpx.AsyncClient(transport=httpx.MockTransport(serve)) as client:
        assert await Robots("example.com", client).allows("https://example.com/team") is allowed
    assert len(responses) == hits


async def test_robots_timeout_is_cached_fail_closed(monkeypatch):
    hits = []

    async def stall(self, url):
        hits.append(url)
        raise TimeoutError

    monkeypatch.setattr(Robots, "_fetch", stall)
    async with httpx.AsyncClient(
        transport=httpx.MockTransport(lambda req: httpx.Response(200))
    ) as client:
        robots = Robots("example.com", client)
        assert not await robots.allows("https://example.com/about")
        assert not await robots.allows("https://example.com/team")
    assert hits == ["https://example.com/robots.txt"]


def test_retry_after():
    assert retry_delay(None, 0, 3) == 0.5
    assert retry_delay("2", 0, 3) == 2
    assert retry_delay("60", 0, 3) is None
