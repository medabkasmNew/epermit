import logging

from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

logger = logging.getLogger(__name__)


class HealthView(APIView):
    """
    Liveness probe.

    200 OK — server is alive.
    """
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        return Response(
            {
                "details": "Server is alive.",
                "status": status.HTTP_200_OK,
                "data": None,
            },
            status=status.HTTP_200_OK,
        )


class WhoAmIView(APIView):
    """
    Return the authenticated user's identity and access level.

    200 OK           — success
    401 Unauthorized — missing / invalid credentials
    500 Server Error — unexpected failure
    """
    permission_classes = [IsAuthenticated]

    def get(self, request):
        user = request.user
        if not user or not user.is_authenticated:
            return Response(
                {
                    "details": "Authentication credentials were not provided.",
                    "status": status.HTTP_401_UNAUTHORIZED,
                    "data": None,
                },
                status=status.HTTP_401_UNAUTHORIZED,
            )

        try:
            return Response(
                {
                    "details": "User information retrieved successfully.",
                    "status": status.HTTP_200_OK,
                    "data": {
                        "badge_number": user.badge_number,
                        "first_name": user.first_name,
                        "last_name": user.last_name,
                        "role": user.role,
                        "level": user.level,
                    },
                },
                status=status.HTTP_200_OK,
            )
        except Exception:
            logger.exception("whoami failed for user_id=%s", user.id)
            return Response(
                {
                    "details": "Unable to retrieve user information.",
                    "status": status.HTTP_500_INTERNAL_SERVER_ERROR,
                    "data": None,
                },
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )