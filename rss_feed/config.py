import yaml
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import List, Optional


@dataclass
class FeedConfig:
    name: str
    url: str
    frequency_minutes: int
    fetch_full_article: bool = True
    enabled: bool = True
    fetch_from: Optional[datetime] = None
    source_type: str = 'rss'  # 'rss' or 'html'


@dataclass
class GlobalConfig:
    output_dir: str
    state_file: str
    log_level: str = "INFO"
    log_file: Optional[str] = None


@dataclass
class AppConfig:
    global_config: GlobalConfig
    feeds: List[FeedConfig]


def load_config(config_path: str) -> AppConfig:
    with open(config_path, 'r') as f:
        raw = yaml.safe_load(f)

    g = raw['global']
    global_cfg = GlobalConfig(
        output_dir=g['output_dir'],
        state_file=g['state_file'],
        log_level=g.get('log_level', 'INFO'),
        log_file=g.get('log_file'),
    )

    feeds = []
    for fc in raw.get('feeds', []):
        fetch_from_raw = fc.get('fetch_from')
        fetch_from: Optional[datetime] = None
        if fetch_from_raw:
            fetch_from = datetime.fromisoformat(str(fetch_from_raw))
            if fetch_from.tzinfo is None:
                fetch_from = fetch_from.replace(tzinfo=timezone.utc)

        feeds.append(FeedConfig(
            name=fc['name'],
            url=fc['url'],
            frequency_minutes=fc['frequency_minutes'],
            fetch_full_article=fc.get('fetch_full_article', True),
            enabled=fc.get('enabled', True),
            fetch_from=fetch_from,
            source_type=fc.get('source_type', 'rss'),
        ))

    return AppConfig(global_config=global_cfg, feeds=feeds)
