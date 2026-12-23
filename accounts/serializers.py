from rest_framework import serializers
from django.contrib.auth import authenticate
from .models import User


class WhoAmISerializer(serializers.ModelSerializer):
    level = serializers.IntegerField(read_only=True)

    class Meta:
        model = User
        fields = ("badge_number", "first_name", "last_name", "role", "level")
        read_only_fields = fields


class LoginSerializer(serializers.Serializer):
    badge_number = serializers.CharField(max_length=4)
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        user = authenticate(
            request=self.context.get("request"),
            badge_number=attrs["badge_number"],
            password=attrs["password"],
        )
        if user is None:
            raise serializers.ValidationError("Invalid badge number or password.")
        if not user.is_active:
            raise serializers.ValidationError("This account is disabled.")
        attrs["user"] = user
        return attrs

class ProfileSerializer(serializers.ModelSerializer):
    role_display = serializers.CharField(source="get_role_display", read_only=True)
    level = serializers.IntegerField(read_only=True)
    permits_number = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (
            "badge_number",
            "first_name",
            "last_name",
            "role",
            "role_display",
            "level",
            "permits_number",
            "profile_pic",
        )
        read_only_fields = fields

    def get_permits_number(self, obj):
        # TODO: count permits once Permit model exists
        return 0