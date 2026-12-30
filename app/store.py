"""Short-lived in-memory storage. Nothing is written to disk."""
import secrets
import threading
import time


class TTLStore:
    def __init__(self, prefix: str, ttl_seconds: int = 3600, max_items: int = 500):
        self.prefix, self.ttl, self.max_items = prefix, ttl_seconds, max_items
        self._items: dict[str, tuple[float, dict]] = {}
        self._lock = threading.Lock()

    def add(self, value: dict) -> str:
        key = f"{self.prefix}_{secrets.token_urlsafe(12)}"
        now = time.time()
        with self._lock:
            self._items = {k: v for k, v in self._items.items() if v[0] > now}
            while len(self._items) >= self.max_items:
                self._items.pop(next(iter(self._items)))
            self._items[key] = (now + self.ttl, value)
        return key

    def get(self, key: str) -> dict | None:
        with self._lock:
            item = self._items.get(key)
        return item[1] if item and item[0] > time.time() else None

    def delete(self, key: str) -> None:
        with self._lock:
            self._items.pop(key, None)
