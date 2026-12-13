import logging

from django.core.exceptions import ValidationError
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import ProfileSerializer
from .validators import validate_and_sanitize_profile_pic

logger = logging.getLogger(__name__)


class ProfileView(APIView):
    """
    Read and update the authenticated user's profile picture.

    GET   200 OK           — profile returned
    GET   401 Unauthorized — not authenticated
    GET   500 Server Error — unexpected failure

    PATCH 200 OK           — profile_pic updated, returns full profile
    PATCH 400 Bad Request  — missing or invalid file
    PATCH 401 Unauthorized — not authenticated
    PATCH 500 Server Error — unexpected failure
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        try:
            serializer = ProfileSerializer(
                request.user,
                context={"request": request},
            )
            return Response(
                {
                    "details": "Profile retrieved.",
                    "status": status.HTTP_200_OK,
                    "data": serializer.data,
                },
                status=status.HTTP_200_OK,
            )
        except Exception:
            logger.exception("profile fetch failed for user_id=%s", request.user.id)
            return Response(
                {
                    "details": "Unable to retrieve profile.",
                    "status": status.HTTP_500_INTERNAL_SERVER_ERROR,
                    "data": None,
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def patch(self, request):
        profile_pic = request.FILES.get("profile_pic")

        try:
            sanitized = validate_and_sanitize_profile_pic(profile_pic)
        except ValidationError as exc:
            return Response(
                {
                    "details": exc.messages[0] if exc.messages else "Invalid profile_pic.",
                    "status": status.HTTP_400_BAD_REQUEST,
                    "data": None,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        old_pic = request.user.profile_pic

        # Save the new (sanitized) file first — if this fails, the user keeps
        # the old picture. Deletion happens only on success.
        try:
            request.user.profile_pic = sanitized
            request.user.save(update_fields=["profile_pic"])
        except Exception:
            logger.exception("profile update failed for user_id=%s", request.user.id)
            return Response(
                {
                    "details": "Unable to update profile.",
                    "status": status.HTTP_500_INTERNAL_SERVER_ERROR,
                    "data": None,
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

        # New file is on disk — now remove the previous one.
        if old_pic and old_pic.name:
            try:
                old_pic.storage.delete(old_pic.name)
            except Exception:
                logger.warning(
                    "failed to delete old profile_pic=%s for user_id=%s",
                    old_pic.name,
                    request.user.id,
                )

        try:
            serializer = ProfileSerializer(
                request.user,
                context={"request": request},
            )
            return Response(
                {
                    "details": "Profile picture updated.",
                    "status": status.HTTP_200_OK,
                    "data": serializer.data,
                },
                status=status.HTTP_200_OK,
            )
        except Exception:
            logger.exception(
                "profile serialize failed after update, user_id=%s",
                request.user.id,
            )
            return Response(
                {
                    "details": "Profile updated but failed to serialize.",
                    "status": status.HTTP_500_INTERNAL_SERVER_ERROR,
                    "data": None,
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )