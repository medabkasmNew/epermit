# models.py
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models, transaction
from django.utils import timezone

# Adjust "accounts" to the app that holds your User model and constants.
from accounts.constants import Department, Role

from .constants import (
    Likelihood,
    PermitCategory,
    PermitStatus,
    PermitType,
    Severity,
    WorkArea,
)

UserModel = settings.AUTH_USER_MODEL


class Permit(models.Model):
    # Step 1 - work information
    number = models.CharField(
        max_length=100, unique=True, null=True, blank=True, editable=False,
    )
    permit_category = models.CharField(max_length=20, choices=PermitCategory.choices)
    permit_type = models.CharField(max_length=30, choices=PermitType.choices)
    status = models.CharField(max_length=20, choices=PermitStatus.choices)

    requester_role = models.CharField(
        max_length=20, choices=Role.choices, editable=False,
    )
    requester_department = models.CharField(
        max_length=30, choices=Department.choices, editable=False,
    )
    requester = models.ForeignKey(
        UserModel, on_delete=models.PROTECT, related_name="requested_permits",
    )
    area_supervisor = models.ForeignKey(
        UserModel, on_delete=models.PROTECT, related_name="supervised_permits",
    )
    workers = models.ManyToManyField(UserModel, related_name="permits_as_worker")

    start_at = models.DateTimeField()
    end_at = models.DateTimeField()
    work_location = models.CharField(max_length=30, choices=Department.choices)
    work_area = models.CharField(max_length=10, choices=WorkArea.choices)
    scope = models.TextField()
    hse_supervisor = models.ForeignKey(
        UserModel, on_delete=models.PROTECT, null=True, blank=True,
        related_name="hse_supervised_permits",
    )

    # Step 4 - additional remarks
    additional_remarks = models.TextField(blank=True)

    # Set by the server
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return self.number or f"Permit {self.pk}"

    def save(self, *args, **kwargs):
        adding = self._state.adding
        with transaction.atomic():
            super().save(*args, **kwargs)
            if adding and not self.number:
                # The id only exists after the insert, so the number is set here.
                stamp = timezone.localtime(self.created_at)
                self.number = (
                    f"ePTW-{self.requester.badge_number}-{self.pk}-"
                    f"{stamp:%Y%m%d%H%M%S}"
                )
                Permit.objects.filter(pk=self.pk).update(number=self.number)


class HazardAssessment(models.Model):
    """Step 2 - hazard identification."""
    permit = models.OneToOneField(
        Permit, on_delete=models.CASCADE, related_name="hazard_assessment",
    )

    # Physical hazards
    noise = models.BooleanField(default=False)
    vibration = models.BooleanField(default=False)
    heat_cold_stress = models.BooleanField(default=False)
    radiation = models.BooleanField(default=False)
    pressure = models.BooleanField(default=False)

    # Energy hazards
    electrical_energy = models.BooleanField(default=False)
    mechanical_energy = models.BooleanField(default=False)
    stored_energy = models.BooleanField(default=False)
    chemical_energy = models.BooleanField(default=False)

    # Chemical / biological hazards
    atmospheric_hazard = models.BooleanField(default=False)
    flammable_explosive_atmosphere = models.BooleanField(default=False)
    toxic_corrosive_substances = models.BooleanField(default=False)
    biological_hazard = models.BooleanField(default=False)

    # Site / task hazards
    work_at_height = models.BooleanField(default=False)
    confined_space = models.BooleanField(default=False)
    simops = models.BooleanField(default=False)

    # Risk
    severity = models.PositiveSmallIntegerField(
        choices=Severity.choices, default=Severity.SERIOUS,
    )
    likelihood = models.PositiveSmallIntegerField(
        choices=Likelihood.choices, default=Likelihood.POSSIBLE,
    )
    risk = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1), MaxValueValidator(9)],
        help_text="severity x likelihood, calculated in the view.",
    )

    def __str__(self):
        return f"Hazard assessment - {self.permit}"


class ControlMeasures(models.Model):
    """Step 3 - control measures."""
    permit = models.OneToOneField(
        Permit, on_delete=models.CASCADE, related_name="control_measures",
    )

    # General controls
    toolbox_talk = models.BooleanField(default=False)
    risk_assessment_jsa = models.BooleanField(default=False)
    required_ppe = models.BooleanField(default=False)
    worksite_coordination = models.BooleanField(default=False)

    # Energy isolation / LOTOTO
    energy_isolation = models.BooleanField(default=False)
    loto_applied = models.BooleanField(default=False)
    zero_energy_verification = models.BooleanField(default=False)
    earthing_electrical_safety = models.BooleanField(default=False)

    # Atmosphere / chemical controls
    gas_test = models.BooleanField(default=False)
    degassing_purging = models.BooleanField(default=False)
    respiratory_protection_rescue = models.BooleanField(default=False)
    fire_watch_hot_work = models.BooleanField(default=False)

    # Worksite / height / confined space
    barricades_signage = models.BooleanField(default=False)
    ventilation = models.BooleanField(default=False)
    fall_protection = models.BooleanField(default=False)
    dropped_object_prevention = models.BooleanField(default=False)
    confined_space_controls = models.BooleanField(default=False)

    lototo_personnel = models.ManyToManyField(
        UserModel, blank=True, related_name="lototo_permits",
    )
    additional_measures = models.JSONField(default=list, blank=True)

    def __str__(self):
        return f"Control measures - {self.permit}"


class PermitPhoto(models.Model):
    """Step 4 - photos related to the permit (max 5, checked in the view)."""
    permit = models.ForeignKey(
        Permit, on_delete=models.CASCADE, related_name="photos",
    )
    image = models.ImageField(upload_to="permits/photos/%Y/%m/")
    original_name = models.CharField(max_length=255)
    size = models.PositiveIntegerField()
    uploaded_by = models.ForeignKey(
        UserModel, on_delete=models.PROTECT, related_name="permit_photos",
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["uploaded_at"]

    def __str__(self):
        return self.original_name


class PermitDocument(models.Model):
    """Step 4 - documents attached to the permit."""
    permit = models.ForeignKey(
        Permit, on_delete=models.CASCADE, related_name="documents",
    )
    file = models.FileField(upload_to="permits/documents/%Y/%m/")
    original_name = models.CharField(max_length=255)
    size = models.PositiveIntegerField()
    uploaded_by = models.ForeignKey(
        UserModel, on_delete=models.PROTECT, related_name="permit_documents",
    )
    uploaded_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["uploaded_at"]

    def __str__(self):
        return self.original_name