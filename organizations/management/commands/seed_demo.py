from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from rest_framework.authtoken.models import Token

from accounts.models import User
from memberships.models import Membership
from organizations.models import Organization
from projects.models import Project

DEMO_PASSWORD = "demo-pass-123"

USERS = [
    # username, first, last
    ("alice", "Alice", "Owner"),
    ("bob", "Bob", "Admin"),
    ("carol", "Carol", "Manager"),
    ("dave", "Dave", "Member"),
    ("eve", "Eve", "Outsider"),
    ("frank", "Frank", "Invitee"),
]

# organization -> list of (username, role, status, invited_by)
MEMBERSHIPS = {
    "Acme Corp": [
        ("alice", "OWNER", "ACTIVE", None),
        ("bob", "ADMIN", "ACTIVE", "alice"),
        ("carol", "MANAGER", "ACTIVE", "alice"),
        ("dave", "MEMBER", "ACTIVE", "bob"),
        ("frank", "MEMBER", "INVITED", "bob"),
    ],
    "Globex": [
        ("eve", "OWNER", "ACTIVE", None),
    ],
}

PROJECTS = {
    "Acme Corp": [
        ("Website Redesign", "New marketing site for Q1.", "carol"),
        ("Mobile App", "iOS and Android client.", "alice"),
    ],
    "Globex": [
        ("Secret Plan", "Acme members must never see this.", "eve"),
    ],
}


class Command(BaseCommand):
    help = "Create demo users, organizations, memberships and projects for the /docs walkthrough."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Delete existing demo data before seeding.",
        )

    @transaction.atomic
    def handle(self, *args, **options):
        usernames = [u[0] for u in USERS]

        if options["reset"]:
            org_names = list(MEMBERSHIPS)
            Project.objects.filter(organization__name__in=org_names).delete()
            Membership.objects.filter(organization__name__in=org_names).delete()
            Membership.objects.filter(user__username__in=usernames).delete()
            Organization.objects.filter(name__in=org_names).delete()
            User.objects.filter(username__in=usernames).delete()
            self.stdout.write("Removed existing demo data.")

        users = {}
        for username, first, last in USERS:
            user = User.objects.filter(username=username).first()
            if user is None:
                user = User.objects.create_user(
                    username=username,
                    email=f"{username}@example.com",
                    password=DEMO_PASSWORD,
                    first_name=first,
                    last_name=last,
                )
            users[username] = user

        for org_name, members in MEMBERSHIPS.items():
            org, _ = Organization.objects.get_or_create(name=org_name)
            for username, role, status, inviter in members:
                Membership.objects.get_or_create(
                    user=users[username],
                    organization=org,
                    defaults={
                        "role": role,
                        "status": status,
                        "invited_by": users[inviter] if inviter else None,
                        "joined_at": timezone.now() if status == "ACTIVE" else None,
                    },
                )
            for name, description, creator in PROJECTS.get(org_name, []):
                Project.objects.get_or_create(
                    organization=org,
                    name=name,
                    defaults={"description": description, "created_by": users[creator]},
                )

        self.stdout.write(self.style.SUCCESS("\nDemo data ready. Password for every user: " + DEMO_PASSWORD))
        self.stdout.write("Organizations:")
        for org in Organization.objects.filter(name__in=MEMBERSHIPS).order_by("id"):
            self.stdout.write(f"  id={org.id:<4} {org.name}")

        self.stdout.write("\nTokens (paste into the Authorize dialog at /docs/):")
        for username, first, last in USERS:
            token, _ = Token.objects.get_or_create(user=users[username])
            self.stdout.write(f"  {username:<6} ({last:<8}) {token.key}")
