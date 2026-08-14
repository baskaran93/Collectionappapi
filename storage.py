"""Thin client for Supabase Storage, used to hold party profile photos and proof documents.

Requires SUPABASE_URL and SUPABASE_SERVICE_KEY env vars (service role key, not anon key,
since uploads/deletes go through the backend). SUPABASE_STORAGE_BUCKET defaults to
"party-files" and must exist (as a public bucket) in the Supabase project already.
"""
import os
import httpx

SUPABASE_URL = os.getenv("SUPABASE_URL", "").rstrip("/")
SUPABASE_SERVICE_KEY = os.getenv("SUPABASE_SERVICE_KEY", "")
SUPABASE_STORAGE_BUCKET = os.getenv("SUPABASE_STORAGE_BUCKET", "party-files")


class StorageError(Exception):
    pass


def is_configured() -> bool:
    return bool(SUPABASE_URL and SUPABASE_SERVICE_KEY)


def _require_config():
    if not is_configured():
        raise StorageError("File storage is not configured on the server (missing SUPABASE_URL / SUPABASE_SERVICE_KEY).")


def upload_file(path: str, content: bytes, content_type: str) -> str:
    """Uploads (or overwrites) an object and returns its public URL."""
    _require_config()
    url = f"{SUPABASE_URL}/storage/v1/object/{SUPABASE_STORAGE_BUCKET}/{path}"
    headers = {
        "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
        "apikey": SUPABASE_SERVICE_KEY,
        "Content-Type": content_type or "application/octet-stream",
        "x-upsert": "true",
    }
    try:
        resp = httpx.put(url, content=content, headers=headers, timeout=30)
    except httpx.HTTPError as e:
        raise StorageError(f"Upload failed: {e}") from e
    if resp.status_code not in (200, 201):
        raise StorageError(f"Upload failed ({resp.status_code}): {resp.text}")
    return f"{SUPABASE_URL}/storage/v1/object/public/{SUPABASE_STORAGE_BUCKET}/{path}"


def delete_file(path: str) -> None:
    _require_config()
    url = f"{SUPABASE_URL}/storage/v1/object/{SUPABASE_STORAGE_BUCKET}/{path}"
    headers = {
        "Authorization": f"Bearer {SUPABASE_SERVICE_KEY}",
        "apikey": SUPABASE_SERVICE_KEY,
    }
    try:
        httpx.delete(url, headers=headers, timeout=30)
    except httpx.HTTPError as e:
        raise StorageError(f"Delete failed: {e}") from e
