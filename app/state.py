"""Signed tokens. The server keeps no calls in memory; the page carries them, but cannot change them."""

import base64
import hashlib
import hmac
import json
import time


class BadToken(Exception):
    pass


def _sign(body: str, key: bytes) -> str:
    return base64.urlsafe_b64encode(hmac.digest(key, body.encode(), hashlib.sha256)).decode().rstrip("=")


def seal(data: dict, key: bytes, now: float | None = None) -> str:
    stamped = {"at": int(time.time() if now is None else now), "data": data}
    raw = json.dumps(stamped, ensure_ascii=False, separators=(",", ":")).encode()
    body = base64.urlsafe_b64encode(raw).decode().rstrip("=")
    return f"{body}.{_sign(body, key)}"


def unseal(token: str, key: bytes, max_age: int, now: float | None = None) -> dict:
    body, dot, signature = token.partition(".")
    if not dot or not token.isascii() or not hmac.compare_digest(signature, _sign(body, key)):
        raise BadToken
    stamped = json.loads(base64.urlsafe_b64decode(body + "=" * (-len(body) % 4)))
    if (time.time() if now is None else now) - stamped["at"] > max_age:
        raise BadToken
    return stamped["data"]
