from __future__ import annotations

import time
from dataclasses import dataclass
from threading import Lock
from typing import Dict, Generic, Optional, TypeVar

T = TypeVar("T")


@dataclass
class CacheEntry(Generic[T]):
    value: T
    expires_at: float


class TTLCache(Generic[T]):
    """简单的进程内 TTL 缓存。"""

    def __init__(self, ttl_seconds: int, max_entries: int = 128) -> None:
        self.ttl_seconds = ttl_seconds
        self.max_entries = max_entries
        self._store: Dict[str, CacheEntry[T]] = {}
        self._lock = Lock()

    def get(self, key: str) -> Optional[T]:
        now = time.time()
        with self._lock:
            entry = self._store.get(key)
            if entry is None:
                return None
            if entry.expires_at <= now:
                self._store.pop(key, None)
                return None
            return entry.value

    def set(self, key: str, value: T) -> None:
        now = time.time()
        with self._lock:
            self._cleanup(now)
            if len(self._store) >= self.max_entries:
                oldest_key = min(
                    self._store,
                    key=lambda item_key: self._store[item_key].expires_at,
                )
                self._store.pop(oldest_key, None)
            self._store[key] = CacheEntry(
                value=value,
                expires_at=now + self.ttl_seconds,
            )

    def _cleanup(self, now: float) -> None:
        expired_keys = [
            key for key, entry in self._store.items() if entry.expires_at <= now
        ]
        for key in expired_keys:
            self._store.pop(key, None)

