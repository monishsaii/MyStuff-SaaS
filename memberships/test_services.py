from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from accounts.models import User
from memberships.models import Membership
from memberships.services import (
    accept_invitation,
    change_role,
    create_organization,
    decline_invitation,
    remove_member,
)
from organizations.models import Organization


def make_user(username):
    return User.objects.create_user(
        username=username,
        email=f"{username}@example.com",
        password="pass-1234",
        first_name=username,
        last_name="test",
    )


class MembershipServiceTests(TestCase):
    def setUp(self):
        self.owner = make_user("owner")
        self.admin = make_user("admin")
        self.manager = make_user("manager")
        self.member = make_user("member")
        self.invitee = make_user("invitee")

        self.org = create_organization("Acme", self.owner)
        self.owner_m = Membership.objects.get(user=self.owner, organization=self.org)
        self.admin_m = self._add(self.admin, "ADMIN")
        self.manager_m = self._add(self.manager, "MANAGER")
        self.member_m = self._add(self.member, "MEMBER")
        self.invite = self._add(self.invitee, "MEMBER", status="INVITED")

    def _add(self, user, role, status="ACTIVE"):
        return Membership.objects.create(
            user=user,
            organization=self.org,
            role=role,
            status=status,
            joined_at=timezone.now() if status == "ACTIVE" else None,
        )

    # create_organization
    def test_create_organization_makes_creator_active_owner(self):
        self.assertEqual(self.owner_m.role, Membership.Role.OWNER)
        self.assertEqual(self.owner_m.status, Membership.Status.ACTIVE)
        self.assertIsNotNone(self.owner_m.joined_at)

    # accept / decline
    def test_accept_invitation_activates_and_sets_joined_at(self):
        result = accept_invitation(self.invite, self.invitee)
        self.assertTrue(result["success"])
        self.invite.refresh_from_db()
        self.assertEqual(self.invite.status, Membership.Status.ACTIVE)
        self.assertIsNotNone(self.invite.joined_at)

    def test_accept_invitation_preserves_original_joined_at(self):
        original = timezone.now() - timedelta(days=30)
        self.invite.joined_at = original
        self.invite.save()
        accept_invitation(self.invite, self.invitee)
        self.invite.refresh_from_db()
        self.assertEqual(self.invite.joined_at, original)

    def test_cannot_accept_someone_elses_invitation(self):
        result = accept_invitation(self.invite, self.member)
        self.assertFalse(result["success"])
        self.assertEqual(result["code"], "not_found")

    def test_cannot_accept_non_pending_invitation(self):
        result = accept_invitation(self.member_m, self.member)
        self.assertFalse(result["success"])
        self.assertEqual(result["code"], "conflict")

    def test_decline_invitation_marks_removed(self):
        result = decline_invitation(self.invite, self.invitee)
        self.assertTrue(result["success"])
        self.invite.refresh_from_db()
        self.assertEqual(self.invite.status, Membership.Status.REMOVED)

    # change_role
    def test_owner_can_promote_member_to_admin(self):
        result = change_role(self.member_m, self.owner, "ADMIN")
        self.assertTrue(result["success"])
        self.member_m.refresh_from_db()
        self.assertEqual(self.member_m.role, Membership.Role.ADMIN)

    def test_admin_can_promote_member_to_manager(self):
        self.assertTrue(change_role(self.member_m, self.admin, "MANAGER")["success"])

    def test_admin_cannot_promote_to_admin(self):
        result = change_role(self.member_m, self.admin, "ADMIN")
        self.assertEqual(result["code"], "forbidden")

    def test_admin_cannot_demote_owner(self):
        result = change_role(self.owner_m, self.admin, "MEMBER")
        self.assertEqual(result["code"], "forbidden")

    def test_manager_cannot_change_roles(self):
        result = change_role(self.member_m, self.manager, "MANAGER")
        self.assertEqual(result["code"], "forbidden")

    def test_last_owner_cannot_be_demoted(self):
        result = change_role(self.owner_m, self.owner, "ADMIN")
        self.assertEqual(result["code"], "conflict")
        self.owner_m.refresh_from_db()
        self.assertEqual(self.owner_m.role, Membership.Role.OWNER)

    def test_owner_can_step_down_when_another_owner_exists(self):
        change_role(self.admin_m, self.owner, "OWNER")
        self.assertTrue(change_role(self.owner_m, self.owner, "ADMIN")["success"])

    def test_change_role_rejects_invalid_role(self):
        self.assertEqual(change_role(self.member_m, self.owner, "CEO")["code"], "invalid_role")

    # remove_member
    def test_admin_can_remove_member(self):
        self.assertTrue(remove_member(self.member_m, self.admin)["success"])
        self.member_m.refresh_from_db()
        self.assertEqual(self.member_m.status, Membership.Status.REMOVED)

    def test_admin_cannot_remove_owner(self):
        self.assertEqual(remove_member(self.owner_m, self.admin)["code"], "forbidden")

    def test_member_cannot_remove_others(self):
        self.assertEqual(remove_member(self.manager_m, self.member)["code"], "forbidden")

    def test_member_can_leave(self):
        self.assertTrue(remove_member(self.member_m, self.member)["success"])

    def test_last_owner_cannot_leave(self):
        self.assertEqual(remove_member(self.owner_m, self.owner)["code"], "conflict")

    def test_admin_can_revoke_pending_invitation(self):
        self.assertTrue(remove_member(self.invite, self.admin)["success"])

    def test_removing_already_removed_member_conflicts(self):
        remove_member(self.member_m, self.admin)
        self.assertEqual(remove_member(self.member_m, self.admin)["code"], "conflict")
