import logging
import os
import re
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


def _safe_filename(text: str, max_len: int = 60) -> str:
    text = re.sub(r'[^\w\s-]', '', text)
    text = re.sub(r'\s+', '_', text.strip())
    return text[:max_len] or 'article'


def save_article(output_dir: str, article: dict, content: str) -> str:
    """
    Write `content` to:
      <output_dir>/<YYYY-MM-DD>/<HH-MM-SS>_<title-slug>.txt

    Returns the path of the saved file.
    """
    pub_dt: datetime = article.get('published') or datetime.now(timezone.utc)

    date_folder = pub_dt.strftime('%Y-%m-%d')
    time_prefix = pub_dt.strftime('%H-%M-%S')
    title_slug = _safe_filename(article.get('title', 'article'))
    filename = f"{time_prefix}_{title_slug}.txt"

    folder = os.path.join(output_dir, date_folder)
    os.makedirs(folder, exist_ok=True)

    filepath = os.path.join(folder, filename)

    # Avoid clobbering an existing file with the same name
    base, ext = os.path.splitext(filepath)
    counter = 1
    while os.path.exists(filepath):
        filepath = f"{base}_{counter}{ext}"
        counter += 1

    with open(filepath, 'w', encoding='utf-8') as f:
        f.write(content)

    logger.debug("Saved article: %s", filepath)
    return filepath
