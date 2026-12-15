import io
import logging
import os
import uuid
import warnings

from django.core.exceptions import ValidationError
from django.core.files.base import ContentFile
from django.core.validators import RegexValidator
from PIL import Image, ImageOps

logger = logging.getLogger(__name__)

MAX_IMAGE_PIXELS = 25_000_000  # hard limit, enforced below
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS

MAX_PROFILE_PIC_SIZE = 5 * 1024 * 1024
MAX_DIMENSION = 1024  # avatars are downscaled to fit in 1024x1024

ALLOWED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
ALLOWED_CONTENT_TYPES = {"image/jpeg", "image/png", "image/gif", "image/webp"}
ALLOWED_FORMATS = {"JPEG", "PNG", "GIF", "WEBP"}

INVALID_IMAGE = "profile_pic is not a valid image."


validate_algerian_phone = RegexValidator(
    r"^0[567]\d{8}$",
    "Enter a valid Algerian phone number (e.g. 0551234567).",
)


def validate_and_sanitize_profile_pic(file):
    """
    Validate and sanitize an uploaded profile picture.

    Returns a ContentFile containing a RE-ENCODED, downscaled image with a
    fresh UUID-based filename. Only decoded pixels survive (first frame for
    animated images); EXIF/ICC/comments and any polyglot payload are dropped.

    Raises django.core.exceptions.ValidationError on ANY failure, so callers
    never see Pillow/OS errors.
    """
    if not file:
        raise ValidationError("profile_pic file is required.")

    ext = os.path.splitext(file.name or "")[1].lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise ValidationError("Only JPG, PNG, GIF, and WebP images are allowed.")

    # Client-supplied: only a cheap early filter. The real check is the decode.
    if getattr(file, "content_type", None) not in ALLOWED_CONTENT_TYPES:
        raise ValidationError("Invalid image content type.")

    if file.size > MAX_PROFILE_PIC_SIZE:
        raise ValidationError(
            f"profile_pic must be {MAX_PROFILE_PIC_SIZE // (1024 * 1024)} MB or smaller."
        )

    try:
        # Turn Pillow's decompression-bomb *warning* (25M-50M px) into an error.
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)

            file.seek(0)
            probe = Image.open(file)
            if probe.format not in ALLOWED_FORMATS:
                raise ValidationError("Only JPG, PNG, GIF, and WebP images are allowed.")
            width, height = probe.size
            if width * height > MAX_IMAGE_PIXELS:
                raise ValidationError("Image dimensions are too large.")
            probe.verify()

            # verify() invalidates the object; reopen to actually decode.
            file.seek(0)
            img = Image.open(file)
            img.load()

        # Apply EXIF orientation so phone photos aren't sideways after stripping.
        img = ImageOps.exif_transpose(img)

        # Normalize mode, keeping alpha where it exists.
        if img.mode in ("P", "LA", "PA"):
            img = img.convert("RGBA")
        elif img.mode not in ("RGB", "RGBA"):
            img = img.convert("RGB")

        img.thumbnail((MAX_DIMENSION, MAX_DIMENSION), Image.Resampling.LANCZOS)

        clean = io.BytesIO()
        if img.mode == "RGBA":
            img.save(clean, format="PNG", optimize=True)
            out_ext = "png"
        else:
            img.save(clean, format="JPEG", quality=85, optimize=True)
            out_ext = "jpg"
        clean.seek(0)
    except ValidationError:
        raise
    except Exception as exc:
        # Log the real cause (OSError, ValueError, SyntaxError, TypeError,
        # DecompressionBombError/Warning, ...) so debugging is possible.
        # The client still gets the generic message.
        logger.warning(
            "profile_pic rejected: %s: %s",
            type(exc).__name__,
            exc,
        )
        raise ValidationError(INVALID_IMAGE) from None

    filename = f"profile_{uuid.uuid4().hex}.{out_ext}"
    return ContentFile(clean.read(), name=filename)