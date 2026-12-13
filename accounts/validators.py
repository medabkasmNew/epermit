from django.core.validators import RegexValidator

validate_algerian_phone = RegexValidator(
    regex=r"^0[567]\d{8}$",
    message="Enter an Algerian mobile number.",
)

def validate_profile_pic(file):
    """
    Validate an uploaded profile picture.

    Raises django.core.exceptions.ValidationError on failure.
    Returns None on success.

    Checks:
      1. file is present
      2. declared content type is image/*
      3. size <= MAX_PROFILE_PIC_SIZE
      4. bytes decode as a real image (defeats renamed executables)
    """
    if not file:
        raise ValidationError("profile_pic file is required.")

    if not file.content_type.startswith("image/"):
        raise ValidationError("profile_pic must be an image.")

    if file.size > MAX_PROFILE_PIC_SIZE:
        raise ValidationError("profile_pic must be 5 MB or smaller.")

    try:
        img = Image.open(file)
        img.verify()
    except (UnidentifiedImageError, Exception):
        raise ValidationError("profile_pic is not a valid image.")
    finally:
        file.seek(0)