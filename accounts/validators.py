from django.core.exceptions import ValidationError
from django.core.validators import RegexValidator
from PIL import Image, UnidentifiedImageError

Image.MAX_IMAGE_PIXELS = 25_000_000

MAX_PROFILE_PIC_SIZE = 20 * 1024 * 1024  # 20 MB


validate_algerian_phone = RegexValidator(
    r"^0[567]\d{8}$",
    "Enter a valid Algerian phone number (e.g. 0551234567).",
)


def validate_profile_pic(file):
    """
    Validate an uploaded profile picture.

    Raises django.core.exceptions.ValidationError on failure.
    Returns None on success.

    Checks:
      1. file is present
      2. declared content type is image/*
      3. size <= 20 MB
      4. bytes decode as a real image
    """
    if not file:
        raise ValidationError("profile_pic file is required.")

    if not file.content_type.startswith("image/"):
        raise ValidationError("profile_pic must be an image.")

    if file.size > MAX_PROFILE_PIC_SIZE:
        raise ValidationError("profile_pic must be 20 MB or smaller.")

    try:
        img = Image.open(file)
        img.verify()
    except (UnidentifiedImageError, Exception):
        raise ValidationError("profile_pic is not a valid image.")
    finally:
        file.seek(0)