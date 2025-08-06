from sqlmodel import SQLModel, Field
from datetime import datetime
from typing import Optional


class UploadedFile(SQLModel, table=True):
    """Model for storing uploaded file metadata."""

    __tablename__ = "uploaded_files"  # type: ignore[assignment]

    id: Optional[int] = Field(default=None, primary_key=True)
    original_filename: str = Field(max_length=255, description="Original name of the uploaded file")
    file_path: str = Field(max_length=500, description="Relative path to the stored file")
    file_size: int = Field(description="File size in bytes", ge=0, le=200_000_000)  # Max 200MB
    mime_type: str = Field(max_length=100, description="MIME type of the file")
    upload_timestamp: datetime = Field(default_factory=datetime.utcnow, description="When the file was uploaded")

    def __repr__(self) -> str:
        return f"<UploadedFile(id={self.id}, filename={self.original_filename}, size={self.file_size})>"


# Non-persistent schemas for validation and API responses
class FileUploadResponse(SQLModel, table=False):
    """Response schema for successful file uploads."""

    id: int
    original_filename: str
    file_size: int
    upload_timestamp: datetime
    access_url: str


class FileStats(SQLModel, table=False):
    """Schema for file upload statistics."""

    total_files: int
    total_size_bytes: int
