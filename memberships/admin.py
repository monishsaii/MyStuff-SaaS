from django.contrib import admin

from memberships.models import Membership


@admin.register(Membership)
class MembershipAdmin(admin.ModelAdmin):
    list_display = ["user", "organization", "role", "status", "joined_at", "invited_by"]
    list_filter = ["role", "status", "organization"]
    search_fields = ["user__username", "user__email", "organization__name"]
