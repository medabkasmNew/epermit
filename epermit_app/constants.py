from django.db import models


class PermitType(models.TextChoices):
    """Predefined options for Permit.permit_type. Add one line per new type."""
    WORK_AT_HEIGHT = "work_at_height", "Work at height"
    CONFINED_SPACE = "confined_space", "Confined space"
    ELECTRICAL_WORK = "electrical_work", "Electrical work"
    EXCAVATION_WORK = "excavation_work", "Excavation work"
    LIFTING_OPERATION = "lifting_operation", "Lifting operation"


class PermitCategory(models.TextChoices):
    COLD_WORK = "cold_work", "Cold work"
    HOT_WORK = "hot_work", "Hot work"


class PermitStatus(models.TextChoices):
    DRAFT = "draft", "Draft"
    PENDING = "pending", "Pending"
    APPROVED = "approved", "Approved"
    CLOSED = "closed", "Closed"
    REJECTED = "rejected", "Rejected"
    PAUSED = "paused", "Paused"


class WorkArea(models.TextChoices):
    INSIDE = "inside", "Inside responsible area"
    OUTSIDE = "outside", "Outside responsible area"


class Severity(models.IntegerChoices):
    MINOR = 1, "1 - Minor"
    SERIOUS = 2, "2 - Serious"
    MAJOR_FATAL = 3, "3 - Major / fatal"


class Likelihood(models.IntegerChoices):
    UNLIKELY = 1, "1 - Unlikely"
    POSSIBLE = 2, "2 - Possible"
    LIKELY = 3, "3 - Likely"


class FileType(models.TextChoices):
    PHOTO = "photo", "Photo"
    DOCUMENT = "document", "Document"

    

class MandatoryPPE(models.TextChoices):
    """Always required on site. Must all be present in EPermit.mandatory_ppe."""
    SAFETY_HELMET = "safety_helmet", "Safety helmet"
    SAFETY_SHOES = "safety_shoes", "Safety shoes"
    SAFETY_GLASSES = "safety_glasses", "Safety glasses"
    SAFETY_VEST = "safety_vest", "Safety vest"
    HEARING_PROTECTION = "hearing_protection", "Hearing protection"


class AdditionalPPE(models.TextChoices):
    """Offered as checkboxes. The user ticks the ones the job needs."""
    LIFE_JACKET = "life_jacket", "Life jacket"
    SAFETY_HARNESS = "safety_harness", "Safety harness"
    GLOVES = "gloves", "Gloves"
    MASKS = "masks", "Masks"
    FACE_PROTECTION_VISOR = "face_protection_visor", "Face protection visor"

class AdditionalCertificate(models.TextChoices):
    """Certificates of additional work required."""
    WORK_AT_HEIGHT = "work_at_height", "Work at height"
    CONFINED_SPACE = "confined_space", "Confined space"
    ELECTRICAL_WORK = "electrical_work", "Travaux électriques"
    X_RAY_WORK = "x_ray_work", "X-Ray work"

class Tooling(models.TextChoices):
    """Predefined tooling options."""
    LADDERS = "ladders", "Ladders"
    SCAFFOLDS = "scaffolds", "Scaffolds"
    PODIUMS = "podiums", "Podiums"
    TOWER_SCAFFOLDS = "tower_scaffolds", "Tower scaffolds"
    VERTICAL_LIFTS = "vertical_lifts", "Vertical lifts"
    BOOM_TYPE_LIFTS = "boom_type_lifts", "Boom type lifts"
    MAIN_LIFT = "main_lift", "Main lift"