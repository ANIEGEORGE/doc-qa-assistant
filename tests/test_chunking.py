import pytest

from app.chunking import split_text

TEXT = " ".join(f"word{i}" for i in range(500))


def test_empty_text():
    assert split_text("   \n ") == []


def test_chunks_respect_size_and_word_boundaries():
    words = set(TEXT.split())
    for chunk in split_text(TEXT):
        assert len(chunk) <= 300
        assert set(chunk.split()) <= words  # no half words


def test_no_text_lost_and_no_chunk_explosion():
    chunks = split_text(TEXT)
    assert {w for c in chunks for w in c.split()} == set(TEXT.split())
    assert len(chunks) < len(TEXT) / 150


def test_very_long_word_still_finishes():
    assert split_text("a" * 1000)


def test_bad_overlap_is_rejected():
    with pytest.raises(ValueError):
        split_text(TEXT, chunk_size=300, overlap=200)
