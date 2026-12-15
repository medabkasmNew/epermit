import logging
from collections.abc import Mapping

from rest_framework import status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

logger = logging.getLogger(__name__)


class RefreshView(APIView):
    """
    Exchange a refresh token for a new access token.

    200 OK           — success, returns new access + refresh
    400 Bad Request  — non-object body, missing refresh field, or refresh not a string
    401 Unauthorized — invalid / expired / blacklisted refresh token
    500 Server Error — unexpected failure
    """
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        body = request.data
        if not isinstance(body, Mapping):
            return Response(
                {
                    "details": "Request body must be a JSON object.",
                    "status": status.HTTP_400_BAD_REQUEST,
                    "data": None,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        refresh_token = body.get("refresh")

        if not refresh_token:
            return Response(
                {
                    "details": "refresh is required.",
                    "status": status.HTTP_400_BAD_REQUEST,
                    "data": None,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not isinstance(refresh_token, str):
            return Response(
                {
                    "details": "refresh must be a string.",
                    "status": status.HTTP_400_BAD_REQUEST,
                    "data": None,
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            refresh = RefreshToken(refresh_token)
            return Response(
                {
                    "details": "Token refreshed.",
                    "status": status.HTTP_200_OK,
                    "data": {
                        "access": str(refresh.access_token),
                        "refresh": str(refresh),
                    },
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
            logger.exception("refresh failed")
            return Response(
                {
                    "details": "Unable to refresh token.",
                    "status": status.HTTP_500_INTERNAL_SERVER_ERROR,
                    "data": None,
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )