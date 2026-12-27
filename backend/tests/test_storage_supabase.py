from pathlib import Path
from unittest.mock import MagicMock, patch
import pytest

from app.core.config import settings
from app.services import storage


def _make_mock_supabase(download_bytes: bytes = b"%PDF-1.4\nmock\n"):
    bucket = MagicMock()
    bucket.download.return_value = download_bytes
    client = MagicMock()
    client.storage.from_.return_value = bucket
    return client, bucket


def test_supabase_store_pdf_uploads_and_cleans_local_temp(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "STORAGE_BACKEND", "supabase")
    monkeypatch.setattr(settings, "SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(settings, "SUPABASE_SECRET_KEY", "sb_secret_test_key")
    monkeypatch.setattr(settings, "SUPABASE_BUCKET", "lawsync-documents")

    pdf = tmp_path / "doc-123.pdf"
    pdf.write_bytes(b"%PDF-1.4\nhello\n")

    client, bucket = _make_mock_supabase()
    with patch("app.services.storage._supabase_client", return_value=client):
        key = storage.store_pdf("doc-123", pdf)

    assert key == "uploads/doc-123.pdf"
    assert not pdf.exists()
    client.storage.from_.assert_called_once_with("lawsync-documents")
    bucket.upload.assert_called_once()
    assert bucket.upload.call_args.kwargs["path"] == "uploads/doc-123.pdf"


def test_supabase_open_pdf_local_downloads_and_cleans_temp(monkeypatch):
    monkeypatch.setattr(settings, "STORAGE_BACKEND", "supabase")
    monkeypatch.setattr(settings, "SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(settings, "SUPABASE_SECRET_KEY", "sb_secret_test_key")
    monkeypatch.setattr(settings, "SUPABASE_BUCKET", "lawsync-documents")

    client, bucket = _make_mock_supabase(b"%PDF-1.4\nsupabase-bytes\n")
    temp_seen = None
    with patch("app.services.storage._supabase_client", return_value=client):
        with storage.open_pdf_local("uploads/doc-456.pdf") as local_path:
            temp_seen = Path(local_path)
            assert temp_seen.exists()
            assert temp_seen.read_bytes() == b"%PDF-1.4\nsupabase-bytes\n"

    assert temp_seen is not None and not temp_seen.exists()
    bucket.download.assert_called_once_with("uploads/doc-456.pdf")


def test_supabase_open_pdf_local_missing_object_raises(monkeypatch):
    monkeypatch.setattr(settings, "STORAGE_BACKEND", "supabase")
    monkeypatch.setattr(settings, "SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(settings, "SUPABASE_SECRET_KEY", "sb_secret_test_key")
    monkeypatch.setattr(settings, "SUPABASE_BUCKET", "lawsync-documents")

    client, _ = _make_mock_supabase(b"")
    with patch("app.services.storage._supabase_client", return_value=client):
        with pytest.raises(FileNotFoundError):
            with storage.open_pdf_local("uploads/missing.pdf"):
                pass


def test_supabase_delete_pdf_removes_object_and_handles_errors(monkeypatch):
    monkeypatch.setattr(settings, "STORAGE_BACKEND", "supabase")
    monkeypatch.setattr(settings, "SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(settings, "SUPABASE_SECRET_KEY", "sb_secret_test_key")
    monkeypatch.setattr(settings, "SUPABASE_BUCKET", "lawsync-documents")

    client, bucket = _make_mock_supabase()
    with patch("app.services.storage._supabase_client", return_value=client):
        storage.delete_pdf("uploads/doc-789.pdf")
    bucket.remove.assert_called_once_with(["uploads/doc-789.pdf"])

    bucket.remove.side_effect = RuntimeError("network error")
    with patch("app.services.storage._supabase_client", return_value=client):
        storage.delete_pdf("uploads/doc-789.pdf")  # must not raise


def test_supabase_missing_credentials_raises(monkeypatch):
    monkeypatch.setattr(settings, "STORAGE_BACKEND", "supabase")
    monkeypatch.setattr(settings, "SUPABASE_URL", "")
    monkeypatch.setattr(settings, "SUPABASE_SECRET_KEY", "")
    with pytest.raises(RuntimeError, match="SUPABASE_URL"):
        storage._supabase_client()


def test_legacy_local_path_compatible_under_supabase_mode(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "STORAGE_BACKEND", "supabase")
    legacy_pdf = tmp_path / "legacy.pdf"
    legacy_pdf.write_bytes(b"%PDF-1.4\nlegacy\n")

    with storage.open_pdf_local(str(legacy_pdf)) as path:
        assert Path(path).read_bytes() == b"%PDF-1.4\nlegacy\n"

    storage.delete_pdf(str(legacy_pdf))
    assert not legacy_pdf.exists()
