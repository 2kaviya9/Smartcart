from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ('Profile', {'fields': ('name', 'role', 'phone_number', 'profile_image')}),
    )
    list_display = UserAdmin.list_display + ('name', 'role', 'phone_number')
