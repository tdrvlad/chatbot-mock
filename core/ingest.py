"""
Document and image ingestion utilities.

Handles extraction of text from PDFs and DOCX files,
and conversion of images to base64 for the API.
"""

import base64
import io
from pathlib import Path

from PIL import Image
from pypdf import PdfReader
from docx import Document

from core.config import MAX_DOCUMENT_CHARS, MAX_IMAGE_DIMENSION, SUPPORTED_IMAGE_TYPES
from core.state import ImageAttachment, TextAttachment


def extract_pdf_text(
    file_bytes: bytes,
    filename: str,
    max_chars: int = MAX_DOCUMENT_CHARS,
) -> TextAttachment:
    """
    Extract text content from a PDF file.

    Args:
        file_bytes: Raw bytes of the PDF file
        filename: Original filename for reference
        max_chars: Maximum characters to extract (truncates if exceeded)

    Returns:
        TextAttachment with extracted content
    """
    reader = PdfReader(io.BytesIO(file_bytes))

    text_parts = []
    total_chars = 0

    for page_num, page in enumerate(reader.pages, start=1):
        page_text = page.extract_text() or ""

        # Check if adding this page would exceed limit
        if total_chars + len(page_text) > max_chars:
            # Add what we can and truncate
            remaining = max_chars - total_chars
            if remaining > 0:
                text_parts.append(f"[Page {page_num}]\n{page_text[:remaining]}")
            return TextAttachment(
                source_filename=filename,
                content="\n\n".join(text_parts),
                truncated=True,
            )

        text_parts.append(f"[Page {page_num}]\n{page_text}")
        total_chars += len(page_text)

    return TextAttachment(
        source_filename=filename,
        content="\n\n".join(text_parts),
        truncated=False,
    )


def extract_docx_text(
    file_bytes: bytes,
    filename: str,
    max_chars: int = MAX_DOCUMENT_CHARS,
) -> TextAttachment:
    """
    Extract text content from a DOCX file.

    Args:
        file_bytes: Raw bytes of the DOCX file
        filename: Original filename for reference
        max_chars: Maximum characters to extract (truncates if exceeded)

    Returns:
        TextAttachment with extracted content
    """
    doc = Document(io.BytesIO(file_bytes))

    text_parts = []
    total_chars = 0

    for para in doc.paragraphs:
        para_text = para.text.strip()
        if not para_text:
            continue

        # Check if adding this paragraph would exceed limit
        if total_chars + len(para_text) > max_chars:
            remaining = max_chars - total_chars
            if remaining > 0:
                text_parts.append(para_text[:remaining])
            return TextAttachment(
                source_filename=filename,
                content="\n\n".join(text_parts),
                truncated=True,
            )

        text_parts.append(para_text)
        total_chars += len(para_text)

    # Also extract text from tables
    for table in doc.tables:
        for row in table.rows:
            row_text = " | ".join(cell.text.strip() for cell in row.cells if cell.text.strip())
            if row_text:
                if total_chars + len(row_text) > max_chars:
                    return TextAttachment(
                        source_filename=filename,
                        content="\n\n".join(text_parts),
                        truncated=True,
                    )
                text_parts.append(row_text)
                total_chars += len(row_text)

    return TextAttachment(
        source_filename=filename,
        content="\n\n".join(text_parts),
        truncated=False,
    )


def get_media_type(filename: str) -> str:
    """
    Get the MIME type for an image based on its extension.

    Args:
        filename: The filename with extension

    Returns:
        MIME type string (e.g., "image/png")
    """
    ext = Path(filename).suffix.lower()
    mime_types = {
        ".png": "image/png",
        ".jpg": "image/jpeg",
        ".jpeg": "image/jpeg",
        ".webp": "image/webp",
        ".gif": "image/gif",
    }
    return mime_types.get(ext, "image/png")


def process_image(
    file_bytes: bytes,
    filename: str,
    max_dimension: int = MAX_IMAGE_DIMENSION,
) -> ImageAttachment:
    """
    Process an image for the API: resize if needed and convert to base64.

    Args:
        file_bytes: Raw bytes of the image file
        filename: Original filename for reference
        max_dimension: Maximum width or height (resizes if exceeded)

    Returns:
        ImageAttachment with base64 data
    """
    # Open image
    img = Image.open(io.BytesIO(file_bytes))

    # Convert to RGB if necessary (handles RGBA, P mode, etc.)
    if img.mode in ("RGBA", "P"):
        # Create white background for transparency
        background = Image.new("RGB", img.size, (255, 255, 255))
        if img.mode == "P":
            img = img.convert("RGBA")
        background.paste(img, mask=img.split()[-1] if img.mode == "RGBA" else None)
        img = background
    elif img.mode != "RGB":
        img = img.convert("RGB")

    # Resize if too large
    width, height = img.size
    if width > max_dimension or height > max_dimension:
        # Calculate new size maintaining aspect ratio
        if width > height:
            new_width = max_dimension
            new_height = int(height * (max_dimension / width))
        else:
            new_height = max_dimension
            new_width = int(width * (max_dimension / height))

        img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)

    # Determine output format based on original file type
    ext = Path(filename).suffix.lower()
    if ext == ".png":
        output_format = "PNG"
        media_type = "image/png"
    elif ext == ".webp":
        output_format = "WEBP"
        media_type = "image/webp"
    elif ext == ".gif":
        output_format = "GIF"
        media_type = "image/gif"
    else:
        output_format = "JPEG"
        media_type = "image/jpeg"

    # Convert to base64
    buffer = io.BytesIO()
    img.save(buffer, format=output_format, quality=85 if output_format == "JPEG" else None)
    base64_data = base64.b64encode(buffer.getvalue()).decode("utf-8")

    return ImageAttachment(
        source_filename=filename,
        media_type=media_type,
        base64_data=base64_data,
    )


def process_document(file_bytes: bytes, filename: str) -> TextAttachment:
    """
    Process a document file (PDF or DOCX) and extract text.

    Args:
        file_bytes: Raw bytes of the document
        filename: Original filename (used to determine type)

    Returns:
        TextAttachment with extracted content

    Raises:
        ValueError: If file type is not supported
    """
    ext = Path(filename).suffix.lower()

    if ext == ".pdf":
        return extract_pdf_text(file_bytes, filename)
    elif ext == ".docx":
        return extract_docx_text(file_bytes, filename)
    else:
        raise ValueError(f"Unsupported document type: {ext}")


def is_supported_image(filename: str) -> bool:
    """Check if a filename has a supported image extension."""
    ext = Path(filename).suffix.lower()
    return ext in SUPPORTED_IMAGE_TYPES


def is_supported_document(filename: str) -> bool:
    """Check if a filename has a supported document extension."""
    from core.config import SUPPORTED_DOC_TYPES

    ext = Path(filename).suffix.lower()
    return ext in SUPPORTED_DOC_TYPES
