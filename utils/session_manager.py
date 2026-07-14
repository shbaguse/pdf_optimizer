import os
import uuid
import shutil
import asyncio
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional

SESSION_DIR = Path(os.getenv("SESSION_DIR", "/tmp/resizer-sessions"))
SESSION_TTL = int(os.getenv("SESSION_TTL_MINUTES", "15"))


def init_session_dir():
    SESSION_DIR.mkdir(parents=True, exist_ok=True)


def create_session() -> tuple[str, Path]:
    """Buat session baru, return (session_id, session_path)."""
    session_id = str(uuid.uuid4())
    session_path = SESSION_DIR / session_id
    session_path.mkdir(parents=True, exist_ok=True)
    # Tulis timestamp pembuatan
    (session_path / ".created").write_text(datetime.utcnow().isoformat())
    return session_id, session_path


def get_session_path(session_id: str) -> Optional[Path]:
    """Return path jika session valid dan belum expired, else None."""
    session_path = SESSION_DIR / session_id
    if not session_path.exists():
        return None
    created_file = session_path / ".created"
    if not created_file.exists():
        return None
    try:
        created_at = datetime.fromisoformat(created_file.read_text().strip())
        if datetime.utcnow() - created_at > timedelta(minutes=SESSION_TTL):
            shutil.rmtree(session_path, ignore_errors=True)
            return None
    except Exception:
        return None
    return session_path


def delete_session(session_id: str):
    """Hapus session secara eksplisit (after download)."""
    session_path = SESSION_DIR / session_id
    if session_path.exists():
        shutil.rmtree(session_path, ignore_errors=True)


def cleanup_expired_sessions():
    """Dipanggil oleh APScheduler setiap N menit."""
    if not SESSION_DIR.exists():
        return
    now = datetime.utcnow()
    deleted = 0
    for session_path in SESSION_DIR.iterdir():
        if not session_path.is_dir():
            continue
        created_file = session_path / ".created"
        try:
            if created_file.exists():
                created_at = datetime.fromisoformat(created_file.read_text().strip())
                if now - created_at > timedelta(minutes=SESSION_TTL):
                    shutil.rmtree(session_path, ignore_errors=True)
                    deleted += 1
            else:
                # Folder tanpa marker → hapus
                shutil.rmtree(session_path, ignore_errors=True)
                deleted += 1
        except Exception:
            pass
    if deleted:
        print(f"[Cleanup] Deleted {deleted} expired sessions")
