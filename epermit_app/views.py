# permits/views.py
import logging

from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from accounts.exceptions import api_response

from .serializers import PermitCreateSerializer

logger = logging.getLogger(__name__)


class PermitCreateView(APIView):
    """
    Create a permit to work (multipart/form-data).

    POST  201 Created           - permit created
    POST  400 Bad Request       - invalid data, file or rule
    POST  401 Unauthorized      - not authenticated
    POST  415 Unsupported Media - body is not multipart/form-data
    POST  429 Too Many Requests - throttled
    POST  500 Server Error      - unexpected failure

    Validation errors and errors raised by DRF are wrapped in the
    {details, status, data} envelope by envelope_exception_handler.
    """

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "permit_create"

    def post(self, request):
        serializer = PermitCreateSerializer(
            data=request.data, context={"request": request}
        )
        # Outside the try below, so bad input stays a 400.
        serializer.is_valid(raise_exception=True)

        try:
            permit = serializer.save()
        except Exception:
            logger.exception("permit create failed for user_id=%s", request.user.id)
            return api_response(
                "Unable to create permit.", status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        # The permit is committed. Never report a failure from here on,
        # or the user will submit it a second time.
        try:
            data = serializer.data
        except Exception:
            logger.exception(
                "permit serialize failed after create, permit_id=%s", permit.pk
            )
            data = {"id": permit.pk, "number": permit.number}

        return api_response(
            "Permit created successfully.", status.HTTP_201_CREATED, data
        )