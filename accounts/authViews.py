import logging
from collections.abc import Mapping

from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .serializers import WhoAmISerializer *


logger = logging.getLogger(__name__)


def api_response(details, http_status, data=None):
    return Response(
        {"details": details, "status": http_status, "data": data},
        status=http_status,
    )


class LoginView(APIView):
    """
        Authenticate a user with badge_number and password, then issue JWT tokens.

        200 OK           — authentication successful; returns access, refresh, and user.
        400 Bad Request  — missing or invalid fields, invalid credentials, or
                           inactive account (generic message).
        429 Too Many Requests — login rate limit exceeded.
        500 Internal Server Error — unexpected server-side failure.
    """
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "login"

    def post(self, request):
        serializer = LoginSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)

        user = serializer.validated_data["user"]

        refresh = RefreshToken.for_user(user)

        return api_response(
            "Login successful.",
            status.HTTP_200_OK,
            {
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "user": WhoAmISerializer(user).data,
            },
        )


class LogoutView(APIView):
    """
    Blacklist the supplied refresh token.

    200 OK           — token blacklisted, user logged out
    400 Bad Request  — body not a JSON object, or refresh missing/not a string
    401 Unauthorized — invalid / expired / already-blacklisted token
    500 Server Error — unexpected failure
    """
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        body = request.data
        if not isinstance(body, Mapping):
            return api_response(
                "Request body must be a JSON object.",
                status.HTTP_400_BAD_REQUEST,
            )

        refresh_token = body.get("refresh")

        if not refresh_token:
            return api_response(
                "refresh is required.",
                status.HTTP_400_BAD_REQUEST,
            )

        if not isinstance(refresh_token, str):
            return api_response(
                "refresh must be a string.",
                status.HTTP_400_BAD_REQUEST,
            )

        try:
            RefreshToken(refresh_token).blacklist()
            return api_response("Logged out successfully.", status.HTTP_200_OK)
        except TokenError:
            return api_response(
                "Invalid or expired refresh token.",
                status.HTTP_401_UNAUTHORIZED,
            )
        except Exception:
            logger.exception("logout failed")
            return api_response(
                "Unable to complete logout.",
                status.HTTP_500_INTERNAL_SERVER_ERROR,
            )


class ChangePasswordView(APIView):
    """
    Change the authenticated user's password.

    200 OK           — password changed
    400 Bad Request  — body not a JSON object, missing/invalid fields,
                       wrong current password, weak new password
    401 Unauthorized — not authenticated
    429 Too Many Requests — throttled
    500 Server Error — unexpected failure

    Existing tokens remain valid after a successful change (no forced
    logout). The access token expires within 10 min, the refresh within
    3 days, or on explicit logout.
    """
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password_change"

    def post(self, request):
        serializer = ChangePasswordSerializer(
            data=request.data,
            context={"request": request},
        )
        serializer.is_valid(raise_exception=True)

        user = serializer.validated_data["user"]
        new_password = serializer.validated_data["new_password"]

        user.set_password(new_password)
        user.save(update_fields=["password"])

        return api_response(
            "Password changed successfully.",
            status.HTTP_200_OK,
        )