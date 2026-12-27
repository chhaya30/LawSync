"""
PDF storage abstraction for LawSync supporting:
- Local filesystem (`STORAGE_BACKEND=local`) for local development or single-disk deployments.
- Supabase Storage (`STORAGE_BACKEND=supabase`) for private bucket object storage.

Compatibility:
- Supabase uploads return an object key (e.g. `uploads/<doc_id>.pdf`) stored in `documents.file_path`.
- Existing PostgreSQL records containing local filesystem paths continue to work seamlessly.
"""

from contextlib import contextmanager
import logging
from pathlib import Path
import shutil
import tempfile
from app.core.config import settings

logger = logging.getLogger(__name__)


def _supabase_client():
    from supabase import create_client

    if not settings.SUPABASE_URL or not settings.SUPABASE_SECRET_KEY:
        raise RuntimeError("SUPABASE_URL and SUPABASE_SECRET_KEY must be configured for Supabase Storage.")
    return create_client(settings.SUPABASE_URL, settings.SUPABASE_SECRET_KEY)


def _is_supabase_backend() -> bool:
    return (settings.STORAGE_BACKEND or "local").strip().lower() == "supabase"


def _is_local_file_ref(file_ref: str) -> bool:
    p = Path(file_ref)
    return p.is_absolute() or p.exists()


def get_upload_dir() -> Path:
    path = settings.upload_path
    path.mkdir(parents=True, exist_ok=True)
    return path


def store_pdf(doc_id: str, local_path: Path) -> str:
    """Persist an uploaded PDF to the configured storage backend and return its path or object key."""
    src_path = local_path.resolve()
    if _is_supabase_backend():
        object_key = f"uploads/{doc_id}.pdf"
        client = _supabase_client()
        try:
            with src_path.open("rb") as f:
                client.storage.from_(settings.SUPABASE_BUCKET).upload(
                    path=object_key,
                    file=f,
                    file_options={"content-type": "application/pdf", "upsert": "true"},
                )
        finally:
            src_path.unlink(missing_ok=True)
        return object_key

    target_dir = get_upload_dir()
    target_path = (target_dir / f"{doc_id}.pdf").resolve()
    if src_path != target_path:
        shutil.move(str(src_path), str(target_path))
    return str(target_path)


@contextmanager
def open_pdf_local(file_ref: str):
    """Yield a readable local filesystem path for a stored PDF, cleaning up any temp download."""
    if not file_ref:
        raise FileNotFoundError("Empty file reference.")

    if _is_local_file_ref(file_ref):
        path = Path(file_ref)
        if not path.exists():
            raise FileNotFoundError(f"Stored PDF not found on disk: {file_ref}")
        yield str(path)
        return

    client = _supabase_client()
    data = client.storage.from_(settings.SUPABASE_BUCKET).download(file_ref)
    if not data:
        raise FileNotFoundError(f"Stored PDF not found in Supabase Storage: {file_ref}")

    with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
        tmp.write(data)
        tmp_path = Path(tmp.name)
    try:
        yield str(tmp_path)
    finally:
        tmp_path.unlink(missing_ok=True)


def delete_pdf(file_ref: str) -> None:
    """Delete a stored PDF from local disk or Supabase Storage."""
    if not file_ref:
        return
    if _is_local_file_ref(file_ref):
        try:
            Path(file_ref).unlink(missing_ok=True)
        except Exception:
            logger.exception("Failed to delete local PDF file %s", file_ref)
        return

    try:
        client = _supabase_client()
        client.storage.from_(settings.SUPABASE_BUCKET).remove([file_ref])
    except Exception:
        logger.exception("Failed to delete Supabase PDF object %s", file_ref)
