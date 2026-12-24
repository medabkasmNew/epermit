# rules.py
from datetime import timedelta

# Time rules
START_TOLERANCE = timedelta(minutes=5)
MIN_DURATION = timedelta(minutes=30)

# Role rule
MIN_CREATE_ROLE_LEVEL = 3

# Additional control measures
MAX_ADDITIONAL_MEASURES = 20
MAX_MEASURE_LENGTH = 200

# File rules
MAX_PHOTOS = 5
MAX_DOCUMENTS = 5
MAX_FILE_SIZE = 20 * 1024 * 1024  # 20 MB

# Controls required on every permit
REQUIRED_CONTROLS = (
    "toolbox_talk",
    "risk_assessment_jsa",
    "required_ppe",
)