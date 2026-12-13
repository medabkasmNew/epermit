import io
import os
import uuid

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.validators import RegexValidator
from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = 25_000_000

MAX_PROFILE_PIC_SIZE = 20 * 1024 * 1024

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}


validate_algerian_phone = RegexValidator(
    r"^0[567]\d{8}$",
    "Enter a valid Algerian phone number (e.g. 0551234567).",
)


def validate_and_sanitize_profile_pic(file):
    """
    Validate and sanitize an uploaded profile picture.

    Returns a ContentFile containing a RE-ENCODED image with a fresh
    UUID-based filename. Every byte of the original upload is discarded;
    only the decoded pixels survive. This neutralizes polyglot files,
    embedded scripts, and EXIF payloads.

    Raises django.core.exceptions.ValidationError on failure.
    """
    if not file:
        raise ValidationError("profile_pic file is required.")

    ext = os.path.splitext(file.name)[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationError("Only JPG, PNG, GIF, and WebP images are allowed.")

    if file.content_type not in ALLOWED_CONTENT_TYPES:
        raise ValidationError("Invalid image content type.")

    if file.size > MAX_PROFILE_PIC_SIZE:
        raise ValidationError("profile_pic must be 20 MB or smaller.")

    try:
        file.seek(0)
        img = Image.open(file)
        img.verify()
        file.seek(0)
        img = Image.open(file)
        img.load()
    except Exception:
        raise ValidationError("profile_pic is not a valid image.")

    # Apply EXIF orientation so phone photos aren't sideways after strip
    img = ImageOps.exif_transpose(img)

    # Normalize mode to RGB or RGBA
    if img.mode == "P":
        img = img.convert("RGBA")
    elif img.mode not in ("RGB", "RGBA"):
        img = img.convert("RGB")

    # Re-encode into a clean buffer. EXIF/ICC/comment blocks are NOT passed
    # through — only pixels are preserved.
    clean = io.BytesIO()
    if img.mode == "RGBA":
        img.save(clean, format="PNG", optimize=True)
        out_ext = "png"
    else:
        img.save(clean, format="JPEG", quality=85, optimize=True)
        out_ext = "jpg"
    clean.seek(0)

    filename = f"profile_{uuid.uuid4().hex}.{out_ext}"
    return ContentFile(clean.read(), name=filename)