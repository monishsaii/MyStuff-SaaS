from rest_framework import serializers

from accounts.models import User
from accounts.serializers import UserSerializer
from memberships.models import Membership


class MembershipSerializer(serializers.ModelSerializer):
    user = UserSerializer(read_only=True)
    invited_by = serializers.SlugRelatedField(slug_field="username", read_only=True)

    class Meta:
        model = Membership
        fields = ["id", "user", "role", "status", "joined_at", "invited_by"]
        read_only_fields = fields


class InviteSerializer(serializers.Serializer):
    username = serializers.CharField(required=False, help_text="Username of the user to invite.")
    email = serializers.EmailField(required=False, help_text="Or: email of the user to invite.")
    role = serializers.ChoiceField(choices=Membership.Role.choices)

    def validate(self, attrs):
        username = attrs.get("username", "").strip().lower()
        email = attrs.get("email", "").strip()
        if bool(username) == bool(email):
            raise serializers.ValidationError("Provide exactly one of 'username' or 'email'.")

        user = (
            User.objects.filter(username=username).first()
            if username
            else User.objects.filter(email__iexact=email).first()
        )
        if user is None:
            raise serializers.ValidationError("No user found with that username or email.")
        attrs["user"] = user
        return attrs


class RoleUpdateSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=Membership.Role.choices)


class InvitationSerializer(serializers.ModelSerializer):
    organization_id = serializers.IntegerField(source="organization.id", read_only=True)
    organization_name = serializers.CharField(source="organization.name", read_only=True)
    invited_by = serializers.SlugRelatedField(slug_field="username", read_only=True)

    class Meta:
        model = Membership
        fields = ["id", "organization_id", "organization_name", "role", "status", "invited_by"]
        read_only_fields = fields
