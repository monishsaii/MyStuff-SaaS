from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from memberships import services
from memberships.models import Membership
from memberships.permissions import OrganizationPermission
from organizations.serializers import OrganizationSerializer


@extend_schema(tags=["Organizations"])
class OrganizationListCreateView(APIView):
    @extend_schema(
        summary="List organizations I'm an active member of",
        responses=OrganizationSerializer(many=True),
    )
    def get(self, request):
        memberships = Membership.objects.filter(
            user=request.user, status=Membership.Status.ACTIVE
        ).select_related("organization").order_by("organization__name")
        roles = {m.organization_id: m.role for m in memberships}
        organizations = [m.organization for m in memberships]
        return Response(
            OrganizationSerializer(organizations, many=True, context={"roles": roles}).data
        )

    @extend_schema(
        summary="Create an organization (you become its OWNER)",
        request=OrganizationSerializer,
        responses={201: OrganizationSerializer},
    )
    def post(self, request):
        serializer = OrganizationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        organization = services.create_organization(serializer.validated_data["name"], request.user)
        data = OrganizationSerializer(
            organization, context={"roles": {organization.id: Membership.Role.OWNER}}
        ).data
        return Response(data, status=status.HTTP_201_CREATED)


@extend_schema(tags=["Organizations"])
class OrganizationDetailView(APIView):
    permission_classes = [IsAuthenticated, OrganizationPermission]
    required_actions = {
        "GET": "view_organization",
        "PATCH": "update_organization",
        "DELETE": "delete_organization",
    }

    def _serialize(self, request, organization):
        return OrganizationSerializer(
            organization, context={"roles": {organization.id: request.membership.role}}
        ).data

    @extend_schema(summary="Get an organization (members only)", responses=OrganizationSerializer)
    def get(self, request, organization_id):
        return Response(self._serialize(request, request.organization))

    @extend_schema(
        summary="Rename an organization (OWNER, ADMIN)",
        request=OrganizationSerializer,
        responses=OrganizationSerializer,
    )
    def patch(self, request, organization_id):
        serializer = OrganizationSerializer(request.organization, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(self._serialize(request, request.organization))

    @extend_schema(
        summary="Delete an organization and all its data (OWNER only)",
        responses={204: None},
    )
    def delete(self, request, organization_id):
        services.delete_organization(request.organization)
        return Response(status=status.HTTP_204_NO_CONTENT)
