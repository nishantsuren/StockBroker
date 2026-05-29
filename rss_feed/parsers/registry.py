from typing import Dict, Optional
from urllib.parse import urlparse

from rss_feed.parsers.base import SiteParser

_registry: Dict[str, SiteParser] = {}


def register(domain: str, parser: SiteParser) -> None:
    """Map a domain (without www.) to its parser instance."""
    _registry[domain.lstrip('www.').lower()] = parser


def get_parser(url: str) -> Optional[SiteParser]:
    """Return the parser registered for `url`'s domain, or None."""
    host = urlparse(url).netloc.lower().lstrip('www.')
    return _registry.get(host)
