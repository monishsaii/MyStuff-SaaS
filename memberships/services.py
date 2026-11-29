from django.db import IntegrityError, transaction
from django.utils import timezone

from memberships.models import Membership
from organizations.models import Organization


Role = Membership.Role
Status = Membership.Status

# Which roles may perform each action inside an organization.
# Any action not listed here is denied.
ROLE_PERMISSIONS = {
    "view_organization": {Role.OWNER, Role.ADMIN, Role.MANAGER, Role.MEMBER},
    "update_organization": {Role.OWNER, Role.ADMIN},
    "delete_organization": {Role.OWNER},
    "view_members": {Role.OWNER, Role.ADMIN, Role.MANAGER, Role.MEMBER},
    "invite_member": {Role.OWNER, Role.ADMIN},
    "manage_members": {Role.OWNER, Role.ADMIN},
    "view_project": {Role.OWNER, Role.ADMIN, Role.MANAGER, Role.MEMBER},
    "create_project": {Role.OWNER, Role.ADMIN, Role.MANAGER},
    "update_project": {Role.OWNER, Role.ADMIN, Role.MANAGER},
    "delete_project": {Role.OWNER, Role.ADMIN},
}

# Roles an actor may assign to / manage in others.
MANAGEABLE_ROLES = {
    Role.OWNER: {Role.OWNER, Role.ADMIN, Role.MANAGER, Role.MEMBER},
    Role.ADMIN: {Role.MANAGER, Role.MEMBER},
}


def _fail(code, message):
    return {"success": False, "code": code, "message": message}


def get_active_membership(user, organization):
    membership = Membership.objects.filter(
        user=user,
        organization=organization,
        status=Membership.Status.ACTIVE
    ).first()

    return membership

def has_permission(user, organization, action):
    membership = get_active_membership(user, organization)
    if not membership:
        return False

    return membership.role in ROLE_PERMISSIONS.get(action, set())


def can_manage_role(actor_role, role):
    return role in MANAGEABLE_ROLES.get(actor_role, set())


def _is_last_active_owner(membership):
    if membership.role != Role.OWNER or membership.status != Status.ACTIVE:
        return False
    owners = (
        Membership.objects.select_for_update()
        .filter(organization=membership.organization, role=Role.OWNER, status=Status.ACTIVE)
    )
    return owners.count() <= 1


def invite_member(user, organization, invited_by, role):
    action = "invite_member"
    if role not in Membership.Role.values:
        return _fail("invalid_role", "Role does not exist.")

    if not has_permission(invited_by, organization, action):
        return _fail("forbidden", "Inadequate permission to invite.")

    inviter = get_active_membership(invited_by, organization)

    if not can_manage_role(inviter.role, role):
        return _fail("forbidden", "Inadequate permissions.")

    try:
        with transaction.atomic():
            membership = Membership.objects.select_for_update().filter(
                user=user,
                organization=organization
            ).first()

            if not membership:
                membership = Membership.objects.create(
                    user = user,
                    organization = organization,
                    invited_by = invited_by,
                    role = role
                )

            elif membership.status == Membership.Status.REMOVED:
                membership.status = Membership.Status.INVITED
                membership.role = role
                membership.invited_by = invited_by
                membership.save()
            else:
                return _fail("conflict", "User is already invited or is an active member.")
    except IntegrityError:
        # A concurrent request created the membership first.
        return _fail("conflict", "User is already invited or is an active member.")

    return {
        "success": True,
        "message": "Invitation created successfully.",
        "membership": membership
    }


def accept_invitation(membership, user):
    if membership.user_id != user.id:
        return _fail("not_found", "Invitation not found.")
    if membership.status != Status.INVITED:
        return _fail("conflict", "This invitation is no longer pending.")

    membership.status = Status.ACTIVE
    # Keep the original join date if the user is re-joining.
    if membership.joined_at is None:
        membership.joined_at = timezone.now()
    membership.save(update_fields=["status", "joined_at"])
    return {"success": True, "message": "Invitation accepted.", "membership": membership}


def decline_invitation(membership, user):
    if membership.user_id != user.id:
        return _fail("not_found", "Invitation not found.")
    if membership.status != Status.INVITED:
        return _fail("conflict", "This invitation is no longer pending.")

    membership.status = Status.REMOVED
    membership.save(update_fields=["status"])
    return {"success": True, "message": "Invitation declined.", "membership": membership}


def change_role(target, actor, new_role):
    if new_role not in Role.values:
        return _fail("invalid_role", "Role does not exist.")

    organization = target.organization
    if not has_permission(actor, organization, "manage_members"):
        return _fail("forbidden", "Inadequate permission to manage members.")
    if target.status == Status.REMOVED:
        return _fail("conflict", "Cannot change the role of a removed member.")

    actor_membership = get_active_membership(actor, organization)
    if not (can_manage_role(actor_membership.role, target.role)
            and can_manage_role(actor_membership.role, new_role)):
        return _fail("forbidden", "Inadequate permissions.")

    with transaction.atomic():
        if new_role != Role.OWNER and _is_last_active_owner(target):
            return _fail("conflict", "An organization must keep at least one active owner.")
        target.role = new_role
        target.save(update_fields=["role"])

    return {"success": True, "message": "Role updated.", "membership": target}


def remove_member(target, actor):
    organization = target.organization
    if target.status == Status.REMOVED:
        return _fail("conflict", "Member is already removed.")

    is_self = target.user_id == actor.id
    if not is_self:
        if not has_permission(actor, organization, "manage_members"):
            return _fail("forbidden", "Inadequate permission to manage members.")
        actor_membership = get_active_membership(actor, organization)
        if not can_manage_role(actor_membership.role, target.role):
            return _fail("forbidden", "Inadequate permissions.")

    with transaction.atomic():
        if _is_last_active_owner(target):
            return _fail("conflict", "An organization must keep at least one active owner.")
        target.status = Status.REMOVED
        target.save(update_fields=["status"])

    message = "You left the organization." if is_self else "Member removed."
    return {"success": True, "message": message, "membership": target}


@transaction.atomic
def create_organization(name, user):
    organization = Organization.objects.create(name=name)
    Membership.objects.create(
        user=user,
        organization=organization,
        role=Role.OWNER,
        status=Status.ACTIVE,
        joined_at=timezone.now(),
    )
    return organization


@transaction.atomic
def delete_organization(organization):
    # Memberships use PROTECT, so they must be removed explicitly first.
    organization.projects.all().delete()
    Membership.objects.filter(organization=organization).delete()
    organization.delete()
