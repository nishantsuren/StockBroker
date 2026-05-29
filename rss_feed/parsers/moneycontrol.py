import html2text
import re
from bs4 import BeautifulSoup
from datetime import datetime, timedelta, timezone
from typing import List, Optional

from rss_feed.parsers.base import SiteParser

_ARTICLE_HREF = re.compile(r'moneycontrol\.com/(?:news|technology)/.*-\d+\.html')

_IST = timezone(timedelta(hours=5, minutes=30))

_NOISE_TAGS = [
    'script', 'style', 'nav', 'aside', 'header', 'footer',
    'figure', 'figcaption', 'iframe', 'noscript', 'form',
]

_CONTENT_SELECTORS = [
    {'class_': 'content_wrapper'},
    {'class_': 'article-body'},
    {'class_': 'article_content'},
    {'class_': 'articleText'},
    {'id': 'article-body'},
    {'id': 'articleBody'},
    {'name': 'article'},
]

_converter = html2text.HTML2Text()
_converter.ignore_links = True
_converter.ignore_images = True
_converter.body_width = 0
_converter.unicode_snob = True


class MoneyControlParser(SiteParser):

    def extract_listing(self, soup: BeautifulSoup) -> List[str]:
        ul = soup.find('ul', id='cagetory')
        if not ul:
            return []
        urls = []
        for li in ul.find_all('li', class_='clearfix'):
            a = li.find('a', href=_ARTICLE_HREF)
            if a and a.get('href'):
                urls.append(a['href'])
        return urls

    def extract_article(self, soup: BeautifulSoup, url: str) -> Optional[dict]:
        # Date from .article_schedule: "May 29, 2026 / 17:41 IST"
        pub_dt: Optional[datetime] = None
        schedule_el = soup.find(class_='article_schedule')
        if schedule_el:
            try:
                raw = re.sub(r'[/]|IST', '', schedule_el.get_text(separator=' ', strip=True))
                raw = re.sub(r'\s+', ' ', raw).strip()
                pub_dt = datetime.strptime(raw, '%B %d, %Y %H:%M').replace(tzinfo=_IST).astimezone(timezone.utc)
            except Exception:
                pass
        # Fallback to og:article:published_time
        if pub_dt is None:
            meta = soup.find('meta', property='og:article:published_time')
            if meta and meta.get('content'):
                try:
                    pub_dt = datetime.fromisoformat(meta['content']).astimezone(timezone.utc)
                except Exception:
                    pass

        # Title
        title = ''
        og_title = soup.find('meta', property='og:title')
        if og_title and og_title.get('content'):
            title = og_title['content'].strip()
        if not title:
            h1 = soup.find('h1')
            title = h1.get_text(strip=True) if h1 else 'No Title'

        # Author from .article_author
        author = ''
        author_el = soup.find(class_='article_author')
        if author_el:
            a_tag = author_el.find('a')
            author = (a_tag or author_el).get_text(strip=True)

        # Article body
        for tag in soup(_NOISE_TAGS):
            tag.decompose()

        content_el = None
        for sel in _CONTENT_SELECTORS:
            content_el = soup.find(**sel)
            if content_el:
                break
        if not content_el:
            content_el = soup.find('main') or soup.find('body')

        content: Optional[str] = None
        if content_el:
            content = _converter.handle(str(content_el)).strip() or None

        return {
            'title': title,
            'url': url,
            'author': author,
            'published': pub_dt,
            'summary': '',
            '_content': content,
        }
