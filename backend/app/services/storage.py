"""
Storage abstraction supporting both local filesystem (development) and
Cloudflare R2 / S3-compatible object storage (production).

Object URIs stored in `documents.file_path`:
- Local mode: absolute filesystem path (e.g., `/app/data/uploads/<id>.pdf`)
- R2 mode:    `r2://<bucket>/uploads/<id>.pdf`
"""

from contextlib import contextmanager
import logging
from pathlib import Path
import tempfile
from app.core.config import settings

logger = logging.getLogger(__name__)
R2_SCHEME = "r2://"


def _r2_client():
    import boto3
    from botocore.config import Config

    return boto3.client(
        "s3",
        endpoint_url=settings.R2_ENDPOINT_URL,
        aws_access_key_id=settings.R2_ACCESS_KEY_ID,
        aws_secret_access_key=settings.R2_SECRET_ACCESS_KEY,
        region_name=settings.R2_REGION or "auto",
        config=Config(signature_version="s3v4"),
    )


def _parse_r2_uri(uri: str) -> tuple[str, str]:
    rest = uri[len(R2_SCHEME) :]
    bucket, key = rest.split("/", 1)
    return bucket, key


def store_pdf(doc_id: str, local_path: Path) -> str:
    """Persist an uploaded PDF to the configured storage backend and return its URI/path."""
    backend = (settings.STORAGE_BACKEND or "local").strip().lower()
    if backend == "r2":
        key = f"uploads/{doc_id}.pdf"
        client = _r2_client()
        client.upload_file(
            str(local_path),
            settings.R2_BUCKET_NAME,
            key,
            ExtraArgs={"ContentType": "application/pdf"},
        )
        local_path.unlink(missing_ok=True)
        return f"{R2_SCHEME}{settings.R2_BUCKET_NAME}/{key}"
    return str(local_path)


@contextmanager
def open_pdf_local(file_ref: str):
    """Yield a readable local filesystem path for a stored PDF, cleaning up any temp download."""
    if file_ref.startswith(R2_SCHEME):
        bucket, key = _parse_r2_uri(file_ref)
        client = _r2_client()
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as tmp:
            tmp_path = Path(tmp.name)
        try:
            client.download_file(bucket, key, str(tmp_path))
            yield str(tmp_path)
        finally:
            tmp_path.unlink(missing_ok=True)
    else:
        yield file_ref


def delete_pdf(file_ref: str) -> None:
    """Delete a stored PDF from local disk or Cloudflare R2."""
    if not file_ref:
        return
    if file_ref.startswith(R2_SCHEME):
        bucket, key = _parse_r2_uri(file_ref)
        try:
            client = _r2_client()
            client.delete_object(Bucket=bucket, Key=key)
        except Exception:
            logger.exception("Failed to delete R2 object %s", file_ref)
    else:
        Path(file_ref).unlink(missing_ok=True)
