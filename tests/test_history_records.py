import asyncio
import json
from datetime import datetime, timezone

import main

CHAT_ID = 4242


class FakeMessage:
    def __init__(self, msg_id, text):
        self.id = msg_id
        self.message = text
        self.date = datetime(2026, 11, 4, 12, 0, msg_id, tzinfo=timezone.utc)


class StubClient:
    def __init__(self, ids, fail=False):
        self.ids = ids
        self.fail = fail
        self.calls = []

    async def get_entity(self, chat_id):
        self.calls.append({"entity": chat_id})
        if self.fail:
            raise RuntimeError("boom")
        return chat_id

    async def get_messages(self, entity, limit, min_id, reverse):
        self.calls.append({"limit": limit, "min_id": min_id, "reverse": reverse})
        newer = sorted(i for i in self.ids if i > min_id)
        if not reverse:
            newer.reverse()
        return [FakeMessage(i, f"m{i}") for i in newer[:limit]]


def _run(stub, after_id, limit=100):
    original = main.client
    main.client = stub
    try:
        return asyncio.run(main.get_history_records(CHAT_ID, after_id, limit))
    finally:
        main.client = original


def test_returns_records_after_id_oldest_first():
    stub = StubClient([1, 2, 3, 4, 5])
    records = json.loads(_run(stub, after_id=2))
    assert [r["id"] for r in records] == [3, 4, 5]
    assert records[0] == {"id": 3, "date": "2026-11-04T12:00:03Z", "text": "m3"}
    assert stub.calls == [{"entity": CHAT_ID}, {"limit": 100, "min_id": 2, "reverse": True}]


def test_limit_takes_oldest_after_id():
    stub = StubClient([1, 2, 3, 4, 5])
    records = json.loads(_run(stub, after_id=1, limit=2))
    assert [r["id"] for r in records] == [2, 3]


def test_empty_when_nothing_newer():
    assert json.loads(_run(StubClient([1, 2]), after_id=2)) == []


def test_invalid_limit_or_after_id_refused_before_any_read():
    for after_id, limit in ((0, 0), (0, 101), (0, True), (-1, 10), (0, "5")):
        stub = StubClient([1])
        out = _run(stub, after_id=after_id, limit=limit)
        assert out.startswith("Invalid ")
        assert stub.calls == []


def test_read_error_returns_error_code_text():
    out = _run(StubClient([1], fail=True), after_id=0)
    assert out.startswith("An error occurred (code: ")
