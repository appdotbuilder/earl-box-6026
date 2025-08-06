"""Earl Box - Simple file sharing website UI components."""

from nicegui import ui, events
from app.file_service import FileService


def create():
    """Create Earl Box routes and UI components."""

    @ui.page("/")
    def index():
        """Main Earl Box page with upload functionality."""

        # Apply modern theme and styling
        ui.colors(
            primary="#2563eb",
            secondary="#64748b",
            accent="#10b981",
            positive="#10b981",
            negative="#ef4444",
            warning="#f59e0b",
        )

        # Page container with proper spacing
        with ui.column().classes("w-full max-w-2xl mx-auto p-6 min-h-screen"):
            # Header section
            with ui.row().classes("w-full justify-center mb-8"):
                ui.label("Earl Box").classes("text-4xl font-bold text-primary")

            # Define nested functions first
            def handle_file_upload(e: events.UploadEventArguments):
                """Handle file upload event."""
                with upload_feedback:
                    upload_feedback.clear()

                    if not e.name:
                        ui.notify("No file selected", type="negative")
                        return

                    # Check file size before processing
                    file_size = len(e.content.read())
                    e.content.seek(0)  # Reset stream

                    if file_size > FileService.MAX_FILE_SIZE:
                        size_mb = file_size / (1024 * 1024)
                        ui.notify(f"File too large: {size_mb:.1f}MB (max 200MB)", type="negative")
                        return

                    # Process upload
                    result = FileService.save_uploaded_file(e)

                    if result is None:
                        ui.notify("Upload failed. Please try again.", type="negative")
                        return

                    # Success feedback
                    formatted_size = FileService.format_file_size(result.file_size)
                    ui.notify(f"Successfully uploaded {result.original_filename} ({formatted_size})", type="positive")

                    # Show access info (but don't make it publicly visible on main page as per requirements)
                    with ui.card().classes("bg-green-50 border-green-200 p-4 rounded-lg"):
                        ui.label("File uploaded successfully!").classes("font-semibold text-green-800")
                        ui.label(f"Name: {result.original_filename}").classes("text-sm text-green-700")
                        ui.label(f"Size: {formatted_size}").classes("text-sm text-green-700")
                        ui.label(f"Upload time: {result.upload_timestamp.strftime('%Y-%m-%d %H:%M:%S')}").classes(
                            "text-sm text-green-700"
                        )

                    # Update stats
                    update_stats_display(stats_display)

                    # Clear upload component
                    upload_area.reset()

            def update_stats_display(container):
                """Update the statistics display."""
                with container:
                    container.clear()
                    stats = FileService.get_file_stats()

                    with ui.row().classes("gap-6"):
                        # Total files card
                        with ui.card().classes("p-4 bg-blue-50 border-blue-200"):
                            ui.label("Total Files").classes("text-sm text-blue-600 font-medium")
                            ui.label(str(stats.total_files)).classes("text-2xl font-bold text-blue-800")

                        # Total size card
                        with ui.card().classes("p-4 bg-purple-50 border-purple-200"):
                            ui.label("Total Size").classes("text-sm text-purple-600 font-medium")
                            formatted_size = FileService.format_file_size(stats.total_size_bytes)
                            ui.label(formatted_size).classes("text-2xl font-bold text-purple-800")

            # Upload section
            with ui.card().classes("w-full p-6 shadow-lg rounded-xl mb-6"):
                ui.label("Upload File").classes("text-xl font-semibold mb-4")
                ui.label("Upload any file up to 200MB").classes("text-gray-600 mb-4")

                # File upload component
                upload_area = (
                    ui.upload(
                        on_upload=handle_file_upload,
                        max_file_size=200_000_000,  # 200MB
                        auto_upload=True,
                    )
                    .classes("w-full")
                    .props('accept="*" label="Choose file or drag and drop"')
                )

                # Upload feedback area
                upload_feedback = ui.column().classes("mt-4")

            # Stats section
            with ui.card().classes("w-full p-6 shadow-lg rounded-xl mb-6"):
                ui.label("Storage Stats").classes("text-xl font-semibold mb-4")
                stats_display = ui.column().classes("gap-2")

                # Initial stats load
                update_stats_display(stats_display)

            # Footer
            ui.label("Created by Earl Store❤️").classes("text-center text-gray-500 mt-auto pt-8")

    @ui.page("/files/{file_id}")
    def download_file(file_id: int):
        """File download endpoint (not publicly linked but accessible via direct URL)."""

        uploaded_file = FileService.get_file_by_id(file_id)

        if uploaded_file is None:
            ui.label("File not found").classes("text-2xl text-center mt-20")
            return

        # Simple download page
        with ui.column().classes("w-full max-w-md mx-auto p-6 text-center mt-20"):
            ui.label("File Access").classes("text-2xl font-bold mb-6")

            with ui.card().classes("p-6"):
                ui.label(f"Filename: {uploaded_file.original_filename}").classes("mb-2")
                ui.label(f"Size: {FileService.format_file_size(uploaded_file.file_size)}").classes("mb-2")
                ui.label(f"Type: {uploaded_file.mime_type}").classes("mb-4")

                # Note: In a full implementation, this would serve the actual file
                # For now, just show the file information
                ui.label("File download would be available here").classes("text-gray-500 text-sm")

            ui.link("← Back to Earl Box", "/").classes("mt-6")
