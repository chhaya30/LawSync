"""
Persistent local filesystem storage for LawSync PDFs.

- Local development: uses `STORAGE_LOCAL_PATH` if set, otherwise `UPLOAD_DIR` (`../data/uploads`).
- Render production: mount a Render Persistent Disk at `/var/data/lawsync` and set:
    STORAGE_BACKEND=local
    STORAGE_LOCAL_PATH=/var/data/lawsync/uploads
    PROCESSED_DIR=/var/data/lawsync/processed
"""

from contextlib import contextmanager
import logging
from pathlib import Path
import shutil
from app.core.config import settings

logger = logging.getLogger(__name__)


def get_upload_dir() -> Path:
    path = settings.upload_path
    path.mkdir(parents=True, exist_ok=True)
    return path


def store_pdf(doc_id: str, local_path: Path) -> str:
    """Persist an uploaded PDF on the configured local/persistent disk and return its path."""
    target_dir = get_upload_dir()
    target_path = (target_dir / f"{doc_id}.pdf").resolve()
    src_path = local_path.resolve()
    if src_path != target_path:
        shutil.move(str(src_path), str(target_path))
    return str(target_path)


@contextmanager
def open_pdf_local(file_ref: str):
    """Yield the readable local filesystem path for a stored PDF."""
    path = Path(file_ref)
    if not path.exists():
        raise FileNotFoundError(f"Stored PDF not found on disk: {file_ref}")
    yield str(path)


def delete_pdf(file_ref: str) -> None:
    """Delete a stored PDF from local/persistent disk."""
    if not file_ref:
        return
    try:
        Path(file_ref).unlink(missing_ok=True)
    except Exception:
        logger.exception("Failed to delete PDF file %s", file_ref)
