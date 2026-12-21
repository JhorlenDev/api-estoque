from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Usuario


@admin.register(Usuario)
class UsuarioAdmin(UserAdmin):
    fieldsets = UserAdmin.fieldsets + (
        ("Estoque", {"fields": ("secretaria", "perfil")}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Estoque", {"fields": ("secretaria", "perfil")}),
    )
    list_display = [
        "username",
        "email",
        "first_name",
        "last_name",
        "secretaria",
        "perfil",
        "is_active",
    ]
    list_filter = UserAdmin.list_filter + ("secretaria", "perfil")
