# serializers.py
import logging

from django.contrib.auth import get_user_model
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers

from accounts.constants import Department, ROLE_LEVEL

from .constants import (
    Likelihood,
    PermitCategory,
    PermitStatus,
    PermitType,
    Severity,
    WorkArea,
)
from .models import (
    ControlMeasures,
    HazardAssessment,
    Permit,
    PermitDocument,
    PermitPhoto,
)
from .rules import (
    MAX_ADDITIONAL_MEASURES,
    MAX_DOCUMENTS,
    MAX_MEASURE_LENGTH,
    MAX_PHOTOS,
    MIN_CREATE_ROLE_LEVEL,
    MIN_DURATION,
    REQUIRED_CONTROLS,
    START_TOLERANCE,
)
from .validators import (
    AwareDateTimeField,
    validate_document,
    validate_photo,
)

UserModel = get_user_model()
logger = logging.getLogger(__name__)


def resolve_user_by_badge(badge, label):
    user = UserModel.objects.filter(badge_number=badge).first()
    if user is None:
        raise serializers.ValidationError(
            f"Unknown badge number for {label}."
        )
    return user


class HazardAssessmentInputSerializer(serializers.Serializer):
    # Physical hazards
    noise = serializers.BooleanField(default=False)
    vibration = serializers.BooleanField(default=False)
    heat_cold_stress = serializers.BooleanField(default=False)
    radiation = serializers.BooleanField(default=False)
    pressure = serializers.BooleanField(default=False)

    # Energy hazards
    electrical_energy = serializers.BooleanField(default=False)
    mechanical_energy = serializers.BooleanField(default=False)
    stored_energy = serializers.BooleanField(default=False)
    chemical_energy = serializers.BooleanField(default=False)

    # Atmospheric, chemical and biological hazards
    atmospheric_hazard = serializers.BooleanField(default=False)
    flammable_explosive_atmosphere = serializers.BooleanField(default=False)
    toxic_corrosive_substances = serializers.BooleanField(default=False)
    biological_hazard = serializers.BooleanField(default=False)

    # Worksite and task hazards
    work_at_height = serializers.BooleanField(default=False)
    confined_space = serializers.BooleanField(default=False)
    simops = serializers.BooleanField(default=False)

    # Risk inputs
    severity = serializers.ChoiceField(
        choices=Severity.choices, default=Severity.SERIOUS
    )
    likelihood = serializers.ChoiceField(
        choices=Likelihood.choices, default=Likelihood.POSSIBLE
    )

class ControlMeasuresInputSerializer(serializers.Serializer):
    # General controls
    toolbox_talk = serializers.BooleanField(default=False)
    risk_assessment_jsa = serializers.BooleanField(default=False)
    required_ppe = serializers.BooleanField(default=False)
    worksite_coordination = serializers.BooleanField(default=False)

    # Energy isolation / LOTOTO
    energy_isolation = serializers.BooleanField(default=False)
    loto_applied = serializers.BooleanField(default=False)
    zero_energy_verification = serializers.BooleanField(default=False)
    earthing_electrical_safety = serializers.BooleanField(default=False)

    # Atmosphere / chemical controls
    gas_test = serializers.BooleanField(default=False)
    degassing_purging = serializers.BooleanField(default=False)
    respiratory_protection_rescue = serializers.BooleanField(default=False)
    fire_watch_hot_work = serializers.BooleanField(default=False)

    # Worksite / height / confined space
    barricades_signage = serializers.BooleanField(default=False)
    ventilation = serializers.BooleanField(default=False)
    fall_protection = serializers.BooleanField(default=False)
    dropped_object_prevention = serializers.BooleanField(default=False)
    confined_space_controls = serializers.BooleanField(default=False)

    # Personnel and additional measures
    lototo_personnel = serializers.ListField(
        child=serializers.CharField(),
        required=False,
        default=list,
    )
    additional_measures = serializers.ListField(
        child=serializers.CharField(allow_blank=True),
        required=False,
        default=list,
    )

    def validate_lototo_personnel(self, value):
        if len(value) != len(set(value)):
            raise serializers.ValidationError(
                "Duplicate LOTOTO personnel are not allowed."
            )
        return value

    def validate_additional_measures(self, value):
        cleaned = [measure for measure in value if measure != ""]
        if len(cleaned) > MAX_ADDITIONAL_MEASURES:
            raise serializers.ValidationError(
                f"No more than {MAX_ADDITIONAL_MEASURES} additional measures are allowed."
            )
        for measure in cleaned:
            if len(measure) > MAX_MEASURE_LENGTH:
                raise serializers.ValidationError(
                    f"Each additional measure must be {MAX_MEASURE_LENGTH} characters or fewer."
                )
        return cleaned


class PermitCreateSerializer(serializers.Serializer):
    # General permit information
    permit_category = serializers.ChoiceField(choices=PermitCategory.choices)
    permit_type = serializers.ChoiceField(choices=PermitType.choices)

    # People (badge numbers)
    area_supervisor = serializers.CharField()
    workers = serializers.ListField(
        child=serializers.CharField(),
        allow_empty=False,
    )

    # Schedule and location
    start_at = AwareDateTimeField()
    end_at = AwareDateTimeField()
    work_location = serializers.ChoiceField(choices=Department.choices)
    work_area = serializers.ChoiceField(choices=WorkArea.choices)

    # Scope and remarks
    scope = serializers.CharField(allow_blank=False)
    additional_remarks = serializers.CharField(
        required=False, allow_blank=True, default=""
    )

    # Nested blocks
    hazard_assessment = HazardAssessmentInputSerializer(required=False)
    control_measures = ControlMeasuresInputSerializer(required=False)

    # Files
    photos = serializers.ListField(
        child=serializers.FileField(validators=[validate_photo]),
        required=False,
        default=list,
        max_length=MAX_PHOTOS,
    )
    documents = serializers.ListField(
        child=serializers.FileField(validators=[validate_document]),
        required=False,
        default=list,
        max_length=MAX_DOCUMENTS,
    )

    def validate(self, attrs):
        user = self.context["request"].user

        # 1. Role level
        if ROLE_LEVEL.get(user.role, 0) < MIN_CREATE_ROLE_LEVEL:
            raise serializers.ValidationError(
                "You do not have permission to create a permit."
            )

        # 2. Time rules
        now = timezone.now()
        start = attrs["start_at"]
        end = attrs["end_at"]

        if start < now - START_TOLERANCE:
            raise serializers.ValidationError(
                f"Start time cannot be more than "
                f"{int(START_TOLERANCE.total_seconds() // 60)} minutes in the past."
            )
        if end < now:
            raise serializers.ValidationError(
                "End time cannot be in the past."
            )
        if end <= start:
            raise serializers.ValidationError(
                "End time must be later than start time."
            )
        if end - start < MIN_DURATION:
            raise serializers.ValidationError(
                f"Work duration must be at least "
                f"{int(MIN_DURATION.total_seconds() // 60)} minutes."
            )

        # 3. Area supervisor
        supervisor = resolve_user_by_badge(
            attrs["area_supervisor"], "area supervisor"
        )
        if not supervisor.is_active:
            raise serializers.ValidationError(
                "Area supervisor must be an active user."
            )
        if supervisor.department != attrs["work_location"]:
            raise serializers.ValidationError(
                "Area supervisor department must match the work location."
            )

        # 4. Workers
        worker_badges = attrs["workers"]
        if len(worker_badges) != len(set(worker_badges)):
            raise serializers.ValidationError(
                "Duplicate workers are not allowed."
            )

        workers = []
        for badge in worker_badges:
            worker = resolve_user_by_badge(badge, "worker")
            if not worker.is_active:
                raise serializers.ValidationError(
                    "All workers must be active users."
                )
            if worker.department != user.department:
                raise serializers.ValidationError(
                    "Workers must belong to the same department as the requester."
                )
            if worker.pk == user.pk:
                raise serializers.ValidationError(
                    "Requester cannot be included in the workers list."
                )
            if worker.pk == supervisor.pk:
                raise serializers.ValidationError(
                    "Area supervisor cannot be included in the workers list."
                )
            workers.append(worker)

        # 5. Controls required on every permit
        controls_block = attrs.get("control_measures") or {}
        missing = [
            name for name in REQUIRED_CONTROLS if not controls_block.get(name)
        ]
        if missing:
            raise serializers.ValidationError(
                "Missing required control measures: " + ", ".join(missing) + "."
            )

        # 6. LOTOTO personnel (optional, but must be workers)
        lototo_users = []
        worker_pks = {w.pk for w in workers}
        for badge in controls_block.get("lototo_personnel") or []:
            person = resolve_user_by_badge(badge, "LOTOTO personnel")
            if not person.is_active:
                raise serializers.ValidationError(
                    "LOTOTO personnel must be active users."
                )
            if person.pk not in worker_pks:
                raise serializers.ValidationError(
                    "All LOTOTO personnel must be included in the workers list."
                )
            lototo_users.append(person)

        # Store resolved objects for create()
        self._area_supervisor = supervisor
        self._workers = workers
        self._lototo_users = lototo_users

        return attrs

    def to_representation(self, instance):
        return PermitSummarySerializer(instance, context=self.context).data

    def create(self, validated_data):
        saved_files = []
        try:
            with transaction.atomic():
                return self._create_permit(validated_data, saved_files)
        except Exception:
            # The database rolls back by itself, files on disk do not.
            for field_file in saved_files:
                try:
                    field_file.storage.delete(field_file.name)
                except Exception:
                    logger.warning(
                        "failed to delete file=%s", field_file.name, exc_info=True
                    )
            raise

    def _save_attachment(self, instance, field_file, saved_files):
        try:
            instance.save()
        finally:
            # _committed is True once the file has been written to storage.
            if field_file._committed:
                saved_files.append(field_file)

    def _create_permit(self, validated_data, saved_files):
        user = self.context["request"].user
        # Field names match the model fields, so the blocks are unpacked directly.
        hazards = {
            "severity": Severity.SERIOUS,
            "likelihood": Likelihood.POSSIBLE,
            **(validated_data.get("hazard_assessment") or {}),
        }
        controls = dict(validated_data.get("control_measures") or {})
        controls.pop("lototo_personnel", None)  # many-to-many, set below
        photos = validated_data.get("photos") or []
        documents = validated_data.get("documents") or []

        permit = Permit.objects.create(
            permit_category=validated_data["permit_category"],
            permit_type=validated_data["permit_type"],
            status=PermitStatus.PENDING,
            requester=user,
            requester_role=user.role,
            requester_department=user.department,
            area_supervisor=self._area_supervisor,
            start_at=validated_data["start_at"],
            end_at=validated_data["end_at"],
            work_location=validated_data["work_location"],
            work_area=validated_data["work_area"],
            scope=validated_data["scope"],
            additional_remarks=validated_data.get("additional_remarks", ""),
            hse_supervisor=None,
        )
        permit.workers.set(self._workers)

        HazardAssessment.objects.create(
            permit=permit,
            risk=hazards["severity"] * hazards["likelihood"],
            **hazards,
        )
        control_measures = ControlMeasures.objects.create(
            permit=permit, **controls
        )
        control_measures.lototo_personnel.set(self._lototo_users)

        for photo in photos:
            item = PermitPhoto(
                permit=permit,
                image=photo,
                original_name=photo.name,
                size=photo.size,
                uploaded_by=user,
            )
            self._save_attachment(item, item.image, saved_files)

        for document in documents:
            item = PermitDocument(
                permit=permit,
                file=document,
                original_name=document.name,
                size=document.size,
                uploaded_by=user,
            )
            self._save_attachment(item, item.file, saved_files)

        return permit


class PermitSummarySerializer(serializers.ModelSerializer):
    requester = serializers.SerializerMethodField()
    area_supervisor = serializers.SerializerMethodField()
    workers = serializers.SerializerMethodField()
    hse_supervisor = serializers.SerializerMethodField()

    class Meta:
        model = Permit
        fields = [
            "id",
            "number",
            "permit_category",
            "permit_type",
            "status",
            "requester_role",
            "requester_department",
            "requester",
            "area_supervisor",
            "workers",
            "start_at",
            "end_at",
            "work_location",
            "work_area",
            "scope",
            "hse_supervisor",
            "additional_remarks",
            "created_at",
        ]
        read_only_fields = fields

    def get_requester(self, obj):
        return obj.requester.badge_number

    def get_area_supervisor(self, obj):
        return obj.area_supervisor.badge_number

    def get_workers(self, obj):
        return [worker.badge_number for worker in obj.workers.all()]

    def get_hse_supervisor(self, obj):
        if obj.hse_supervisor is None:
            return None
        return obj.hse_supervisor.badge_number