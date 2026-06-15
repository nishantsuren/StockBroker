import yaml
import os
from dataclasses import dataclass
from datetime import datetime
from typing import Optional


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
    log_level: str = "INFO"
    log_file: Optional[str] = None
    sentiment_window_hours: float = 6.0
    sentiment_half_life_hours: float = 4.0
    sentiment_index_interval_minutes: int = 15


def load_config(config_path: str) -> GlobalConfig:
    with open(config_path, 'r') as f:
        raw = yaml.safe_load(f)

    g = raw['global']
    return GlobalConfig(
        output_dir=g['output_dir'],
        log_level=g.get('log_level', 'INFO'),
        log_file=g.get('log_file'),
        sentiment_window_hours=float(g.get('sentiment_window_hours', 6.0)),
        sentiment_half_life_hours=float(g.get('sentiment_half_life_hours', 4.0)),
        sentiment_index_interval_minutes=int(g.get('sentiment_index_interval_minutes', 15)),
    )
