import pytest

from server import review


@pytest.fixture(autouse=True)
def own_review_file(monkeypatch, tmp_path):
    """Tests never touch the real translation notes."""
    monkeypatch.setattr(review, "FILE", tmp_path / "review.json")
    monkeypatch.setattr(review, "last_used", 0.0)
