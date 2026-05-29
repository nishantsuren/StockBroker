import json
import os
from datetime import datetime, timezone
from typing import Optional


class FetchState:
    """Persists the last-fetched datetime per feed URL across restarts."""

    def __init__(self, state_file: str):
        self.state_file = state_file
        self._state: dict[str, datetime] = {}
        self._load()

    def _load(self):
        if not os.path.exists(self.state_file):
            return
        with open(self.state_file, 'r') as f:
            content = f.read().strip()
        if not content:
            return
        raw = json.loads(content)
        self._state = {
            url: datetime.fromisoformat(dt_str)
            for url, dt_str in raw.items()
        }

    def _save(self):
        os.makedirs(os.path.dirname(self.state_file) or '.', exist_ok=True)
        with open(self.state_file, 'w') as f:
            json.dump(
                {url: dt.isoformat() for url, dt in self._state.items()},
                f,
                indent=2,
            )

    def get_last_fetched(self, url: str) -> Optional[datetime]:
        return self._state.get(url)

    def update_last_fetched(self, url: str, dt: datetime):
        self._state[url] = dt
        self._save()
