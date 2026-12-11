import logging

from django.contrib.auth import authenticate
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.exceptions import TokenError
from .serializers import WhoAmISerializer

logger = logging.getLogger(__name__)


# ... HealthView, WhoAmIView unchanged ...


class LoginView(APIView):
    """
    Authenticate with badge_number + password and issue JWT tokens.

    200 OK           — success, returns access + refresh + user
    400 Bad Request  — missing fields or invalid credentials
    403 Forbidden    — account disabled
    500 Server Error — unexpected failure
    """
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        badge_number = request.data.get("badge_number")
        password = request.data.get("password")
        print(badge_number,password)
        if not badge_number or not password:
            return Response(
                {
                    "details": "badge_number and password are required.",
                    "status": status.HTTP_400_BAD_REQUEST,
                    "data": None,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            user = authenticate(
                request=request,
                badge_number=badge_number,
                password=password,
            )
            print(user)
            if user is None:
                return Response(
                    {
                        "details": "Invalid badge number or password.",
                        "status": status.HTTP_400_BAD_REQUEST,
                        "data": None,
                    },
                    status=status.HTTP_400_BAD_REQUEST,
                )

            if not user.is_active:
                return Response(
                    {
                        "details": "This account is disabled.",
                        "status": status.HTTP_403_FORBIDDEN,
                        "data": None,
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            refresh = RefreshToken.for_user(user)
            return Response(
                {
                    "details": "Login successful.",
                    "status": status.HTTP_200_OK,
                    "data": {
                        "access": str(refresh.access_token),
                        "refresh": str(refresh),
                        "user": WhoAmISerializer(user).data,
                    },
                },
                status=status.HTTP_200_OK,
            )
        except Exception:
            logger.exception("login failed for badge=%s", badge_number)
            return Response(
                {
                    "details": "Unable to complete login.",
                    "status": status.HTTP_500_INTERNAL_SERVER_ERROR,
                    "data": None,
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )
    

class LogoutView(APIView):
    """
    Blacklist the supplied refresh token.

    200 OK           — token blacklisted, user logged out
    400 Bad Request  — refresh field missing
    401 Unauthorized — invalid / expired / already-blacklisted token
    500 Server Error — unexpected failure
    """
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        refresh_token = request.data.get("refresh")

        if not refresh_token:
            return Response(
                {
                    "details": "refresh is required.",
                    "status": status.HTTP_400_BAD_REQUEST,
                    "data": None,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            RefreshToken(refresh_token).blacklist()
            return Response(
                {
                    "details": "Logged out successfully.",
                    "status": status.HTTP_200_OK,
                    "data": None,
                },
                status=status.HTTP_200_OK,
            )
        except TokenError:
            return Response(
                {
                    "details": "Invalid or expired refresh token.",
                    "status": status.HTTP_401_UNAUTHORIZED,
                    "data": None,
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )
        except Exception:
            logger.exception("logout failed")
            return Response(
                {
                    "details": "Unable to complete logout.",
                    "status": status.HTTP_500_INTERNAL_SERVER_ERROR,
                    "data": None,
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )