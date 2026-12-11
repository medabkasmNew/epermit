from rest_framework import serializers

from .models import User


class WhoAmISerializer(serializers.ModelSerializer):
    level = serializers.IntegerField(read_only=True)

    class Meta:
        model = User
        fields = ("badge_number", "first_name", "last_name", "role", "level")
        read_only_fields = fields