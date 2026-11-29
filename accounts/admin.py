from django.contrib import admin

from accounts.models import User


@admin.register(User)
class UserAdmin(admin.ModelAdmin):
    list_display = ["username", "email", "first_name", "last_name", "is_staff", "is_active", "created_at"]
    search_fields = ["username", "email", "first_name", "last_name"]
    list_filter = ["is_staff", "is_active"]
    exclude = ["password"]
    readonly_fields = ["last_login", "created_at"]
