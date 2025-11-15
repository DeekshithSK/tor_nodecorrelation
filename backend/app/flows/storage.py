"""File storage utilities."""
import os
from datetime import datetime
from pathlib import Path
from typing import Optional
from fastapi import UploadFile

from app.core.config import get_settings


settings = get_settings()


def ensure_upload_dir() -> Path:
    """Ensure upload directory exists."""
    upload_path = Path(settings.upload_dir)
    upload_path.mkdir(parents=True, exist_ok=True)
    return upload_path


def ensure_reports_dir() -> Path:
    """Ensure reports directory exists."""
    reports_path = Path(settings.reports_dir)
    reports_path.mkdir(parents=True, exist_ok=True)
    return reports_path


async def save_upload_file(file: UploadFile, subdirectory: str = "") -> tuple[str, int]:
    """
    Save uploaded file to disk.

    Returns:
        Tuple of (file_path, file_size)
    """
    try:
        upload_dir = ensure_upload_dir()
        if subdirectory:
            upload_dir = upload_dir / subdirectory
            upload_dir.mkdir(parents=True, exist_ok=True)

        # Generate unique filename
        timestamp = int(datetime.now().timestamp())
        # Sanitize filename - remove path separators and special characters
        safe_name = (file.filename or "unknown").replace("/", "_").replace("\\", "_")
        safe_filename = f"{timestamp}_{safe_name}"
        file_path = upload_dir / safe_filename

        # Save file
        content = await file.read()
        file_size = len(content)
        
        if file_size == 0:
            raise ValueError("Uploaded file is empty")
        
        with open(file_path, "wb") as f:
            f.write(content)

        # Return absolute path as string
        return str(file_path.absolute()), file_size
    except Exception as e:
        raise RuntimeError(f"Failed to save uploaded file: {str(e)}") from e


def get_file_path(relative_path: str) -> Optional[Path]:
    """Get full path to a stored file."""
    full_path = Path(settings.upload_dir) / relative_path
    if full_path.exists():
        return full_path
    return None

