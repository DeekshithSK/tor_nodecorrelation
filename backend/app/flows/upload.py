"""Flow upload services."""
from fastapi import UploadFile
from sqlalchemy.orm import Session
from datetime import datetime

from app.db.models import FlowEntry, FlowExit
from app.flows.storage import save_upload_file


async def upload_entry_flow(db: Session, file: UploadFile) -> FlowEntry:
    """Upload and save entry flow file."""
    try:
        file_path, file_size = await save_upload_file(file, "entry")

        flow_entry = FlowEntry(
            filename=file.filename or "unknown",
            file_path=file_path,
            file_size=file_size,
            file_metadata={"content_type": file.content_type},
        )
        db.add(flow_entry)
        db.commit()
        db.refresh(flow_entry)
        return flow_entry
    except Exception as e:
        db.rollback()
        raise


async def upload_exit_flow(db: Session, file: UploadFile) -> FlowExit:
    """Upload and save exit flow file."""
    try:
        file_path, file_size = await save_upload_file(file, "exit")

        flow_exit = FlowExit(
            filename=file.filename or "unknown",
            file_path=file_path,
            file_size=file_size,
            file_metadata={"content_type": file.content_type},
        )
        db.add(flow_exit)
        db.commit()
        db.refresh(flow_exit)
        return flow_exit
    except Exception as e:
        db.rollback()
        raise

