"""Newest-first trace reads remain owner scoped across corruption and chunk boundaries."""
import json
from app.core.tracing import TelemetryManager, reverse_jsonl_lines


def row(index, owner="alice"):
    return {"trace_id": f"trace-{index}", "user_id": owner, "session_id": "test",
            "query": "private query", "timestamp": "2026-12-04T00:00:00Z", "tags": ["Prüfung"]}


def test_recent_trace_tail_stops_after_requested_matches(tmp_path, monkeypatch):
    manager = TelemetryManager(tmp_path)
    with manager.trace_file.open("w", encoding="utf-8") as stream:
        for i in range(10000):
            stream.write(json.dumps(row(i), ensure_ascii=False) + "\n")
    from app.core import tracing
    original = tracing.ExecutionTrace.model_validate_json
    calls = []
    def counted(data):
        calls.append(1)
        return original(data)
    monkeypatch.setattr(tracing.ExecutionTrace, "model_validate_json", counted)
    result = manager.get_recent_traces(2, "alice")
    assert [item.trace_id for item in result] == ["trace-9999", "trace-9998"]
    assert len(calls) == 2
    assert all(item.query == "[QUERY OMITTED]" for item in result)


def test_tail_handles_owner_filters_torn_lines_and_multibyte_boundaries(tmp_path):
    manager = TelemetryManager(tmp_path)
    data = "\n".join(json.dumps(row(i, "alice" if i % 2 else "bob"), ensure_ascii=False) for i in range(8))
    manager.trace_file.write_bytes((data + '\n{"torn":').encode("utf-8"))
    assert [item.trace_id for item in manager.get_recent_traces(3, "alice")] == ["trace-7", "trace-5", "trace-3"]
    assert list(reverse_jsonl_lines(manager.trace_file, block_size=7)) == list(reversed(manager.trace_file.read_bytes().split(b"\n")))
    assert manager.get_recent_traces(0) == []
    assert manager.get_recent_traces(3, "unknown") == []
