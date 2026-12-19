"""Render public pages with a scoped Chromium context and extract DOM primitives.

The page is reused within a site. JSON snapshots contain visible document content
and link metadata only, so HTML and executable content never enter model context.
"""

import asyncio
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from dataclasses import dataclass
from time import monotonic

import httpx
from playwright.async_api import (
    Browser,
    Error,
    Page,
    Route,
    WebSocketRoute,
    async_playwright,
)
from playwright.async_api import TimeoutError as PlaywrightTimeout
from pydantic import HttpUrl, TypeAdapter

from .config import Settings
from .discovery import canonical_url, request_host
from .models import Visit
from .network import BOT, RETRYABLE_HTTP, Robots, retry_delay, scoped_proxy

USER_AGENT = f"Mozilla/5.0 (compatible; {BOT}/1.0)"
HTTP_URL = TypeAdapter(HttpUrl)
RESOURCE_TYPES = {"document", "stylesheet", "script", "xhr", "fetch"}
CHALLENGE = (
    "just a moment",
    "attention required",
    "checking your browser",
    "verify you are human",
    "access denied",
    "security check",
    "request blocked",
)

SNAPSHOT = r"""() => {
  const hidden = 'script, style, svg, template, noscript, nav, [role=navigation], dialog';
  const visible = el => {
    if (el.closest('[hidden], [aria-hidden=true]') || !el.getClientRects().length) return false;
    const style = getComputedStyle(el);
    return style.visibility !== 'hidden' && style.display !== 'none';
  };
  const read = root => {
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    const texts = [];
    let length = 0;
    while (walker.nextNode() && length < 1700) {
      const node = walker.currentNode;
      if (!node.parentElement || node.parentElement.closest(hidden)) continue;
      const text = node.textContent.trim();
      if (text && visible(node.parentElement)) { texts.push(text); length += text.length; }
    }
    return texts.join(' ').slice(0, 1700);
  };
  const rawHrefOf = a => (typeof a.href === 'string' ? a.href : (a.href?.baseVal || ''));
  const links = [];
  for (const a of document.querySelectorAll('a[href]')) {
    if (links.length >= 1800) break;
    if (!visible(a) || a.closest('dialog')) continue;
    const rawHref = rawHrefOf(a);
    if (!rawHref) continue;
    const label = (a.innerText || a.getAttribute('aria-label') || '').trim().slice(0, 160);
    const href = rawHref.slice(0, 2050);
    links.push([href, label]);
  }
  const blocks = [];
  const meta = document.querySelector('meta[name=description]')?.content;
  if (meta) blocks.push(['meta', meta.slice(0, 600)]);
  const root = document.querySelector('main,[role=main]') || document.body;
  const candidates = 'h1,h2,h3,h4,h5,h6,p,li,dt,dd,blockquote,figcaption,td,div,section,article';
  for (const el of root.querySelectorAll(candidates)) {
    if (blocks.length >= 650) break;
    if (el.closest(hidden + ',header,footer,aside,[role=banner]') || !visible(el)) continue;
    if (el.querySelector(candidates)) continue;
    const text = read(el);
    if (text) blocks.push([el.tagName.toLowerCase(), text]);
  }
  if (blocks.length < 4) {
    const text = read(root);
    if (text) blocks.push(['body', text]);
  }
  for (const a of document.querySelectorAll('a[href^="mailto:" i],a[href*="linkedin.com/in/" i]')) {
    if (blocks.length >= 690) break;
    if (!visible(a) || a.closest('dialog')) continue;
    const card = a.closest('article,li,figure,[class*=card i],[class*=member i]') || a.parentElement;
    const cardText = read(card);
    const lowerCard = cardText.toLowerCase();
    const parts = [cardText];
    const aLabel = (a.getAttribute('aria-label') || a.innerText || '').trim();
    if (aLabel && !lowerCard.includes(aLabel.toLowerCase())) parts.push(aLabel);
    const cleanHref = rawHrefOf(a).split('?')[0];
    const hrefValue = cleanHref.toLowerCase().startsWith('mailto:') ? cleanHref.slice(7) : cleanHref;
    if (
      hrefValue &&
      !lowerCard.includes(hrefValue.toLowerCase()) &&
      !aLabel.toLowerCase().includes(hrefValue.toLowerCase())
    ) {
      parts.push(hrefValue);
    }
    const text = parts.filter(Boolean).join(' ').trim();
    if (text) blocks.push(['link', text.slice(0, 1700)]);
  }
  return {title: document.title.slice(0, 200), links, blocks};
}"""


@dataclass(frozen=True)
class Document:
    url: str
    title: str
    links: list[tuple[str, str]]
    blocks: list[tuple[str, str]]


@dataclass(frozen=True)
class PageResult:
    visit: Visit
    document: Document | None = None
    warning: str | None = None
    retryable: bool = False
    retry_after: str | None = None


@asynccontextmanager
async def chromium(settings: Settings) -> AsyncIterator[Browser]:
    async with async_playwright() as playwright:
        browser = await playwright.chromium.launch(
            chromium_sandbox=settings.chromium_sandbox,
            args=[
                "--disable-quic",
                "--force-webrtc-ip-handling-policy=disable_non_proxied_udp",
                "--host-resolver-rules=MAP * ~NOTFOUND, EXCLUDE 127.0.0.1",
            ],
        )
        try:
            yield browser
        finally:
            await browser.close()


async def _block_websocket(socket: WebSocketRoute) -> None:
    await socket.close()


@asynccontextmanager
async def site_session(browser: Browser, domain: str, settings: Settings) -> AsyncIterator["Site"]:
    async with (
        scoped_proxy(domain) as proxy,
        httpx.AsyncClient(
            proxy=proxy, timeout=4, trust_env=False, headers={"User-Agent": USER_AGENT}
        ) as client,
    ):
        robots = Robots(domain, client, settings.retry_attempts, settings.max_retry_wait_s)
        context = await browser.new_context(
            proxy={"server": proxy, "bypass": "<-loopback>"},
            service_workers="block",
            accept_downloads=False,
            user_agent=USER_AGENT,
        )
        try:

            async def filter_request(route: Route) -> None:
                request = route.request
                if (
                    request.method not in {"GET", "HEAD"}
                    or request.resource_type not in RESOURCE_TYPES
                    or not request_host(request.url, domain)
                ):
                    await route.abort()
                    return
                if request.resource_type == "document" and not await _allowed(robots, request.url):
                    await route.abort()
                    return
                await route.continue_()

            await context.route("**/*", filter_request)
            await context.route_web_socket("**/*", _block_websocket)
            page = await context.new_page()
            yield Site(page, domain, settings, robots.allows)
        finally:
            await context.close()


async def _allowed(robots: Robots, url: str) -> bool:
    try:
        return await robots.allows(url)
    except TimeoutError:
        return False


class Site:
    def __init__(
        self,
        page: Page,
        domain: str,
        settings: Settings,
        allowed: Callable[[str], Awaitable[bool]],
    ) -> None:
        self.page = page
        self.domain = domain
        self.settings = settings
        self.allowed = allowed
        self.next_start = 0.0
        self.stop_reason: str | None = None

    async def visit(self, url: str) -> PageResult:
        for retry in range(self.settings.retry_attempts + 1):
            await asyncio.sleep(max(0.0, self.next_start - monotonic()))
            self.next_start = monotonic() + self.settings.min_page_interval_s
            result = await self._once(url, retry + 1)
            if not result.retryable or retry == self.settings.retry_attempts:
                return result
            wait = retry_delay(result.retry_after, retry, self.settings.max_retry_wait_s)
            if wait is None:
                self.stop_reason = "site_retry_after_exceeds_budget"
                return result
            await asyncio.sleep(wait)
        raise AssertionError("retry budget must be nonnegative")

    async def _once(self, url: str, attempt: int) -> PageResult:
        requested = HTTP_URL.validate_python(url)
        final = None
        code = None
        deadline = asyncio.get_running_loop().time() + self.settings.page_timeout_s
        try:
            async with asyncio.timeout_at(deadline):
                if not await self.allowed(url):
                    return PageResult(
                        Visit(url=requested, outcome="blocked", attempts=attempt),
                        warning="robots_disallowed_or_unavailable",
                    )
                # Let Playwright settle its navigation future before the outer deadline.
                navigation_ms = max(1, (deadline - asyncio.get_running_loop().time()) * 1000 - 75)
                response = await self.page.goto(
                    url, wait_until="domcontentloaded", timeout=navigation_ms
                )
                if response is None:
                    return PageResult(
                        Visit(url=requested, outcome="empty", attempts=attempt),
                        warning="no_navigation_response",
                    )
                code = response.status
                final = canonical_url(response.url, url, self.domain)
                if final is None or not await self.allowed(response.url):
                    return PageResult(
                        Visit(url=requested, status_code=code, outcome="blocked", attempts=attempt),
                        warning="redirect_not_permitted",
                    )
                if code in (401, 403, 451) or code >= 400:
                    blocked = code in (401, 403, 429, 451)
                    visit = Visit(
                        url=requested,
                        final_url=HTTP_URL.validate_python(final),
                        status_code=code,
                        outcome="blocked" if blocked else "error",
                        attempts=attempt,
                    )
                    return PageResult(
                        visit,
                        warning=f"http_{code}",
                        retryable=code in RETRYABLE_HTTP,
                        retry_after=await response.header_value("retry-after"),
                    )
                content_type = await response.header_value("content-type") or ""
                if "html" not in content_type.lower():
                    return PageResult(
                        Visit(url=requested, status_code=code, outcome="empty", attempts=attempt),
                        warning="not_html",
                    )
                await asyncio.sleep(self.settings.render_wait_ms / 1000)
                if not request_host(self.page.url, self.domain) or self.page.url != response.url:
                    # Do not attribute post-load navigation content to the initial response.
                    later = await self.page.evaluate("() => location.href")
                    if str(later).split("#")[0] != response.url.split("#")[0]:
                        return PageResult(
                            Visit(
                                url=requested, status_code=code, outcome="blocked", attempts=attempt
                            ),
                            warning="post_load_navigation",
                        )
                data = await self.page.evaluate(SNAPSHOT)
                visit = Visit(
                    url=requested,
                    final_url=HTTP_URL.validate_python(final),
                    status_code=code,
                    outcome="ok",
                    attempts=attempt,
                )
                if any(term in data["title"].lower() for term in CHALLENGE):
                    visit.outcome = "blocked"
                    self.stop_reason = "site_challenge"
                    return PageResult(visit, warning="browser_challenge")
                if not data["blocks"]:
                    visit.outcome = "empty"
                    return PageResult(visit, warning="no_visible_content")
                return PageResult(
                    visit, Document(final, data["title"], data["links"], data["blocks"])
                )
        except (TimeoutError, PlaywrightTimeout):
            visit = Visit(url=requested, status_code=code, outcome="timeout", attempts=attempt)
            return PageResult(visit, warning="navigation_timeout", retryable=True)
        except Error:
            visit = Visit(url=requested, status_code=code, outcome="error", attempts=attempt)
            return PageResult(visit, warning="navigation_failed_or_blocked")
