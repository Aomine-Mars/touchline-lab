import json
from types import SimpleNamespace
from llm.rotation import rotation_context, MAX_CONTEXT_CHARS
from llm.client import is_local_endpoint


def test_rotation_context_preserves_unknown_and_excludes_youth():
    players = [{"unique_id": 1, "name": "Senior", "status": "first team", "condition": None},
               {"unique_id": 2, "name": "Academy", "status": "youth team"}]
    lines = [SimpleNamespace(date="2026-12-01", fixture_id=3, unique_id=1, minutes=60, rating=7.0)]
    result = json.loads(rotation_context(players, lines, "2026-12-02"))
    assert result["senior_players"] == [["Senior", None, None, None, None, False, 60, 7.0]]
    assert result["recent_captured_matches"] == 1


def test_rotation_reports_omissions_and_bounded_size():
    players = [{"unique_id": i, "name": "X"*120, "status": "loaned in"} for i in range(300)]
    result = rotation_context(players, [], None)
    parsed = json.loads(result)
    assert len(result) <= MAX_CONTEXT_CHARS
    assert parsed["omitted_players"] + len(parsed["senior_players"]) == 300
    assert parsed["omitted_players"] > 0


def test_literal_loopback_only():
    assert is_local_endpoint("http://127.0.0.1:11434/v1")
    assert is_local_endpoint("http://localhost:11434/v1")
    assert not is_local_endpoint("http://localhost.evil.example/v1")
    assert not is_local_endpoint("http://127.0.0.1@evil.example/v1")
