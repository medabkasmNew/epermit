from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.core.validators import RegexValidator
from django.db import models

from .constants import Role, Department, ROLE_LEVEL
from .validators import validate_algerian_phone
from django.contrib.auth.password_validation import validate_password


class UserManager(BaseUserManager):
    use_in_migrations = True

    def _create_user(self, badge_number, password, **extra_fields):
        if not badge_number:
            raise ValueError("The badge number is required.")

        if not password:
            raise ValueError("A password is required.")

        user = self.model(badge_number=badge_number, **extra_fields)
        validate_password(password, user)
        user.set_password(password)
        user.full_clean()
        user.save(using=self._db)

        return user

    def create_user(self, badge_number, password, **extra_fields):
        extra_fields.setdefault("is_staff", False)
        extra_fields.setdefault("is_superuser", False)

        if extra_fields.get("is_staff") or extra_fields.get("is_superuser"):
            raise ValueError("Use create_superuser() for privileged accounts.")

        return self._create_user(badge_number, password, **extra_fields)

    def create_superuser(self, badge_number, password, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("role", Role.ADMIN)

        if extra_fields.get("is_staff") is not True:
            raise ValueError("Superuser must have is_staff=True.")

        if extra_fields.get("is_superuser") is not True:
            raise ValueError("Superuser must have is_superuser=True.")

        if extra_fields.get("role") != Role.ADMIN:
            raise ValueError("Superuser must have ADMIN role.")

        return self._create_user(badge_number, password, **extra_fields)



class User(AbstractUser):
    username = None  # badge_number is the login

    badge_number = models.CharField(
        max_length=4,
        unique=True,
        validators=[RegexValidator(r"^\d{4}$", "Badge number must be exactly 4 digits.")],
    )

    # override AbstractUser.email → unique, but optional
    # null=True so multiple users without an email don't collide on the unique index
    email = models.EmailField(unique=True, blank=True, null=True)

    department = models.CharField(
        max_length=30,
        choices=Department.choices,
        default=Department.OTHER,
    )

    phone_number = models.CharField(
        max_length=10,
        blank=True,
        default="",
        validators=[validate_algerian_phone],
    )

    role = models.CharField(
        max_length=20,
        choices=Role.choices,
        default=Role.OPERATOR,
    )
    profile_pic = models.ImageField(
        upload_to="profiles/",
        null=True,
        blank=True,
    )
    USERNAME_FIELD = "badge_number"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    objects = UserManager()

    @property
    def level(self) -> int:
        return ROLE_LEVEL[self.role]

    def __str__(self):
        return self.badge_number

