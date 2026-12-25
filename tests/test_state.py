import httpx
import pytest

from app.limits import MemoryCounter, RedisCounter
from app.state import BadToken, seal, unseal

KEY = b"key"


def test_round_trip():
    token = seal({"book": "dracula", "said": "नमस्ते"}, KEY, now=100)
    assert unseal(token, KEY, 60, now=150) == {"book": "dracula", "said": "नमस्ते"}


@pytest.mark.parametrize("bad", ["", "x", "a.b", "é.é", "a.b.c"])
def test_rubbish_is_refused(bad):
    with pytest.raises(BadToken):
        unseal(bad, KEY, 60)


def test_changed_expired_or_foreign_tokens_are_refused():
    token = seal({"n": 1}, KEY, now=100)
    body, signature = token.split(".")
    other = seal({"n": 2}, KEY, now=100).split(".")[0]
    for t, key, now in ((f"{other}.{signature}", KEY, 110), (token, b"other", 110), (token, KEY, 161)):
        with pytest.raises(BadToken):
            unseal(t, key, 60, now=now)


def test_memory_counter_forgets_after_ttl():
    now = [0.0]
    c = MemoryCounter(lambda: now[0])
    assert [c.add("a", 10), c.add("a", 10), c.add("b", 10)] == [1, 2, 1]
    now[0] = 11
    assert c.add("a", 10) == 1


def test_redis_counter_counts_in_redis():
    asked = []

    def answer(request):
        asked.append((str(request.url), request.headers["authorization"], request.content))
        return httpx.Response(200, json=[{"result": 7}, {"result": 1}])

    c = RedisCounter("https://redis.test", "token", httpx.Client(transport=httpx.MockTransport(answer)))
    assert c.add("calls", 60) == 7
    [(url, auth, body)] = asked
    assert url == "https://redis.test/pipeline" and auth == "Bearer token"
    assert b'"INCR"' in body and b'"EXPIRE"' in body


@pytest.mark.parametrize("answer", [httpx.Response(500), httpx.Response(200, json=[{"error": "x"}]), httpx.Response(200, text="?")])
def test_redis_trouble_falls_back_to_memory(answer):
    c = RedisCounter("https://redis.test", "t", httpx.Client(transport=httpx.MockTransport(lambda _: answer)))
    assert [c.add("calls", 60), c.add("calls", 60)] == [1, 2]
