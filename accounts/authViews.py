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

from exceptions import api_response
logger = logging.getLogger(__name__)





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

    200 OK           — password changed successfully
    400 Bad Request  — malformed request, missing/invalid fields,
                       incorrect current password, or weak new password
    401 Unauthorized — authentication required
    429 Too Many Requests — throttled

    Existing JWT tokens remain valid after a successful password change.
    The access token expires within 10 minutes and the refresh token
    within 3 days, according to the configured token lifetimes.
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