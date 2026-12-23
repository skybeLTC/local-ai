"""Run with python3 to check the native transcript filter without a server."""
import runpy
from pathlib import Path


def test_native_execution_metadata():
    helper = runpy.run_path(str(Path(__file__).with_name("opencode-export-session")))
    timestamp = {"created": 1}
    model = {"providerID": "fixture", "id": "model"}
    native = {"openai": {"messages": [{"time": "keep"}]}}
    error = {"message": "keep"}
    future = {"id": "msg_future", "type": "future", "sessionID": "ses_root", "time": timestamp, "cost": 2}
    data = {"info": {"id": "ses_root", "outcome": "failed", "time": timestamp}, "messages": [
        {"id": "msg_user", "type": "user", "time": timestamp, "text": "prompt"},
        {"id": "msg_switch", "type": "model-switched", "time": timestamp, "model": model},
        {"id": "msg_compact", "type": "compaction", "summary": "summary", "model": model,
         "time": timestamp, "cost": 1, "tokens": {"input": 5}, "native": native},
        {"id": "msg_idle", "type": "idle", "outcome": "failed", "time": timestamp, "error": error},
        future,
    ]}
    result = helper["filter_metadata"](data)
    assert result["info"] == {"id": "ses_root", "outcome": "failed"}
    assert result["messages"] == [
        {"id": "msg_user", "type": "user", "text": "prompt"},
        {"id": "msg_switch", "type": "model-switched", "model": model},
        {"id": "msg_compact", "type": "compaction", "summary": "summary", "native": native},
        {"id": "msg_idle", "type": "idle", "outcome": "failed", "error": error},
        future,
    ]
    assert data["messages"][0]["time"] == timestamp


if __name__ == "__main__":
    test_native_execution_metadata()
