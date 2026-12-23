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

from .serializers import WhoAmISerializer

from .serializers import WhoAmISerializer

throttle_classes = [ScopedRateThrottle]
throttle_scope = "login"

logger = logging.getLogger(__name__)


def api_response(details, http_status, data=None):
    return Response(
        {"details": details, "status": http_status, "data": data},
        status=http_status,
    )


class LoginView(APIView):
    """
    Authenticate with badge_number + password and issue JWT tokens.

    200 OK           — success, returns access + refresh + user
    400 Bad Request  — body not a JSON object, missing/invalid fields,
                       or invalid credentials
    403 Forbidden    — account disabled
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

        badge_number = body.get("badge_number")
        password = body.get("password")

        if not badge_number or not password:
            return api_response(
                "badge_number and password are required.",
                status.HTTP_400_BAD_REQUEST,
            )

        if not isinstance(badge_number, str) or not isinstance(password, str):
            return api_response(
                "badge_number and password must be strings.",
                status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = authenticate(
                request=request,
                badge_number=badge_number,
                password=password,
            )

            # Same message for unknown badge and wrong password, so the
            # endpoint doesn't reveal which badge numbers exist.
            if user is None:
                return api_response(
                    "Invalid badge number or password.",
                    status.HTTP_400_BAD_REQUEST,
                )

            # Note: Django's default ModelBackend already returns None for
            # inactive users, so this branch only runs with a custom backend.
            if not user.is_active:
                return api_response(
                    "This account is disabled.",
                    status.HTTP_403_FORBIDDEN,
                )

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
        except Exception:
            # Never log the password; the badge is enough to trace the failure.
            logger.exception("login failed for badge=%s", badge_number)
            return api_response(
                "Unable to complete login.",
                status.HTTP_500_INTERNAL_SERVER_ERROR,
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
        body = request.data
        if not isinstance(body, Mapping):
            return api_response(
                "Request body must be a JSON object.",
                status.HTTP_400_BAD_REQUEST,
            )

        current_password = body.get("current_password")
        new_password = body.get("new_password")

        if not current_password or not new_password:
            return api_response(
                "current_password and new_password are required.",
                status.HTTP_400_BAD_REQUEST,
            )

        if not isinstance(current_password, str) or not isinstance(new_password, str):
            return api_response(
                "current_password and new_password must be strings.",
                status.HTTP_400_BAD_REQUEST,
            )

        if not request.user.check_password(current_password):
            return api_response(
                "Current password is incorrect.",
                status.HTTP_400_BAD_REQUEST,
            )

        if new_password == current_password:
            return api_response(
                "New password must differ from current password.",
                status.HTTP_400_BAD_REQUEST,
            )

        try:
            validate_password(new_password, user=request.user)
        except DjangoValidationError as exc:
            return api_response(
                " ".join(exc.messages) if exc.messages else "Invalid new password.",
                status.HTTP_400_BAD_REQUEST,
            )

        try:
            request.user.set_password(new_password)
            request.user.save(update_fields=["password"])
            return api_response("Password changed successfully.", status.HTTP_200_OK)
        except Exception:
            logger.exception(
                "password change failed for user_id=%s", request.user.id
            )
            return api_response(
                "Unable to change password.",
                status.HTTP_500_INTERNAL_SERVER_ERROR,
            )