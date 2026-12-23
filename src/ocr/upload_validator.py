"""Secure document upload validator & zero-retention OCR sandbox."""
from __future__ import annotations

import io
from pathlib import Path
from typing import Any, Dict, Optional, Tuple
from PIL import Image

from src.middleware.pii_masker import zero_retention_workdir

try:
    import pymupdf  # type: ignore
except ImportError:  # pragma: no cover
    pymupdf = None  # type: ignore

MAX_FILE_BYTES = 5 * 1024 * 1024      # 5 MB strict cap
MAX_IMAGE_PIXELS = 25_000_000         # 25 MP decompression-bomb cap
MAX_IMAGE_DIM = 8000                  # max width/height in pixels

# Magic-byte signatures
PDF_MAGIC = b"%PDF-"
JPEG_MAGIC = b"\xff\xd8\xff"
PNG_MAGIC = b"\x89PNG\r\n\x1a\n"

ALLOWED_EXT_BY_TYPE = {
    "PDF": ".pdf",
    "JPEG": ".jpg",
    "PNG": ".png",
}


class UploadValidationError(Exception):
    """Raised when an uploaded document fails security or format checks."""

    def __init__(self, code: str, message_hinglish: str, status_code: int = 400) -> None:
        super().__init__(code)
        self.code = code
        self.message_hinglish = message_hinglish
        self.status_code = status_code


def detect_magic_type(data: bytes) -> Optional[str]:
    """Identify true file type strictly from header magic bytes (ignores filename extension)."""
    if data.startswith(PDF_MAGIC):
        return "PDF"
    if data.startswith(JPEG_MAGIC):
        return "JPEG"
    if data.startswith(PNG_MAGIC):
        return "PNG"
    return None


def strip_image_exif(data: bytes, fmt: str) -> bytes:
    """Re-encode JPEG/PNG cleanly without EXIF metadata and enforce resolution caps."""
    Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS
    try:
        with Image.open(io.BytesIO(data)) as img:
            w, h = img.size
            if w > MAX_IMAGE_DIM or h > MAX_IMAGE_DIM or (w * h) > MAX_IMAGE_PIXELS:
                raise UploadValidationError(
                    "IMAGE_TOO_LARGE",
                    "Image resolution bahut zyada hai. Kripya chhota/clear photo upload karein.",
                    status_code=413,
                )
            clean_mode = "RGB" if fmt == "JPEG" and img.mode not in ("RGB", "L") else img.mode
            clean = img.convert(clean_mode)
            out = io.BytesIO()
            clean.save(out, format=fmt)
            return out.getvalue()
    except UploadValidationError:
        raise
    except Exception:
        raise UploadValidationError(
            "CORRUPTED_IMAGE",
            "Image corrupted ya readable nahi hai. Kripya naya JPEG/PNG upload karein.",
            status_code=400,
        )


def validate_pdf(data: bytes) -> None:
    """Reject password-protected or corrupted PDFs cleanly."""
    if pymupdf is None:
        if b"/Encrypt" in data:
            raise UploadValidationError(
                "PDF_ENCRYPTED",
                "Yeh PDF password-protected hai. Kripya unlocked PDF upload karein.",
                status_code=400,
            )
        return
    try:
        doc = pymupdf.open(stream=data, filetype="pdf")
    except Exception:
        raise UploadValidationError(
            "CORRUPTED_PDF",
            "PDF file corrupted ya khul nahi rahi hai. Kripya dobara scan karke upload karein.",
            status_code=400,
        )
    try:
        if doc.is_encrypted or doc.needs_pass:
            raise UploadValidationError(
                "PDF_ENCRYPTED",
                "Yeh PDF password-protected hai. Kripya password hata kar upload karein.",
                status_code=400,
            )
        if doc.page_count < 1:
            raise UploadValidationError(
                "EMPTY_PDF",
                "PDF mein koi page nahi mila. Kripya valid document upload karein.",
                status_code=400,
            )
    finally:
        doc.close()


def validate_and_sanitize_upload(data: bytes, filename: str = "") -> Tuple[str, bytes]:
    """Validate size, magic bytes, PDF encryption/integrity, and strip image EXIF."""
    if not data:
        raise UploadValidationError(
            "EMPTY_FILE",
            "Empty file upload hui hai. Kripya sahi document chunein.",
            status_code=400,
        )
    if len(data) > MAX_FILE_BYTES:
        raise UploadValidationError(
            "FILE_TOO_LARGE",
            "File size 5 MB se zyada hai. Kripya compressed PDF/photo upload karein.",
            status_code=413,
        )
    file_type = detect_magic_type(data)
    if file_type is None:
        raise UploadValidationError(
            "INVALID_FILE_TYPE",
            "Sirf PDF, JPEG aur PNG documents allowed hain (file signature verify nahi hua).",
            status_code=400,
        )
    if file_type == "PDF":
        validate_pdf(data)
        return file_type, data
    clean_bytes = strip_image_exif(data, file_type)
    return file_type, clean_bytes


def process_upload_zero_retention(
    data: bytes,
    filename: str = "",
    extractor_fn=None,
) -> Tuple[Dict[str, Any], Path]:
    """
    Validate, write to an isolated temp dir, run OCR extractor callback, and
    GUARANTEE deletion of the temp directory in a `finally` block (success OR error).
    Returns (metadata_and_fields, temp_dir_path_for_audit_verification).
    """
    file_type, clean_bytes = validate_and_sanitize_upload(data, filename)
    recorded_dir: Optional[Path] = None
    with zero_retention_workdir(prefix="ks_upload_") as tmp_dir:
        recorded_dir = tmp_dir
        target = tmp_dir / f"upload{ALLOWED_EXT_BY_TYPE[file_type]}"
        target.write_bytes(clean_bytes)
        extracted = extractor_fn(target, file_type) if extractor_fn else {
            "file_type": file_type,
            "byte_size": len(clean_bytes),
            "exif_stripped": file_type in ("JPEG", "PNG"),
            "fields": {},
        }
    assert recorded_dir is not None
    return extracted, recorded_dir
