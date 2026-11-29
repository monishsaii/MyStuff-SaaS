from django.http import Http404
from rest_framework.permissions import BasePermission

from memberships.services import get_active_membership, has_permission
from organizations.models import Organization


class OrganizationPermission(BasePermission):
    """Authorizes requests to `/organizations/<organization_id>/...` routes.

    Views declare `required_actions = {"GET": "view_project", ...}`.

    - Non-members get **404** so other tenants cannot discover the organization.
    - Members whose role lacks the action get **403**.

    On success the organization and the caller's membership are cached on the
    request as `request.organization` and `request.membership`.
    """

    message = "Your role in this organization does not allow this action."

    def has_permission(self, request, view):
        org_id = view.kwargs.get("organization_id")
        organization = Organization.objects.filter(pk=org_id).first()
        membership = get_active_membership(request.user, organization) if organization else None
        if membership is None:
            raise Http404("Organization not found.")

        request.organization = organization
        request.membership = membership

        action = view.required_actions.get(request.method)
        if action is None:
            return False
        return has_permission(request.user, organization, action)
