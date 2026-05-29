from abc import ABC, abstractmethod
from bs4 import BeautifulSoup
from datetime import datetime
from typing import List, Optional


class SiteParser(ABC):
    """
    Contract every site-specific parser must fulfil.

    extract_listing  — pull article URLs from a news listing/index page
    extract_article  — pull structured data from one article page
    """

    @abstractmethod
    def extract_listing(self, soup: BeautifulSoup) -> List[str]:
        """Return a list of absolute article URLs found on the listing page."""
        ...

    @abstractmethod
    def extract_article(self, soup: BeautifulSoup, url: str) -> Optional[dict]:
        """
        Parse one article page and return a dict with keys:
          title      (str)
          url        (str)
          author     (str)
          published  (datetime | None)  — UTC-aware
          summary    (str)
          _content   (str | None)       — plain-text body
        Return None if the page cannot be parsed.
        """
        ...
