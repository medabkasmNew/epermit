# validators.py
import os
import zipfile
from datetime import datetime

from django.core.exceptions import ValidationError
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from PIL import Image
from rest_framework import serializers

from .rules import MAX_FILE_SIZE

ALLOWED_PHOTO_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
ALLOWED_PHOTO_FORMATS = {"JPEG", "PNG", "WEBP", "MPO"}

FORMAT_EXTENSIONS = {
    "JPEG": {".jpg", ".jpeg"},
    "PNG": {".png"},
    "WEBP": {".webp"},
    "MPO": {".jpg", ".jpeg"},  # some phone cameras
}

ALLOWED_DOCUMENT_EXTENSIONS = {".pdf", ".doc", ".docx", ".xls", ".xlsx"}

PDF_MAGIC = b"%PDF"
OLE_MAGIC = b"\xD0\xCF\x11\xE0\xA1\xB1\x1A\xE1"

MAX_IMAGE_PIXELS = 25_000_000
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS


class AwareDateTimeField(serializers.DateTimeField):
    """
    Accepts only datetimes that include a UTC offset and normalizes them
    to the current Django timezone.
    """

    def to_internal_value(self, value):
        if isinstance(value, datetime):
            dt = value
        elif isinstance(value, str):
            try:
                dt = parse_datetime(value)
            except ValueError:  # well formed but impossible, e.g. 30 February
                dt = None
            if dt is None:
                raise serializers.ValidationError("Invalid datetime format.")
        else:
            raise serializers.ValidationError("Invalid datetime value.")

        if dt.tzinfo is None or dt.utcoffset() is None:
            raise serializers.ValidationError(
                "Datetime must include a UTC offset."
            )

        try:
            return timezone.localtime(dt)
        except OverflowError:  # year 1 or 9999 pushed out of range
            raise serializers.ValidationError("Datetime is out of range.") from None


def validate_photo(file):
    if not file or file.size == 0:
        raise ValidationError("Photo file is required and cannot be empty.")

    if file.size > MAX_FILE_SIZE:
        raise ValidationError(
            f"Photo must be {MAX_FILE_SIZE // (1024 * 1024)} MB or smaller."
        )

    ext = os.path.splitext(file.name or "")[1].lower()
    if ext not in ALLOWED_PHOTO_EXTENSIONS:
        raise ValidationError("Invalid photo format.")

    try:
        file.seek(0)
        with Image.open(file) as probe:
            if probe.format not in ALLOWED_PHOTO_FORMATS:
                raise ValidationError(
                    "Only JPG, PNG, and WebP images are allowed."
                )
            if ext not in FORMAT_EXTENSIONS[probe.format]:
                raise ValidationError(
                    "File extension does not match image content."
                )
            width, height = probe.size
            if width * height > MAX_IMAGE_PIXELS:
                raise ValidationError("Image dimensions are too large.")
            probe.verify()

        file.seek(0)
        with Image.open(file) as img:
            img.load()
    except ValidationError:
        raise
    except Exception:
        raise ValidationError("Photo is not a valid image.") from None
    finally:
        try:
            file.seek(0)
        except Exception:
            pass


def validate_document(file):
    if not file or file.size == 0:
        raise ValidationError("Document file is required and cannot be empty.")

    if file.size > MAX_FILE_SIZE:
        raise ValidationError(
            f"Document must be {MAX_FILE_SIZE // (1024 * 1024)} MB or smaller."
        )

    ext = os.path.splitext(file.name or "")[1].lower()
    if ext not in ALLOWED_DOCUMENT_EXTENSIONS:
        raise ValidationError(
            "Only PDF, DOC, DOCX, XLS, and XLSX documents are allowed."
        )

    try:
        file.seek(0)
        head = file.read(8)
    except Exception:
        raise ValidationError("Unable to read document.") from None
    finally:
        try:
            file.seek(0)
        except Exception:
            pass

    if ext == ".pdf":
        if not head.startswith(PDF_MAGIC):
            raise ValidationError("File content does not match PDF format.")
    elif ext in (".doc", ".xls"):
        if not head.startswith(OLE_MAGIC):
            raise ValidationError("File content does not match Office format.")
    elif ext == ".docx":
        _check_ooxml(file, expected_prefix="word/")
    elif ext == ".xlsx":
        _check_ooxml(file, expected_prefix="xl/")


def _check_ooxml(file, expected_prefix):
    try:
        file.seek(0)
        with zipfile.ZipFile(file) as zf:
            names = zf.namelist()
    except zipfile.BadZipFile:
        raise ValidationError("File content does not match Office format.") from None
    except Exception:
        raise ValidationError("Unable to read document.") from None
    finally:
        try:
            file.seek(0)
        except Exception:
            pass

    if not any(name.startswith(expected_prefix) for name in names):
        raise ValidationError(
            "File content does not match expected Office format."
        )