"""Usage counters, so a busy day cannot use up all the credits."""

import logging
import time

import httpx

log = logging.getLogger("missed-call")


class MemoryCounter:
    def __init__(self, clock=time.monotonic):
        self.clock, self.counts = clock, {}

    def add(self, key: str, ttl: int) -> int:
        now = self.clock()
        self.counts = {k: v for k, v in self.counts.items() if v[1] > now}
        count, ends = self.counts.get(key, (0, now + ttl))
        self.counts[key] = (count + 1, ends)
        return count + 1


class RedisCounter:
    """Counts shared by every copy of the server. If Redis has trouble, this copy counts alone."""

    def __init__(self, url: str, token: str, client: httpx.Client | None = None):
        self.url, self.headers = f"{url.rstrip('/')}/pipeline", {"Authorization": f"Bearer {token}"}
        self.client = client or httpx.Client(timeout=2)
        self.backup = MemoryCounter()

    def add(self, key: str, ttl: int) -> int:
        try:
            answer = self.client.post(
                self.url, headers=self.headers, json=[["INCR", key], ["EXPIRE", key, str(ttl)]])
            answer.raise_for_status()
            return int(answer.json()[0]["result"])
        except Exception as error:
            log.warning("counting without Redis: %s", type(error).__name__)
            return self.backup.add(key, ttl)
