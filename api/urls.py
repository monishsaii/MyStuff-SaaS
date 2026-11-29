from django.urls import path

from accounts import views as account_views
from memberships import views as membership_views
from organizations import views as organization_views
from projects import views as project_views

org = "organizations/<int:organization_id>"

urlpatterns = [
    # Auth
    path("auth/register/", account_views.RegisterView.as_view(), name="auth-register"),
    path("auth/login/", account_views.LoginView.as_view(), name="auth-login"),
    path("auth/logout/", account_views.LogoutView.as_view(), name="auth-logout"),
    path("auth/me/", account_views.MeView.as_view(), name="auth-me"),

    # Organizations
    path("organizations/", organization_views.OrganizationListCreateView.as_view(), name="organization-list"),
    path(f"{org}/", organization_views.OrganizationDetailView.as_view(), name="organization-detail"),

    # Members
    path(f"{org}/members/", membership_views.MemberListView.as_view(), name="member-list"),
    path(f"{org}/members/<int:membership_id>/", membership_views.MemberDetailView.as_view(), name="member-detail"),

    # Invitations (for the invited user)
    path("invitations/", membership_views.InvitationListView.as_view(), name="invitation-list"),
    path("invitations/<int:invitation_id>/accept/", membership_views.AcceptInvitationView.as_view(), name="invitation-accept"),
    path("invitations/<int:invitation_id>/decline/", membership_views.DeclineInvitationView.as_view(), name="invitation-decline"),

    # Projects
    path(f"{org}/projects/", project_views.ProjectListCreateView.as_view(), name="project-list"),
    path(f"{org}/projects/<int:project_id>/", project_views.ProjectDetailView.as_view(), name="project-detail"),
]
