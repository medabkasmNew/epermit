import logging

from django.core.exceptions import (
    RequestDataTooBig,
    TooManyFieldsSent,
    TooManyFilesSent,
)
from rest_framework.response import Response
from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


def _message(data):
    if isinstance(data, dict):
        if "detail" in data:
            return str(data["detail"])
        first = next(iter(data.values()), None)
        return _message(first) if first is not None else "Request failed."
    if isinstance(data, list) and data:
        return _message(data[0])
    return str(data) if data else "Request failed."


def envelope_exception_handler(exc, context):
    # Django's upload limits are client errors, but DRF doesn't recognize them.
    if isinstance(exc, (RequestDataTooBig, TooManyFieldsSent, TooManyFilesSent)):
        return api_response("Request is too large.", 400)

    response = exception_handler(exc, context)

    if response is None:  # not a DRF/Django-recognized exception
        logger.error("unhandled exception in %s", context.get("view"), exc_info=exc)
        return Response(
            {"details": "Internal server error.", "status": 500, "data": None},
            status=500,
        )

    response.data = {
        "details": _message(response.data),
        "status": response.status_code,
        "data": None,
    }
    return response

def api_response(details, http_status, data=None):
    return Response(
        {"details": details, "status": http_status, "data": data},
        status=http_status,
    )