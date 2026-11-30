from types import SimpleNamespace

import pytest
from google.genai import errors

from app import rag


def fake_client(results):
    """results: one item per model call; an exception is raised, a string returned."""
    calls = []

    def generate_content(model, contents, config):
        calls.append(model)
        item = results.pop(0)
        if isinstance(item, Exception):
            raise item
        return SimpleNamespace(text=item)

    client = SimpleNamespace(models=SimpleNamespace(generate_content=generate_content))
    return client, calls


def server_error():
    return errors.ServerError(503, {"error": {"message": "busy"}})


def client_error(code):
    return errors.ClientError(code, {"error": {"message": "no"}})


@pytest.fixture(autouse=True)
def setup(monkeypatch):
    monkeypatch.setattr(rag.time, "sleep", lambda s: None)
    monkeypatch.setattr(rag, "CHAT_MODEL", "main")
    monkeypatch.setattr(rag, "FALLBACK_MODEL", "backup")


def use(monkeypatch, results):
    client, calls = fake_client(results)
    monkeypatch.setattr(rag, "get_client", lambda: client)
    return calls


def test_retries_then_falls_back(monkeypatch):
    calls = use(monkeypatch, [server_error(), server_error(), "ok"])
    assert rag.generate("p") == "ok"
    assert calls == ["main", "main", "backup"]


def test_quota_error_goes_straight_to_fallback(monkeypatch):
    calls = use(monkeypatch, [client_error(429), "ok"])
    assert rag.generate("p") == "ok"
    assert calls == ["main", "backup"]


def test_bad_request_is_not_retried(monkeypatch):
    calls = use(monkeypatch, [client_error(400)])
    with pytest.raises(errors.ClientError):
        rag.generate("p")
    assert calls == ["main"]


def source(score):
    return [{"document": "d.pdf", "page": 1, "score": score, "text": "t"}]


def test_low_score_never_calls_the_model(monkeypatch):
    monkeypatch.setattr(rag, "retrieve", lambda *a: source(0.2))
    calls = use(monkeypatch, [])
    assert rag.answer_question(None, "q")["answered"] is False
    assert calls == []


@pytest.mark.parametrize(
    "reply, answered",
    [("The limit is 25 [1].", True), (rag.NO_ANSWER, False)],
)
def test_answered_flag(monkeypatch, reply, answered):
    monkeypatch.setattr(rag, "retrieve", lambda *a: source(0.9))
    use(monkeypatch, [reply])
    assert rag.answer_question(None, "q")["answered"] is answered
