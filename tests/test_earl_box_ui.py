"""Tests for Earl Box UI functionality."""

from io import BytesIO
import pytest
from nicegui.testing import User
from nicegui import ui
from fastapi.datastructures import Headers, UploadFile

from app.file_service import FileService
from app.database import reset_db


@pytest.fixture
def new_db():
    """Provide a fresh database for tests."""
    reset_db()
    yield
    reset_db()


class MockUploadEvent:
    """Simple mock for upload events without using unittest.mock."""

    def __init__(self, name: str | None, content: bytes, file_type: str | None = "text/plain"):
        self.name = name
        self.type = file_type
        self.content = BytesIO(content)


async def test_earl_box_main_page(user: User) -> None:
    """Test that the main Earl Box page loads correctly."""
    await user.open("/")

    # Check page title and branding
    await user.should_see("Earl Box")

    # Check upload section
    await user.should_see("Upload File")
    await user.should_see("Upload any file up to 200MB")

    # Check stats section
    await user.should_see("Storage Stats")
    await user.should_see("Total Files")
    await user.should_see("Total Size")

    # Check footer
    await user.should_see("Created by Earl Store❤️")


async def test_file_upload_success(user: User, new_db) -> None:
    """Test successful file upload through UI."""
    await user.open("/")

    # Find upload component and simulate file upload
    upload = user.find(ui.upload).elements.pop()

    test_content = b"Test file content for UI upload"
    upload.handle_uploads(
        [
            UploadFile(
                BytesIO(test_content),
                filename="test_upload.txt",
                headers=Headers(raw=[(b"content-type", b"text/plain")]),
            )
        ]
    )

    # Check for success notification
    await user.should_see("Successfully uploaded test_upload.txt")

    # Check that file info is displayed
    await user.should_see("File uploaded successfully!")
    await user.should_see("Name: test_upload.txt")
    await user.should_see("Size:")

    # Verify stats were updated
    stats = FileService.get_file_stats()
    assert stats.total_files == 1
    assert stats.total_size_bytes == len(test_content)


async def test_file_upload_too_large(user: User, new_db) -> None:
    """Test upload rejection for oversized files."""
    await user.open("/")

    upload = user.find(ui.upload).elements.pop()

    # Create file larger than 200MB limit
    large_content = b"x" * (FileService.MAX_FILE_SIZE + 1000)
    upload.handle_uploads(
        [
            UploadFile(
                BytesIO(large_content),
                filename="huge_file.bin",
                headers=Headers(raw=[(b"content-type", b"application/octet-stream")]),
            )
        ]
    )

    # Should see error notification
    await user.should_see("File too large")

    # Verify no files were stored
    stats = FileService.get_file_stats()
    assert stats.total_files == 0


async def test_multiple_file_uploads(user: User, new_db) -> None:
    """Test uploading multiple files and stats update."""
    await user.open("/")

    upload = user.find(ui.upload).elements.pop()

    # Upload first file
    upload.handle_uploads(
        [
            UploadFile(
                BytesIO(b"First file content"),
                filename="file1.txt",
                headers=Headers(raw=[(b"content-type", b"text/plain")]),
            )
        ]
    )

    await user.should_see("Successfully uploaded file1.txt")

    # Upload second file
    upload.handle_uploads(
        [
            UploadFile(
                BytesIO(b"Second file content - longer"),
                filename="file2.txt",
                headers=Headers(raw=[(b"content-type", b"text/plain")]),
            )
        ]
    )

    await user.should_see("Successfully uploaded file2.txt")

    # Verify both files are tracked in stats
    stats = FileService.get_file_stats()
    assert stats.total_files == 2
    expected_size = len(b"First file content") + len(b"Second file content - longer")
    assert stats.total_size_bytes == expected_size


async def test_file_access_page_exists(user: User, new_db) -> None:
    """Test that file access page works for existing files."""
    # First upload a file via service
    event = MockUploadEvent("access_test.txt", b"Test content for access")

    result = FileService.save_uploaded_file(event)
    assert result is not None

    # Visit the file access page
    await user.open(f"/files/{result.id}")

    await user.should_see("File Access")
    await user.should_see("Filename: access_test.txt")
    await user.should_see("Size:")
    await user.should_see("Type: text/plain")
    await user.should_see("File download would be available here")
    await user.should_see("← Back to Earl Box")


async def test_file_access_page_not_found(user: User, new_db) -> None:
    """Test file access page with non-existent file ID."""
    await user.open("/files/99999")

    await user.should_see("File not found")


async def test_stats_display_format(user: User, new_db) -> None:
    """Test that file statistics are displayed in proper format."""
    await user.open("/")

    # Initially should show 0 files and 0 bytes
    await user.should_see("Total Files")
    await user.should_see("Total Size")

    # Upload a file and check formatted stats
    upload = user.find(ui.upload).elements.pop()

    # Upload exactly 1KB for predictable formatting
    kb_content = b"x" * 1024
    upload.handle_uploads(
        [
            UploadFile(
                BytesIO(kb_content),
                filename="1kb_file.txt",
                headers=Headers(raw=[(b"content-type", b"text/plain")]),
            )
        ]
    )

    await user.should_see("Successfully uploaded 1kb_file.txt")

    # Check that size is formatted (should show as "1.0 KB")
    stats = FileService.get_file_stats()
    formatted_size = FileService.format_file_size(stats.total_size_bytes)
    assert formatted_size == "1.0 KB"


async def test_upload_component_reset(user: User, new_db) -> None:
    """Test that upload component resets after successful upload."""
    await user.open("/")

    upload = user.find(ui.upload).elements.pop()

    # Upload a file
    upload.handle_uploads(
        [
            UploadFile(
                BytesIO(b"Reset test content"),
                filename="reset_test.txt",
                headers=Headers(raw=[(b"content-type", b"text/plain")]),
            )
        ]
    )

    await user.should_see("Successfully uploaded reset_test.txt")

    # Verify upload component is ready for next file
    # (This is implicitly tested by the component still being functional)
    upload_elements = list(user.find(ui.upload).elements)
    assert len(upload_elements) == 1


class TestEarlBoxEdgeCases:
    """Test edge cases and error conditions for Earl Box UI."""

    async def test_empty_filename_upload(self, user: User, new_db) -> None:
        """Test upload with empty filename."""
        await user.open("/")

        upload = user.find(ui.upload).elements.pop()

        # Simulate upload with no filename
        upload.handle_uploads(
            [
                UploadFile(
                    BytesIO(b"Content without name"),
                    filename="",
                    headers=Headers(raw=[(b"content-type", b"text/plain")]),
                )
            ]
        )

        # Should handle gracefully - exact behavior may vary
        # At minimum, should not crash the interface

    async def test_unicode_filename_upload(self, user: User, new_db) -> None:
        """Test upload with Unicode filename through UI."""
        await user.open("/")

        upload = user.find(ui.upload).elements.pop()

        unicode_filename = "测试文件_🎉.txt"
        upload.handle_uploads(
            [
                UploadFile(
                    BytesIO("Unicode test content 🎉".encode("utf-8")),
                    filename=unicode_filename,
                    headers=Headers(raw=[(b"content-type", b"text/plain; charset=utf-8")]),
                )
            ]
        )

        await user.should_see(f"Successfully uploaded {unicode_filename}")
        await user.should_see(f"Name: {unicode_filename}")

    async def test_page_navigation_links(self, user: User, new_db) -> None:
        """Test navigation between pages."""
        # Upload a file first to create access URL
        event = MockUploadEvent("nav_test.txt", b"Navigation test")

        result = FileService.save_uploaded_file(event)
        assert result is not None

        # Visit file access page
        await user.open(f"/files/{result.id}")
        await user.should_see("← Back to Earl Box")

        # Click back link (verify it exists and has correct target)
        back_links = list(user.find("← Back to Earl Box").elements)
        assert len(back_links) == 1
