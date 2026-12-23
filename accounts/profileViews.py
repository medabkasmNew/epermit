import logging

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import transaction
from rest_framework import status
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .serializers import ProfileSerializer
from .validators import validate_and_sanitize_profile_pic

logger = logging.getLogger(__name__)
User = get_user_model()


def api_response(details, http_status, data=None):
    return Response(
        {"details": details, "status": http_status, "data": data},
        status=http_status,
    )


def _delete_quietly(storage, name, user_id):
    try:
        storage.delete(name)
    except Exception:
        logger.warning(
            "failed to delete profile_pic=%s for user_id=%s",
            name, user_id, exc_info=True,
        )


class ProfileView(APIView):
    """
    Read and update the authenticated user's profile picture.

    GET   200 OK                — profile returned
    PATCH 200 OK                — profile_pic updated, returns full profile
    PATCH 400 Bad Request       — missing or invalid file
    PATCH 415 Unsupported Media — body is not multipart/form-data
    PATCH 429 Too Many Requests — throttled
    *     401 Unauthorized      — not authenticated
    *     500 Server Error      — unexpected failure

    Errors raised by DRF itself (401, 415, 429, parse errors) and any
    unexpected exception are wrapped in the same
    {details, status, data} envelope by core.exceptions.envelope_exception_handler.
    """

    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser]
    throttle_scope = "profile_pic"

    def get_throttles(self):
        # Only the expensive write path is throttled, not GET.
        if self.request.method == "PATCH":
            return [ScopedRateThrottle()]
        return []

    def get(self, request):
        try:
            data = ProfileSerializer(
                request.user, context={"request": request}
            ).data
        except Exception:
            logger.exception("profile fetch failed for user_id=%s", request.user.id)
            return api_response(
                "Unable to retrieve profile.", status.HTTP_500_INTERNAL_SERVER_ERROR
            )
        return api_response("Profile retrieved.", status.HTTP_200_OK, data)

    def patch(self, request):
        try:
            sanitized = validate_and_sanitize_profile_pic(
                request.FILES.get("profile_pic")
            )
        except ValidationError as exc:
            return api_response(
                exc.messages[0] if exc.messages else "Invalid profile_pic.",
                status.HTTP_400_BAD_REQUEST,
            )

        field = User._meta.get_field("profile_pic")
        storage = field.storage
        new_name = None

        try:
            # 1. Write the new file first so we know exactly what to clean up.
            new_name = storage.save(
                field.generate_filename(None, sanitized.name), sanitized
            )

            # 2. Lock the row so concurrent PATCHes can't both read the same
            #    "old" picture and orphan one of the new files.
            with transaction.atomic():
                user = User.objects.select_for_update().get(pk=request.user.pk)
                old_name = user.profile_pic.name
                user.profile_pic = new_name
                user.save(update_fields=["profile_pic"])

                # 3. Delete the old file only after the DB commit succeeds.
                if old_name:
                    transaction.on_commit(
                        lambda: _delete_quietly(storage, old_name, user.pk)
                    )
        except User.DoesNotExist:
            # Account was deleted between the auth check and this query.
            logger.warning(
                "profile update: user_id=%s disappeared mid-request",
                request.user.id,
            )
            if new_name:
                _delete_quietly(storage, new_name, request.user.id)
            return api_response(
                "Account no longer exists.",
                status.HTTP_401_UNAUTHORIZED,
            )
        except Exception:
            logger.exception("profile update failed for user_id=%s", request.user.id)
            if new_name:
                _delete_quietly(storage, new_name, request.user.id)
            return api_response(
                "Unable to update profile.", status.HTTP_500_INTERNAL_SERVER_ERROR
            )

        # The update is committed. Serialization failure must be logged and
        # returned as 500 — not silently dropped.
        try:
            data = ProfileSerializer(user, context={"request": request}).data
        except Exception:
            logger.exception(
                "profile serialize failed after update, user_id=%s", user.pk
            )
            return api_response(
                "Profile updated but failed to serialize.",
                status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        return api_response("Profile picture updated.", status.HTTP_200_OK, data)