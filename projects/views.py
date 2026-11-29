from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import generics
from rest_framework.permissions import IsAuthenticated

from memberships.permissions import OrganizationPermission
from projects.models import Project
from projects.serializers import ProjectSerializer


class OrganizationProjectMixin:
    """Scopes every query to the organization in the URL."""

    serializer_class = ProjectSerializer
    permission_classes = [IsAuthenticated, OrganizationPermission]

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return Project.objects.none()
        return Project.objects.filter(organization=self.request.organization).select_related(
            "created_by"
        )

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context["organization"] = getattr(self.request, "organization", None)
        return context


@extend_schema_view(
    get=extend_schema(summary="List projects (any member)"),
    post=extend_schema(summary="Create a project (OWNER, ADMIN, MANAGER)"),
)
@extend_schema(tags=["Projects"])
class ProjectListCreateView(OrganizationProjectMixin, generics.ListCreateAPIView):
    required_actions = {"GET": "view_project", "POST": "create_project"}

    def perform_create(self, serializer):
        serializer.save(organization=self.request.organization, created_by=self.request.user)


@extend_schema_view(
    get=extend_schema(summary="Get a project (any member)"),
    patch=extend_schema(summary="Update a project (OWNER, ADMIN, MANAGER)"),
    delete=extend_schema(summary="Delete a project (OWNER, ADMIN)"),
)
@extend_schema(tags=["Projects"])
class ProjectDetailView(OrganizationProjectMixin, generics.RetrieveUpdateDestroyAPIView):
    http_method_names = ["get", "patch", "delete", "head", "options"]
    lookup_url_kwarg = "project_id"
    required_actions = {
        "GET": "view_project",
        "HEAD": "view_project",
        "PATCH": "update_project",
        "DELETE": "delete_project",
    }
