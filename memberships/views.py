from django.shortcuts import get_object_or_404
from drf_spectacular.types import OpenApiTypes
from drf_spectacular.utils import OpenApiParameter, extend_schema
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from memberships import services
from memberships.models import Membership
from memberships.permissions import OrganizationPermission
from memberships.responses import service_error_response
from memberships.serializers import (
    InvitationSerializer,
    InviteSerializer,
    MembershipSerializer,
    RoleUpdateSerializer,
)


@extend_schema(tags=["Members"])
class MemberListView(APIView):
    permission_classes = [IsAuthenticated, OrganizationPermission]
    required_actions = {"GET": "view_members", "POST": "invite_member"}

    @extend_schema(
        summary="List members of an organization",
        parameters=[
            OpenApiParameter(
                "status",
                OpenApiTypes.STR,
                enum=Membership.Status.values,
                description="Filter by status. Default: INVITED and ACTIVE.",
            )
        ],
        responses=MembershipSerializer(many=True),
    )
    def get(self, request, organization_id):
        qs = Membership.objects.filter(organization=request.organization).select_related(
            "user", "invited_by"
        ).order_by("id")
        status_filter = request.query_params.get("status")
        if status_filter:
            qs = qs.filter(status=status_filter.upper())
        else:
            qs = qs.exclude(status=Membership.Status.REMOVED)
        return Response(MembershipSerializer(qs, many=True).data)

    @extend_schema(
        summary="Invite a user (OWNER, ADMIN)",
        description="ADMINs may only invite MANAGERs and MEMBERs. Removed members can be re-invited.",
        request=InviteSerializer,
        responses={201: MembershipSerializer},
    )
    def post(self, request, organization_id):
        serializer = InviteSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = services.invite_member(
            serializer.validated_data["user"],
            request.organization,
            request.user,
            serializer.validated_data["role"],
        )
        if not result["success"]:
            return service_error_response(result)
        return Response(MembershipSerializer(result["membership"]).data, status=status.HTTP_201_CREATED)


@extend_schema(tags=["Members"])
class MemberDetailView(APIView):
    permission_classes = [IsAuthenticated, OrganizationPermission]
    required_actions = {
        "GET": "view_members",
        "PATCH": "manage_members",
        # Any member may call DELETE (to leave); the service enforces who can remove whom.
        "DELETE": "view_members",
    }

    def _get_membership(self, request, membership_id):
        return get_object_or_404(
            Membership.objects.select_related("user", "invited_by", "organization"),
            pk=membership_id,
            organization=request.organization,
        )

    @extend_schema(summary="Get a membership", responses=MembershipSerializer)
    def get(self, request, organization_id, membership_id):
        return Response(MembershipSerializer(self._get_membership(request, membership_id)).data)

    @extend_schema(
        summary="Change a member's role (OWNER, ADMIN)",
        description="ADMINs can only manage MANAGERs/MEMBERs. The last active OWNER cannot be demoted.",
        request=RoleUpdateSerializer,
        responses=MembershipSerializer,
    )
    def patch(self, request, organization_id, membership_id):
        serializer = RoleUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        result = services.change_role(
            self._get_membership(request, membership_id),
            request.user,
            serializer.validated_data["role"],
        )
        if not result["success"]:
            return service_error_response(result)
        return Response(MembershipSerializer(result["membership"]).data)

    @extend_schema(
        summary="Remove a member, revoke an invite, or leave",
        description=(
            "Use your own membership id to leave the organization. "
            "OWNER/ADMIN can remove others following the role hierarchy. "
            "The last active OWNER cannot be removed."
        ),
        responses={204: None},
    )
    def delete(self, request, organization_id, membership_id):
        result = services.remove_member(self._get_membership(request, membership_id), request.user)
        if not result["success"]:
            return service_error_response(result)
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(tags=["Invitations"])
class InvitationListView(APIView):
    @extend_schema(summary="My pending invitations", responses=InvitationSerializer(many=True))
    def get(self, request):
        qs = Membership.objects.filter(
            user=request.user, status=Membership.Status.INVITED
        ).select_related("organization", "invited_by")
        return Response(InvitationSerializer(qs, many=True).data)


def _respond_to_invitation(request, invitation_id, service):
    membership = get_object_or_404(
        Membership.objects.select_related("organization", "invited_by"),
        pk=invitation_id,
        user=request.user,
    )
    result = service(membership, request.user)
    if not result["success"]:
        return service_error_response(result)
    return Response(InvitationSerializer(result["membership"]).data)


@extend_schema(tags=["Invitations"])
class AcceptInvitationView(APIView):
    @extend_schema(summary="Accept an invitation", request=None, responses=InvitationSerializer)
    def post(self, request, invitation_id):
        return _respond_to_invitation(request, invitation_id, services.accept_invitation)


@extend_schema(tags=["Invitations"])
class DeclineInvitationView(APIView):
    @extend_schema(summary="Decline an invitation", request=None, responses=InvitationSerializer)
    def post(self, request, invitation_id):
        return _respond_to_invitation(request, invitation_id, services.decline_invitation)
