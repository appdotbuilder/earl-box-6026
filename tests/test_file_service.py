"""Tests for file upload service functionality."""

import pytest
import logging
from io import BytesIO

from app.file_service import FileService
from app.models import FileStats
from app.database import reset_db

logger = logging.getLogger(__name__)


@pytest.fixture
def new_db():
    """Provide a fresh database for tests."""
    reset_db()
    yield
    reset_db()


@pytest.fixture
def cleanup_uploads():
    """Clean up uploads directory after tests."""
    yield
    uploads_dir = FileService.UPLOADS_DIR
    if uploads_dir.exists():
        for file in uploads_dir.glob("*"):
            if file.is_file():
                file.unlink()
        # Try to remove directory if empty
        try:
            uploads_dir.rmdir()
        except OSError as e:
            logger.debug(f"Could not remove uploads directory: {e}")  # Directory not empty, that's fine


class MockUploadEvent:
    """Simple mock for upload events without using unittest.mock."""

    def __init__(self, name: str | None, content: bytes, file_type: str | None = "text/plain"):
        self.name = name
        self.type = file_type
        self.content = BytesIO(content) if content is not None else None


class TestFileService:
    """Test file service functionality."""

    def test_ensure_uploads_dir(self, cleanup_uploads):
        """Test that uploads directory is created."""
        # Remove directory if exists
        if FileService.UPLOADS_DIR.exists():
            for file in FileService.UPLOADS_DIR.glob("*"):
                if file.is_file():
                    file.unlink()
            FileService.UPLOADS_DIR.rmdir()

        FileService.ensure_uploads_dir()

        assert FileService.UPLOADS_DIR.exists()
        assert FileService.UPLOADS_DIR.is_dir()

    def test_save_uploaded_file_success(self, new_db, cleanup_uploads):
        """Test successful file upload."""
        event = MockUploadEvent("test_file.txt", b"Test file content for upload testing")

        result = FileService.save_uploaded_file(event)

        assert result is not None
        assert result.original_filename == "test_file.txt"
        assert result.file_size == len(b"Test file content for upload testing")
        assert result.access_url.startswith("/files/")
        assert result.id > 0

        # Verify file was saved to disk
        uploaded_files = list(FileService.UPLOADS_DIR.glob("*.txt"))
        assert len(uploaded_files) == 1

        # Verify file contents
        with open(uploaded_files[0], "rb") as f:
            assert f.read() == b"Test file content for upload testing"

    def test_save_uploaded_file_too_large(self, new_db, cleanup_uploads):
        """Test rejection of files exceeding size limit."""
        # Create content larger than 200MB limit
        large_content = b"x" * (FileService.MAX_FILE_SIZE + 1000)
        event = MockUploadEvent("large_file.bin", large_content, "application/octet-stream")

        result = FileService.save_uploaded_file(event)

        assert result is None

        # Verify no files were saved
        uploaded_files = list(FileService.UPLOADS_DIR.glob("*"))
        assert len(uploaded_files) == 0

    def test_save_uploaded_file_no_name(self, new_db, cleanup_uploads):
        """Test handling of upload event with no filename."""
        event = MockUploadEvent(None, b"content")

        result = FileService.save_uploaded_file(event)

        assert result is None

    def test_save_uploaded_file_no_content(self, new_db, cleanup_uploads):
        """Test handling of upload event with no content."""
        event = MockUploadEvent("test.txt", b"")
        event.content = None

        result = FileService.save_uploaded_file(event)

        assert result is None

    def test_get_file_stats_empty(self, new_db):
        """Test stats retrieval with no files."""
        stats = FileService.get_file_stats()

        assert isinstance(stats, FileStats)
        assert stats.total_files == 0
        assert stats.total_size_bytes == 0

    def test_get_file_stats_with_files(self, new_db, cleanup_uploads):
        """Test stats retrieval with uploaded files."""
        # Upload multiple files
        files_data = [
            ("file_1.txt", b"Content for file 1"),
            ("file_2.txt", b"Content for file 2 - longer"),
            ("file_3.txt", b"File 3 content"),
        ]

        total_size = 0
        for filename, content in files_data:
            event = MockUploadEvent(filename, content)
            result = FileService.save_uploaded_file(event)
            assert result is not None
            total_size += len(content)

        stats = FileService.get_file_stats()

        assert stats.total_files == 3
        assert stats.total_size_bytes == total_size

    def test_get_file_by_id_exists(self, new_db, cleanup_uploads):
        """Test retrieving existing file by ID."""
        # Upload a file first
        event = MockUploadEvent("test_file.txt", b"Test file content for upload testing")
        upload_result = FileService.save_uploaded_file(event)
        assert upload_result is not None

        # Retrieve by ID
        retrieved_file = FileService.get_file_by_id(upload_result.id)

        assert retrieved_file is not None
        assert retrieved_file.id == upload_result.id
        assert retrieved_file.original_filename == "test_file.txt"
        assert retrieved_file.file_size == upload_result.file_size

    def test_get_file_by_id_not_exists(self, new_db):
        """Test retrieving non-existent file by ID."""
        retrieved_file = FileService.get_file_by_id(99999)

        assert retrieved_file is None

    def test_format_file_size(self):
        """Test file size formatting."""
        # Test bytes
        assert FileService.format_file_size(500) == "500 B"
        assert FileService.format_file_size(1000) == "1000 B"

        # Test kilobytes
        assert FileService.format_file_size(1024) == "1.0 KB"
        assert FileService.format_file_size(1536) == "1.5 KB"
        assert FileService.format_file_size(2048) == "2.0 KB"

        # Test megabytes
        assert FileService.format_file_size(1024 * 1024) == "1.0 MB"
        assert FileService.format_file_size(int(1024 * 1024 * 1.5)) == "1.5 MB"

        # Test gigabytes
        assert FileService.format_file_size(1024 * 1024 * 1024) == "1.0 GB"
        assert FileService.format_file_size(int(1024 * 1024 * 1024 * 2.5)) == "2.5 GB"


class TestFileServiceEdgeCases:
    """Test edge cases and error conditions."""

    def test_file_extension_preservation(self, new_db, cleanup_uploads):
        """Test that file extensions are preserved in unique filenames."""
        extensions = [".txt", ".pdf", ".jpg", ".docx", ""]

        for ext in extensions:
            filename = f"test_file{ext}"
            event = MockUploadEvent(filename, b"test content")

            result = FileService.save_uploaded_file(event)

            assert result is not None

            # Check that saved file has correct extension
            uploaded_files = list(FileService.UPLOADS_DIR.glob(f"*{ext}"))
            assert len(uploaded_files) >= 1

    def test_unicode_filename_handling(self, new_db, cleanup_uploads):
        """Test handling of Unicode filenames."""
        unicode_filename = "файл_测试_🎉.txt"
        event = MockUploadEvent(unicode_filename, "Unicode content 🎉".encode("utf-8"))

        result = FileService.save_uploaded_file(event)

        assert result is not None
        assert result.original_filename == unicode_filename

    def test_zero_byte_file(self, new_db, cleanup_uploads):
        """Test handling of zero-byte files."""
        event = MockUploadEvent("empty.txt", b"")

        result = FileService.save_uploaded_file(event)

        assert result is not None
        assert result.file_size == 0

    def test_missing_mime_type(self, new_db, cleanup_uploads):
        """Test handling of upload events without MIME type."""
        event = MockUploadEvent("unknown_type.bin", b"binary data", None)

        result = FileService.save_uploaded_file(event)

        assert result is not None

        # Verify default MIME type was used
        retrieved_file = FileService.get_file_by_id(result.id)
        assert retrieved_file is not None
        assert retrieved_file.mime_type == "application/octet-stream"
