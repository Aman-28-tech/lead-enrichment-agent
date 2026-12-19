"""Own browser egress, robots policy, and shared retry timing.

Chromium keeps end-to-end TLS; the loopback proxy constrains a tunnel before any
upstream bytes flow. It pins numeric DNS answers to close the check/connect race.
"""

import asyncio
import ipaddress
import socket
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from urllib.parse import urljoin

import httpx
from protego import Protego

from .discovery import hostname, in_scope, request_host

BOT = "LeadEnrichmentAgent"
TUNNEL_LIMIT = 36
RETRYABLE_HTTP = {408, 429, 500, 502, 503, 504}
TRANSITION_NETWORKS = tuple(
    ipaddress.IPv6Network(cidr)
    for cidr in ("::/96", "64:ff9b::/96", "64:ff9b:1::/48", "2001::/32", "2002::/16")
)
WELL_KNOWN_NAT64 = ipaddress.IPv6Network("64:ff9b::/96")


def public_ip(raw: str) -> bool:
    address = ipaddress.ip_address(raw)
    return (
        address.is_global
        and not address.is_multicast
        and not address.is_reserved
        and not getattr(address, "scope_id", None)
        and (
            address.version == 4
            or (
                getattr(address, "ipv4_mapped", None) is None
                and not any(address in network for network in TRANSITION_NETWORKS)
            )
        )
    )


async def resolve_public(host: str) -> tuple[str, ...]:
    entries = await asyncio.get_running_loop().getaddrinfo(
        host, 443, type=socket.SOCK_STREAM, proto=socket.IPPROTO_TCP
    )
    addresses = tuple(dict.fromkeys(address[0] for *_, address in entries))
    # Some OS resolvers add a NAT64 alias alongside the real A record. Ignore
    # only aliases that map to an independently present and validated IPv4 address.
    ipv4 = {raw for raw in addresses if ":" not in raw and public_ip(raw)}
    addresses = tuple(raw for raw in addresses if not _redundant_nat64(raw, ipv4))
    if not addresses or not all(public_ip(address) for address in addresses):
        raise ValueError("DNS returned a non-public address")
    # Prefer IPv4 where both exist; hosts with working IPv6 remain supported.
    return tuple(sorted(addresses, key=lambda address: ":" in address))


def _redundant_nat64(raw: str, ipv4: set[str]) -> bool:
    address = ipaddress.ip_address(raw)
    return (
        address in WELL_KNOWN_NAT64
        and str(ipaddress.IPv4Address(int(address) & 0xFFFFFFFF)) in ipv4
    )


async def _close(writer: asyncio.StreamWriter) -> None:
    writer.close()
    with suppress(OSError, TimeoutError):
        async with asyncio.timeout(1):
            await writer.wait_closed()


async def _copy(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
    while data := await reader.read(65536):
        writer.write(data)
        await writer.drain()


async def _relay(
    client_reader: asyncio.StreamReader,
    client_writer: asyncio.StreamWriter,
    upstream_reader: asyncio.StreamReader,
    upstream_writer: asyncio.StreamWriter,
) -> None:
    tasks = {
        asyncio.create_task(_copy(client_reader, upstream_writer)),
        asyncio.create_task(_copy(upstream_reader, client_writer)),
    }
    try:
        await asyncio.wait(tasks, return_when=asyncio.FIRST_COMPLETED)
    finally:
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)


async def _connect(host: str) -> tuple[asyncio.StreamReader, asyncio.StreamWriter]:
    for address in await resolve_public(host):
        try:
            async with asyncio.timeout(2.5):
                return await asyncio.open_connection(address, 443, flags=socket.AI_NUMERICHOST)
        except (OSError, TimeoutError):
            continue
    raise OSError("no public upstream connection")


def _tunnel_host(headers: bytes, domain: str) -> str:
    method, target, version = headers.split(b"\r\n", 1)[0].decode("ascii").split()
    host, sep, port = target.rpartition(":")
    if (
        method != "CONNECT"
        or not sep
        or port != "443"
        or version != "HTTP/1.1"
        or not in_scope(hostname(host), domain)
    ):
        raise ValueError("out-of-scope HTTPS tunnel")
    return hostname(host)


@asynccontextmanager
async def scoped_proxy(domain: str) -> AsyncIterator[str]:
    active: set[asyncio.Task[None]] = set()

    async def handle(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            async with asyncio.timeout(8):
                headers = await reader.readuntil(b"\r\n\r\n")
                host = _tunnel_host(headers, domain)
                upstream_reader, upstream_writer = await _connect(host)
        except (
            ValueError,
            OSError,
            TimeoutError,
            asyncio.IncompleteReadError,
            asyncio.LimitOverrunError,
        ):
            writer.write(b"HTTP/1.1 403 Forbidden\r\nConnection: close\r\n\r\n")
            with suppress(OSError, TimeoutError):
                async with asyncio.timeout(1):
                    await writer.drain()
            return
        try:
            writer.write(b"HTTP/1.1 200 Connection Established\r\n\r\n")
            await writer.drain()
            await _relay(reader, writer, upstream_reader, upstream_writer)
        finally:
            await _close(upstream_writer)

    async def accept(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            with suppress(OSError):
                await handle(reader, writer)
        finally:
            await _close(writer)

    def start(reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        if len(active) >= TUNNEL_LIMIT:
            writer.close()
            return
        task = asyncio.create_task(accept(reader, writer))
        active.add(task)
        task.add_done_callback(active.discard)

    server = await asyncio.start_server(start, "127.0.0.1", 0, limit=8192)
    async with server:
        port = server.sockets[0].getsockname()[1]
        try:
            yield f"http://127.0.0.1:{port}"
        finally:
            server.close()
            for task in active:
                task.cancel()
            await asyncio.gather(*active, return_exceptions=True)


class Robots:
    def __init__(
        self,
        domain: str,
        client: httpx.AsyncClient,
        retries: int = 1,
        max_wait: float = 6,
    ) -> None:
        self.domain = domain
        self.client = client
        self.retries = retries
        self.max_wait = max_wait
        self.cache: dict[str, Protego | bool] = {}
        self.lock = asyncio.Lock()

    async def allows(self, url: str) -> bool:
        host = request_host(url, self.domain)
        if host is None:
            return False
        if host not in self.cache:
            async with self.lock:
                if host not in self.cache:
                    try:
                        async with asyncio.timeout(12):
                            self.cache[host] = await self._fetch(f"https://{host}/robots.txt")
                    except TimeoutError:
                        # Cache timeout fail-closed so subsequent pages do not keep stalling.
                        self.cache[host] = False
        rules = self.cache[host]
        return rules if isinstance(rules, bool) else bool(rules.can_fetch(url, BOT))

    async def _fetch(self, url: str) -> Protego | bool:
        for attempt in range(self.retries + 1):
            try:
                rules, retry_after = await self._request_rules(url)
            except httpx.RequestError:
                rules, retry_after = None, None
            if rules is not None:
                return rules
            wait = retry_delay(retry_after, attempt, self.max_wait)
            if wait is None or attempt == self.retries:
                break
            await asyncio.sleep(wait)
        return False

    async def _request_rules(self, url: str) -> tuple[Protego | bool | None, str | None]:
        for _ in range(5):
            async with self.client.stream("GET", url) as response:
                status = response.status_code
                if status in (404, 410):
                    return True, None
                if response.has_redirect_location:
                    url = urljoin(url, response.headers["location"])
                    if not request_host(url, self.domain):
                        return False, None
                    continue
                if status in RETRYABLE_HTTP:
                    return None, response.headers.get("retry-after")
                if status != 200:
                    return False, None
                body = bytearray()
                async for chunk in response.aiter_bytes(chunk_size=16384):
                    body.extend(chunk)
                    if len(body) >= 512000:
                        return False, None
                return Protego.parse(body.decode("utf-8", errors="replace")), None
        return False, None


def retry_delay(header: str | None, attempt: int, maximum: float) -> float | None:
    """Honor Retry-After; skip the retry when it exceeds the wait budget."""
    delay = 0.5 * 2**attempt
    if header:
        try:
            delay = max(delay, float(header))
        except ValueError:
            try:
                date = parsedate_to_datetime(header)
                if date.tzinfo is None:
                    date = date.replace(tzinfo=UTC)
                delay = max(delay, (date - datetime.now(UTC)).total_seconds())
            except (ValueError, OverflowError, TypeError):
                pass
    return delay if delay <= maximum else None
