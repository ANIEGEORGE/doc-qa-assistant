"""API tests against a real Postgres + pgvector. Gemini is replaced by a fake.

Run only when TEST_DATABASE_URL is set. Use a throwaway database: tables are dropped.
"""
import hashlib
import os

import pytest

if not os.environ.get("TEST_DATABASE_URL"):
    pytest.skip("TEST_DATABASE_URL not set", allow_module_level=True)

os.environ["DATABASE_URL"] = os.environ["TEST_DATABASE_URL"]

from fastapi.testclient import TestClient  # noqa: E402

import make_sample_pdf  # noqa: E402
from app import main, rag  # noqa: E402
from app.db import engine  # noqa: E402
from app.models import Base  # noqa: E402


def fake_embed(texts, task_type):
    """Bag-of-words vectors: shared words give a higher similarity."""
    vectors = []
    for text in texts:
        v = [0.0] * 768
        for word in text.lower().split():
            v[int(hashlib.md5(word.strip(".,?:").encode()).hexdigest(), 16) % 768] += 1
        length = sum(x * x for x in v) ** 0.5 or 1
        vectors.append([x / length for x in v])
    return vectors


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setattr(main, "embed_texts", fake_embed)
    monkeypatch.setattr(rag, "embed_texts", fake_embed)
    monkeypatch.setattr(rag, "generate", lambda prompt: "The maximum age is 25 [1].")
    monkeypatch.setattr(rag, "MIN_SCORE", 0.2)
    monkeypatch.delenv("APP_API_KEY", raising=False)
    with TestClient(main.app) as test_client:
        yield test_client
    Base.metadata.drop_all(engine)


def upload(client, tmp_path):
    path = tmp_path / "sample_scheme.pdf"
    make_sample_pdf.build(path)
    return client.post("/documents", files={"file": (path.name, path.read_bytes())})


def test_upload_ask_delete(client, tmp_path):
    res = upload(client, tmp_path)
    assert res.status_code == 201 and res.json()["page_count"] == 5
    doc_id = res.json()["id"]
    assert client.get(f"/documents/{doc_id}/chunks").json()
    body = client.get("/ask", params={"q": "What is the maximum age?"}).json()
    assert body["answered"] and body["sources"]
    assert client.delete(f"/documents/{doc_id}").status_code == 204
    assert client.get("/documents").json() == []
    assert client.get("/search", params={"q": "age"}).json() == []


def test_bad_uploads(client):
    assert client.post("/documents", files={"file": ("a.txt", b"x")}).status_code == 400
    assert client.post("/documents", files={"file": ("a.pdf", b"x")}).status_code == 400
    big = b"0" * (main.MAX_UPLOAD_BYTES + 1)
    assert client.post("/documents", files={"file": ("a.pdf", big)}).status_code == 413


def test_input_limits_and_pages(client):
    assert client.get("/ask", params={"q": "x", "k": 1000}).status_code == 422
    assert "Doc QA Assistant" in client.get("/").text
    assert client.get("/db-health").json() == {"database": "ok"}


def test_api_key(client, monkeypatch):
    monkeypatch.setenv("APP_API_KEY", "s3cret")
    assert client.get("/documents").status_code == 401
    assert client.get("/documents", headers={"X-API-Key": "bad"}).status_code == 401
    assert client.get("/documents", headers={"X-API-Key": "s3cret"}).status_code == 200
    assert client.get("/health").status_code == 200
