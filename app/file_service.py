"""File upload and management service for Earl Box."""

import uuid
import logging
from pathlib import Path
from typing import Optional, Any
from sqlmodel import select, func

from app.database import get_session
from app.models import UploadedFile, FileUploadResponse, FileStats

logger = logging.getLogger(__name__)


class FileService:
    """Service for handling file uploads and metadata management."""

    UPLOADS_DIR = Path("uploads")
    MAX_FILE_SIZE = 200 * 1024 * 1024  # 200MB in bytes

    @classmethod
    def ensure_uploads_dir(cls) -> None:
        """Create uploads directory if it doesn't exist."""
        cls.UPLOADS_DIR.mkdir(exist_ok=True)

    @classmethod
    def save_uploaded_file(cls, upload_event: Any) -> Optional[FileUploadResponse]:
        """
        Save an uploaded file and record its metadata.

        Args:
            upload_event: NiceGUI upload event containing file data

        Returns:
            FileUploadResponse with file details and access URL, or None if failed
        """
        if not upload_event.name or not upload_event.content:
            return None

        # Validate file size
        file_size = len(upload_event.content.read())
        upload_event.content.seek(0)  # Reset stream position

        if file_size > cls.MAX_FILE_SIZE:
            return None

        # Generate unique filename to prevent conflicts
        file_extension = Path(upload_event.name).suffix
        unique_filename = f"{uuid.uuid4()}{file_extension}"

        cls.ensure_uploads_dir()
        file_path = cls.UPLOADS_DIR / unique_filename

        try:
            # Save file to disk
            with open(file_path, "wb") as f:
                f.write(upload_event.content.read())

            # Save metadata to database
            with get_session() as session:
                uploaded_file = UploadedFile(
                    original_filename=upload_event.name,
                    file_path=str(file_path),
                    file_size=file_size,
                    mime_type=upload_event.type or "application/octet-stream",
                )
                session.add(uploaded_file)
                session.commit()
                session.refresh(uploaded_file)

                if uploaded_file.id is None:
                    return None

                return FileUploadResponse(
                    id=uploaded_file.id,
                    original_filename=uploaded_file.original_filename,
                    file_size=uploaded_file.file_size,
                    upload_timestamp=uploaded_file.upload_timestamp,
                    access_url=f"/files/{uploaded_file.id}",
                )

        except Exception as e:
            # Clean up file if database save failed
            logger.error(f"Failed to save uploaded file {upload_event.name}: {str(e)}")
            if file_path.exists():
                file_path.unlink()
            return None

    @classmethod
    def get_file_stats(cls) -> FileStats:
        """
        Get statistics about uploaded files.

        Returns:
            FileStats with total count and size
        """
        with get_session() as session:
            # Get total count
            count_result = session.exec(select(func.count()).select_from(UploadedFile)).first()
            total_count = count_result or 0

            # Get total size
            size_result = session.exec(select(func.coalesce(func.sum(UploadedFile.file_size), 0))).first()
            total_size = size_result or 0

            return FileStats(total_files=total_count, total_size_bytes=total_size)

    @classmethod
    def get_file_by_id(cls, file_id: int) -> Optional[UploadedFile]:
        """
        Retrieve file metadata by ID.

        Args:
            file_id: Database ID of the file

        Returns:
            UploadedFile instance or None if not found
        """
        with get_session() as session:
            return session.get(UploadedFile, file_id)

    @classmethod
    def format_file_size(cls, size_bytes: int) -> str:
        """
        Format file size in human-readable format.

        Args:
            size_bytes: Size in bytes

        Returns:
            Formatted string (e.g., "1.5 MB", "256 KB")
        """
        if size_bytes < 1024:
            return f"{size_bytes} B"
        elif size_bytes < 1024 * 1024:
            return f"{size_bytes / 1024:.1f} KB"
        elif size_bytes < 1024 * 1024 * 1024:
            return f"{size_bytes / (1024 * 1024):.1f} MB"
        else:
            return f"{size_bytes / (1024 * 1024 * 1024):.1f} GB"
