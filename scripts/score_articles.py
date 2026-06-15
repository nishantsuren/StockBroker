#!/usr/bin/env python3
"""
Score sentiment for saved articles that have not been evaluated yet.
Walks data/articles/, parses each .txt file, and writes scores to the
article_sentiment table. Already-scored articles are skipped unless --force
is passed.

Usage (from repo root, venv active, Postgres container running):
    python scripts/score_articles.py
    python scripts/score_articles.py --force          # re-score everything
    python scripts/score_articles.py --dir data/articles/2026-06-10
    python scripts/score_articles.py --model vader    # override model
"""
import argparse
import glob
import logging
import os
import sys
from datetime import datetime, timezone
from typing import Optional
from urllib.parse import urlparse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from db.sentiment import load_scored_urls, save_score
from sentiment import score_article

logging.basicConfig(level=logging.INFO, format='%(levelname)s: %(message)s')
log = logging.getLogger(__name__)

# Maps URL domain → a feed-name string compatible with sentiment/weights.py
_DOMAIN_TO_FEED = {
    'economictimes.indiatimes.com': 'ET Markets',
    'moneycontrol.com':             'Moneycontrol Markets',
    'business-standard.com':        'Business Standard Economy',
    'reuters.com':                  'Reuters Business',
    'cnbc.com':                     'CNBC World Markets',
    'marketwatch.com':              'MarketWatch Top Stories',
    'ft.com':                       'FT Global Economy',
    'federalreserve.gov':           'Federal Reserve Press',
    'imf.org':                      'IMF News',
}

_SEPARATOR = '-' * 72


def _infer_feed_name(url: str) -> str:
    host = urlparse(url).netloc.lower().removeprefix('www.')
    return _DOMAIN_TO_FEED.get(host, 'Unknown')


def _parse_article(path: str) -> Optional[dict]:
    """
    Parse a saved article .txt file.
    Returns a dict with keys: title, url, published_at, content.
    Returns None if the file is missing required fields.
    """
    try:
        with open(path, encoding='utf-8') as f:
            lines = f.readlines()
    except OSError:
        return None

    meta = {}
    content_lines = []
    past_separator = False

    for line in lines:
        stripped = line.rstrip('\n')
        if not past_separator:
            if stripped.startswith(_SEPARATOR[:10]):
                past_separator = True
            elif stripped.startswith('Title:'):
                meta['title'] = stripped.split('Title:', 1)[1].strip()
            elif stripped.startswith('URL:'):
                meta['url'] = stripped.split('URL:', 1)[1].strip()
            elif stripped.startswith('Date:'):
                raw = stripped.split('Date:', 1)[1].strip()
                try:
                    meta['published_at'] = datetime.strptime(
                        raw, '%Y-%m-%d %H:%M:%S UTC'
                    ).replace(tzinfo=timezone.utc)
                except ValueError:
                    meta['published_at'] = None
        else:
            content_lines.append(stripped)

    if not meta.get('url'):
        return None

    meta['content'] = '\n'.join(content_lines).strip() or None
    return meta


def main():
    parser = argparse.ArgumentParser(description='Score sentiment for saved articles.')
    parser.add_argument(
        '--dir', default='data/articles',
        help='Root directory to scan for article .txt files (default: data/articles)',
    )
    parser.add_argument(
        '--force', action='store_true',
        help='Re-score articles that already have a sentiment score',
    )
    parser.add_argument(
        '--model', default=None,
        help='Sentiment model to use (default: from STOCKBROKER_SENTIMENT_MODEL or finbert)',
    )
    args = parser.parse_args()

    if args.model:
        os.environ['STOCKBROKER_SENTIMENT_MODEL'] = args.model

    # Collect all article files
    pattern = os.path.join(args.dir, '**', '*.txt')
    all_files = sorted(glob.glob(pattern, recursive=True))
    if not all_files:
        log.warning("No .txt files found under %s", args.dir)
        return

    log.info("Found %d article file(s) under %s", len(all_files), args.dir)

    # Load already-scored URLs in one query
    scored_urls: set[str] = set() if args.force else load_scored_urls()
    log.info("%d article(s) already scored%s",
             len(scored_urls), ' (--force: will re-score)' if args.force else '')

    total = scored = skipped = failed = 0

    for path in all_files:
        total += 1
        article = _parse_article(path)

        if article is None:
            log.warning("Could not parse: %s", path)
            failed += 1
            continue

        article_url = article['url']

        if article_url in scored_urls:
            skipped += 1
            continue

        feed_name = _infer_feed_name(article_url)

        try:
            result = score_article(
                title=article.get('title', ''),
                content=article.get('content'),
                feed_name=feed_name,
                model_name=args.model,
            )
            save_score(
                article_url=article_url,
                feed_name=feed_name,
                title=article.get('title'),
                published_at=article.get('published_at'),
                result=result,
            )
            scored += 1
            log.info(
                "[%d/%d] %s | %s %.4f (w: %.4f)",
                scored, total - skipped - failed,
                os.path.basename(path)[:50],
                result.label, result.score, result.weighted_score,
            )
        except Exception as exc:
            log.warning("Scoring failed for %s: %s", path, exc)
            failed += 1

    log.info(
        "Done. scored=%d  skipped=%d  failed=%d  total=%d",
        scored, skipped, failed, total,
    )


if __name__ == '__main__':
    main()
