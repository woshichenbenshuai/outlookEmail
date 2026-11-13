import pytest

from outlook_web import runtime


def test_resolve_secret_key_strips_environment_value(monkeypatch):
    key = '0123456789abcdef0123456789abcdef'
    monkeypatch.setenv("SECRET_KEY", f"  {key}\n")

    assert runtime.resolve_secret_key() == key


def test_resolve_secret_key_rejects_weak_environment_value(monkeypatch):
    monkeypatch.setenv('SECRET_KEY', 'abc123')
    with pytest.raises(RuntimeError, match='too weak'):
        runtime.resolve_secret_key()


def test_resolve_secret_key_preserves_generated_key(monkeypatch, tmp_path):
    monkeypatch.delenv('SECRET_KEY', raising=False)
    key_path = tmp_path / 'secret_key'
    monkeypatch.setenv('SECRET_KEY_FILE', str(key_path))
    first = runtime.resolve_secret_key()
    assert len(first) == 64
    assert runtime.resolve_secret_key() == first
