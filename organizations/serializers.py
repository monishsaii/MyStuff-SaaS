from rest_framework import serializers

from memberships.models import Membership
from organizations.models import Organization


class OrganizationSerializer(serializers.ModelSerializer):
    my_role = serializers.SerializerMethodField()
    member_count = serializers.SerializerMethodField()

    class Meta:
        model = Organization
        fields = ["id", "name", "created_at", "my_role", "member_count"]
        read_only_fields = ["id", "created_at", "my_role", "member_count"]

    def validate_name(self, value):
        value = value.strip()
        if not value:
            raise serializers.ValidationError("Name cannot be blank.")
        return value

    def get_my_role(self, organization) -> str | None:
        return self.context.get("roles", {}).get(organization.id)

    def get_member_count(self, organization) -> int:
        return Membership.objects.filter(
            organization=organization, status=Membership.Status.ACTIVE
        ).count()
