import logging
import requests
import html2text
from bs4 import BeautifulSoup
from datetime import datetime, timezone
from typing import Optional

logger = logging.getLogger(__name__)

# Shared converter: strips links and images, preserves plain text
_converter = html2text.HTML2Text()
_converter.ignore_links = True
_converter.ignore_images = True
_converter.ignore_emphasis = False
_converter.body_width = 0         # no line wrapping
_converter.unicode_snob = True


_ARTICLE_SELECTORS = [
    {'class_': 'artText'},           # Economic Times
    {'name': 'article'},
    {'class_': 'article-body'},
    {'class_': 'article-content'},
    {'class_': 'post-content'},
    {'class_': 'entry-content'},
    {'class_': 'story-body'},
    {'class_': 'ArticleBody'},
    {'id': 'article-body'},
    {'id': 'article-content'},
    {'id': 'story-content'},
]

_NOISE_TAGS = [
    'script', 'style', 'nav', 'aside', 'header', 'footer',
    'figure', 'figcaption', 'iframe', 'noscript', 'form',
]


def _html_to_text(html: str) -> str:
    return _converter.handle(html).strip()


def fetch_article_content(url: str) -> Optional[str]:
    """
    Download the article at `url` and return its plain-text body.
    Images, hyperlinks, nav elements, and sidebars are stripped.
    Returns None on network/parse failure.
    """
    if not url:
        return None

    try:
        resp = requests.get(
            url,
            timeout=15,
            headers={
                'User-Agent': (
                    'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) '
                    'AppleWebKit/537.36 (KHTML, like Gecko) '
                    'Chrome/120.0.0.0 Safari/537.36'
                )
            },
        )
        resp.raise_for_status()
    except Exception as exc:
        logger.warning("Could not fetch article %s: %s", url, exc)
        return None

    soup = BeautifulSoup(resp.text, 'lxml')

    for tag in soup(_NOISE_TAGS):
        tag.decompose()

    content_el = None
    for sel in _ARTICLE_SELECTORS:
        content_el = soup.find(**sel)
        if content_el:
            break

    if not content_el:
        content_el = soup.find('main') or soup.find('body')

    if not content_el:
        return None

    return _html_to_text(str(content_el)) or None


def format_article(article: dict, content: Optional[str]) -> str:
    """Render article metadata + body as a plain-text string."""
    pub_dt: Optional[datetime] = article.get('published')
    date_str = pub_dt.strftime('%Y-%m-%d %H:%M:%S UTC') if pub_dt else 'Unknown'

    lines = [
        f"Title:  {article['title']}",
        f"Author: {article.get('author') or 'Unknown'}",
        f"Date:   {date_str}",
        f"URL:    {article.get('url', '')}",
        '-' * 72,
        '',
    ]

    body = content
    if not body and article.get('summary'):
        body = _html_to_text(article['summary'])
    if not body:
        body = '[No content available]'

    lines.append(body)
    return '\n'.join(lines)
