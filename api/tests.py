"""End-to-end API tests exercising the endpoints shown in the /docs demo."""
from django.urls import reverse
from django.utils import timezone
from rest_framework.authtoken.models import Token
from rest_framework.test import APITestCase

from accounts.models import User
from memberships.models import Membership
from organizations.models import Organization
from projects.models import Project


def make_user(username):
    return User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password="demo-pass-123",
        first_name=username.title(),
        last_name="Test",
    )


class AuthApiTests(APITestCase):
    def test_register_returns_token_and_user(self):
        res = self.client.post(reverse("auth-register"), {
            "username": "NewUser",
            "email": "new@example.com",
            "password": "a-strong-pass-123",
            "first_name": "New",
            "last_name": "User",
        })
        self.assertEqual(res.status_code, 201, res.data)
        self.assertIn("token", res.data)
        self.assertEqual(res.data["user"]["username"], "newuser")

    def test_register_rejects_weak_password_and_duplicates(self):
        make_user("taken")
        res = self.client.post(reverse("auth-register"), {
            "username": "taken",
            "email": "taken@example.com",
            "password": "123",
            "first_name": "T",
            "last_name": "T",
        })
        self.assertEqual(res.status_code, 400)
        self.assertIn("username", res.data)

    def test_login_me_logout(self):
        make_user("alice")
        res = self.client.post(reverse("auth-login"), {"username": "alice", "password": "demo-pass-123"})
        self.assertEqual(res.status_code, 200, res.data)
        token = res.data["token"]

        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token}")
        me = self.client.get(reverse("auth-me"))
        self.assertEqual(me.status_code, 200)
        self.assertEqual(me.data["username"], "alice")

        self.assertEqual(self.client.post(reverse("auth-logout")).status_code, 204)
        self.assertEqual(self.client.get(reverse("auth-me")).status_code, 401)

    def test_login_with_wrong_password_fails(self):
        make_user("alice")
        res = self.client.post(reverse("auth-login"), {"username": "alice", "password": "nope"})
        self.assertEqual(res.status_code, 400)

    def test_unauthenticated_requests_are_rejected(self):
        self.assertEqual(self.client.get(reverse("organization-list")).status_code, 401)

    def test_docs_and_schema_are_public(self):
        self.assertEqual(self.client.get(reverse("swagger-ui")).status_code, 200)
        self.assertEqual(self.client.get(reverse("schema")).status_code, 200)


class OrganizationApiTestBase(APITestCase):
    def setUp(self):
        self.alice = make_user("alice")    # OWNER
        self.bob = make_user("bob")        # ADMIN
        self.carol = make_user("carol")    # MANAGER
        self.dave = make_user("dave")      # MEMBER
        self.eve = make_user("eve")        # outsider
        self.frank = make_user("frank")    # not yet a member

        self.acme = Organization.objects.create(name="Acme")
        for user, role in [(self.alice, "OWNER"), (self.bob, "ADMIN"),
                           (self.carol, "MANAGER"), (self.dave, "MEMBER")]:
            Membership.objects.create(
                user=user, organization=self.acme, role=role,
                status="ACTIVE", joined_at=timezone.now(),
            )
        self.project = Project.objects.create(organization=self.acme, name="Website", created_by=self.alice)

    def login(self, user):
        token, _ = Token.objects.get_or_create(user=user)
        self.client.credentials(HTTP_AUTHORIZATION=f"Bearer {token.key}")

    def url(self, name, **kwargs):
        return reverse(name, kwargs={"organization_id": self.acme.id, **kwargs})


class OrganizationApiTests(OrganizationApiTestBase):
    def test_create_organization_makes_creator_owner(self):
        self.login(self.eve)
        res = self.client.post(reverse("organization-list"), {"name": "Globex"})
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["my_role"], "OWNER")
        self.assertTrue(Membership.objects.filter(
            user=self.eve, organization_id=res.data["id"], role="OWNER", status="ACTIVE"
        ).exists())

    def test_list_only_shows_my_organizations(self):
        Organization.objects.create(name="Other")
        self.login(self.dave)
        res = self.client.get(reverse("organization-list"))
        self.assertEqual([o["name"] for o in res.data], ["Acme"])
        self.assertEqual(res.data[0]["my_role"], "MEMBER")

    def test_outsider_gets_404_not_403(self):
        self.login(self.eve)
        self.assertEqual(self.client.get(self.url("organization-detail")).status_code, 404)
        self.assertEqual(self.client.get(self.url("project-list")).status_code, 404)
        self.assertEqual(self.client.get(self.url("member-list")).status_code, 404)

    def test_rename_permissions(self):
        self.login(self.carol)
        self.assertEqual(self.client.patch(self.url("organization-detail"), {"name": "X"}).status_code, 403)
        self.login(self.bob)
        res = self.client.patch(self.url("organization-detail"), {"name": "Acme Inc"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["name"], "Acme Inc")

    def test_only_owner_can_delete_organization(self):
        self.login(self.bob)
        self.assertEqual(self.client.delete(self.url("organization-detail")).status_code, 403)
        self.login(self.alice)
        self.assertEqual(self.client.delete(self.url("organization-detail")).status_code, 204)
        self.assertFalse(Organization.objects.filter(pk=self.acme.pk).exists())
        self.assertFalse(Project.objects.filter(pk=self.project.pk).exists())


class MemberAndInvitationApiTests(OrganizationApiTestBase):
    def test_full_invite_accept_flow(self):
        self.login(self.bob)
        res = self.client.post(self.url("member-list"), {"username": "frank", "role": "MEMBER"})
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["status"], "INVITED")

        self.login(self.frank)
        invites = self.client.get(reverse("invitation-list")).data
        self.assertEqual(len(invites), 1)
        self.assertEqual(invites[0]["organization_name"], "Acme")

        res = self.client.post(reverse("invitation-accept", kwargs={"invitation_id": invites[0]["id"]}))
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["status"], "ACTIVE")

        # Frank can now see the organization's projects.
        self.assertEqual(self.client.get(self.url("project-list")).status_code, 200)

    def test_invite_by_email(self):
        self.login(self.alice)
        res = self.client.post(self.url("member-list"), {"email": "frank@example.com", "role": "ADMIN"})
        self.assertEqual(res.status_code, 201, res.data)

    def test_manager_cannot_invite(self):
        self.login(self.carol)
        res = self.client.post(self.url("member-list"), {"username": "frank", "role": "MEMBER"})
        self.assertEqual(res.status_code, 403)

    def test_admin_cannot_invite_admin(self):
        self.login(self.bob)
        res = self.client.post(self.url("member-list"), {"username": "frank", "role": "ADMIN"})
        self.assertEqual(res.status_code, 403)

    def test_duplicate_invite_conflicts(self):
        self.login(self.alice)
        res = self.client.post(self.url("member-list"), {"username": "dave", "role": "MEMBER"})
        self.assertEqual(res.status_code, 409)

    def test_invite_unknown_user_is_400(self):
        self.login(self.alice)
        res = self.client.post(self.url("member-list"), {"username": "ghost", "role": "MEMBER"})
        self.assertEqual(res.status_code, 400)

    def test_change_role_and_remove(self):
        dave_m = Membership.objects.get(user=self.dave, organization=self.acme)
        self.login(self.bob)
        res = self.client.patch(self.url("member-detail", membership_id=dave_m.id), {"role": "MANAGER"})
        self.assertEqual(res.status_code, 200, res.data)
        self.assertEqual(res.data["role"], "MANAGER")

        res = self.client.delete(self.url("member-detail", membership_id=dave_m.id))
        self.assertEqual(res.status_code, 204)
        self.login(self.dave)
        self.assertEqual(self.client.get(self.url("organization-detail")).status_code, 404)

    def test_member_can_leave_but_last_owner_cannot(self):
        dave_m = Membership.objects.get(user=self.dave, organization=self.acme)
        alice_m = Membership.objects.get(user=self.alice, organization=self.acme)
        self.login(self.dave)
        self.assertEqual(self.client.delete(self.url("member-detail", membership_id=dave_m.id)).status_code, 204)
        self.login(self.alice)
        self.assertEqual(self.client.delete(self.url("member-detail", membership_id=alice_m.id)).status_code, 409)

    def test_cannot_touch_membership_of_another_org(self):
        globex = Organization.objects.create(name="Globex")
        eve_m = Membership.objects.create(user=self.eve, organization=globex, role="OWNER", status="ACTIVE")
        self.login(self.alice)
        res = self.client.delete(self.url("member-detail", membership_id=eve_m.id))
        self.assertEqual(res.status_code, 404)

    def test_cannot_accept_someone_elses_invitation(self):
        invite = Membership.objects.create(user=self.frank, organization=self.acme, role="MEMBER")
        self.login(self.eve)
        res = self.client.post(reverse("invitation-accept", kwargs={"invitation_id": invite.id}))
        self.assertEqual(res.status_code, 404)


class ProjectApiTests(OrganizationApiTestBase):
    def test_any_member_can_list_projects(self):
        self.login(self.dave)
        res = self.client.get(self.url("project-list"))
        self.assertEqual(res.status_code, 200)
        self.assertEqual([p["name"] for p in res.data], ["Website"])

    def test_member_cannot_create_project(self):
        self.login(self.dave)
        self.assertEqual(self.client.post(self.url("project-list"), {"name": "Nope"}).status_code, 403)

    def test_manager_can_create_and_edit_but_not_delete(self):
        self.login(self.carol)
        res = self.client.post(self.url("project-list"), {"name": "Mobile App", "description": "iOS"})
        self.assertEqual(res.status_code, 201, res.data)
        self.assertEqual(res.data["created_by"], "carol")
        detail = self.url("project-detail", project_id=res.data["id"])

        self.assertEqual(self.client.patch(detail, {"description": "iOS + Android"}).status_code, 200)
        self.assertEqual(self.client.delete(detail).status_code, 403)

        self.login(self.bob)
        self.assertEqual(self.client.delete(detail).status_code, 204)

    def test_duplicate_project_name_rejected(self):
        self.login(self.alice)
        res = self.client.post(self.url("project-list"), {"name": "website"})
        self.assertEqual(res.status_code, 400)

    def test_project_from_another_org_is_not_reachable(self):
        globex = Organization.objects.create(name="Globex")
        secret = Project.objects.create(organization=globex, name="Secret")
        self.login(self.alice)
        res = self.client.get(self.url("project-detail", project_id=secret.id))
        self.assertEqual(res.status_code, 404)
