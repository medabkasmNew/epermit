import os

from django.contrib import admin

from .models import Additional, ControlMeasures, HazardAssessment, Permit


class HazardAssessmentInline(admin.StackedInline):
    model = HazardAssessment
    extra = 1
    max_num = 1
    can_delete = False
    readonly_fields = ("risk",)
    fieldsets = (
        ("Physical hazards", {"fields": (
            "noise", "vibration", "heat_cold_stress", "radiation", "pressure",
        )}),
        ("Energy hazards", {"fields": (
            "electrical_energy", "mechanical_energy", "stored_energy", "chemical_energy",
        )}),
        ("Chemical / biological hazards", {"fields": (
            "atmospheric_hazard", "flammable_explosive_atmosphere",
            "toxic_corrosive_substances", "biological_hazard",
        )}),
        ("Site / task hazards", {"fields": (
            "work_at_height", "confined_space", "simops",
        )}),
        ("Risk", {"fields": ("severity", "likelihood", "risk")}),
    )


class ControlMeasuresInline(admin.StackedInline):
    model = ControlMeasures
    extra = 1
    max_num = 1
    can_delete = False
    filter_horizontal = ("lototo_personnel",)
    fieldsets = (
        ("General controls", {"fields": (
            "toolbox_talk", "risk_assessment_jsa", "required_ppe", "worksite_coordination",
        )}),
        ("Energy isolation / LOTOTO", {"fields": (
            "energy_isolation", "loto_applied", "zero_energy_verification",
            "earthing_electrical_safety",
        )}),
        ("Atmosphere / chemical controls", {"fields": (
            "gas_test", "degassing_purging", "respiratory_protection_rescue",
            "fire_watch_hot_work",
        )}),
        ("Worksite / height / confined space", {"fields": (
            "barricades_signage", "ventilation", "fall_protection",
            "dropped_object_prevention", "confined_space_controls",
        )}),
        ("Lists", {"fields": ("lototo_personnel", "additional_measures")}),
    )


class AdditionalInline(admin.TabularInline):
    model = Additional
    extra = 1
    fields = ("type", "file", "original_name", "size", "uploaded_by", "uploaded_at")
    readonly_fields = ("original_name", "size", "uploaded_by", "uploaded_at")


@admin.register(Permit)
class PermitAdmin(admin.ModelAdmin):
    list_display = (
        "number", "permit_category", "permit_type", "status",
        "requester", "work_location", "work_area", "start_at", "end_at",
    )
    list_filter = ("status", "permit_category", "permit_type", "work_area", "work_location")
    search_fields = ("number", "scope")
    readonly_fields = ("number", "requester_role", "requester_department")
    filter_horizontal = ("workers",)
    inlines = [HazardAssessmentInline, ControlMeasuresInline, AdditionalInline]
    fieldsets = (
        ("Work information", {"fields": (
            "number", "permit_category", "permit_type", "status",
            "requester", "requester_role", "requester_department",
            "supervisor", "hse_supervisor", "workers",
            "start_at", "end_at", "work_location", "work_area", "scope",
        )}),
        ("Additional", {"fields": ("additional_remarks",)}),
    )

    def save_model(self, request, obj, form, change):
        # For testing only: the real view fills these from the requester.
        if not change:
            obj.requester_role = obj.requester.role
            obj.requester_department = obj.requester.department
        super().save_model(request, obj, form, change)

    def save_formset(self, request, form, formset, change):
        instances = formset.save(commit=False)
        for obj in formset.deleted_objects:
            obj.delete()
        for obj in instances:
            if isinstance(obj, HazardAssessment):
                obj.risk = obj.severity * obj.likelihood
            elif isinstance(obj, Additional) and not obj.pk:
                obj.original_name = os.path.basename(obj.file.name)
                obj.size = obj.file.size
                obj.uploaded_by = request.user
            obj.save()
        formset.save_m2m()