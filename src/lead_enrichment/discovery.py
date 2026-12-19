"""Normalize same-site HTTPS URLs and prioritize links by unmet evidence needs."""

import ipaddress
import re
from dataclasses import dataclass
from urllib.parse import parse_qsl, urljoin, urlsplit, urlunsplit

LABEL = re.compile(r"^[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?$")
UNSAFE = re.compile(r"[\x00-\x20\x7f\\]")
NON_HTML = re.compile(r"\.(?:pdf|png|jpeg|jpg|webp|svg|zip|xml|rss|json|mp[34])$", re.I)
TOPICS = {
    "leadership": {
        "leadership": 12,
        "team": 11,
        "founders": 11,
        "founder": 10,
        "about": 8,
        "company": 7,
        "story": 7,
        "news": 8,
        "press": 9,
        "blog": 6,
        "series": 10,
        "funding": 10,
        "careers": 3,
        "started": 3,
        "ventures": 5,
    },
    "contact": {"contact": 12, "sales": 10, "support": 8, "help": 3, "about": 4, "media": 4},
    "audience": {
        "pricing": 11,
        "solutions": 10,
        "customers": 9,
        "enterprise": 8,
        "developers": 7,
        "product": 6,
        "use": 3,
    },
    "overview": {"about": 12, "company": 10, "product": 9, "solutions": 6, "why": 5},
}


def hostname(value: str) -> str:
    name = value.rstrip(".").encode("idna").decode("ascii").lower()
    labels = name.split(".")
    try:
        ipaddress.ip_address(name)
    except ValueError:
        pass
    else:
        raise ValueError("IP literals are not company domains")
    if (
        len(name) > 253
        or len(labels) < 2
        or not all(LABEL.fullmatch(label) for label in labels)
        or not labels[-1][0].isalpha()
        or labels[-1] in {"local", "localhost", "internal", "test", "invalid", "onion", "example"}
        or name.endswith(".home.arpa")
    ):
        raise ValueError("expected a public DNS hostname")
    return name


def domain_input(raw: str) -> str:
    value = raw.strip()
    parts = urlsplit(value if "://" in value else f"https://{value}")
    if (
        UNSAFE.search(value)
        or parts.scheme != "https"
        or not parts.hostname
        or parts.username is not None
        or parts.port not in (None, 443)
        or parts.path not in ("", "/")
        or parts.query
        or parts.fragment
    ):
        raise ValueError("provide one bare company domain or HTTPS origin")
    return hostname(parts.hostname).removeprefix("www.")


def in_scope(host: str, domain: str) -> bool:
    return host == domain or host.endswith(f".{domain}")


def request_host(url: str, domain: str) -> str | None:
    try:
        parts = urlsplit(url)
        if (
            UNSAFE.search(url)
            or parts.scheme != "https"
            or not parts.hostname
            or parts.username is not None
            or parts.port not in (None, 443)
        ):
            return None
        host = hostname(parts.hostname)
        return host if in_scope(host, domain) else None
    except (ValueError, UnicodeError):
        return None


def canonical_url(href: str, base: str, domain: str) -> str | None:
    if not href or len(href) > 2048 or UNSAFE.search(href.strip()):
        return None
    try:
        absolute = urljoin(base, href.strip())
        host = request_host(absolute, domain)
        if not host:
            return None
        parts = urlsplit(absolute)
        path = parts.path.rstrip("/") or "/"
        if NON_HTML.search(path):
            return None
        page = next(
            (
                value
                for key, value in parse_qsl(parts.query)
                if key == "page" and re.fullmatch(r"[1-9][0-9]{0,2}", value)
            ),
            None,
        )
        return urlunsplit(("https", host, path, f"page={page}" if page else "", ""))
    except ValueError:
        return None


@dataclass(frozen=True)
class Link:
    url: str
    label: str
    depth: int

    def priority(self, gaps: set[str]) -> float:
        parts = urlsplit(self.url)
        path = parts.path
        words = set(re.findall(r"[a-z]+", f"{path} {self.label}".lower()))
        scores = [
            max((terms[word] for word in words & terms.keys()), default=0)
            * (1.65 if field in gaps else 0.72)
            for field, terms in TOPICS.items()
        ]
        penalty = (
            12
            if words
            & {
                "privacy",
                "terms",
                "login",
                "signup",
                "status",
                "changelog",
                "dashboard",
            }
            else 0
        )
        if words & {"blog", "docs", "community", "events", "stories"}:
            penalty += 3
        if path.startswith(("/customers/", "/case-studies/", "/integrations/")):
            penalty += 8
        if parts.hostname and parts.hostname.startswith(("forms.", "app.", "dashboard.")):
            penalty += 8
        return max(scores) + 0.15 * sum(scores) - penalty - self.depth
