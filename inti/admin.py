"""Admin bawaan Django: hanya untuk operator platform (superuser), melihat semua organisasi."""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from .models import Keanggotaan, LogAudit, Organisasi, Pengguna, Undangan


@admin.register(Pengguna)
class PenggunaAdmin(UserAdmin):
    ordering = ["email"]
    list_display = ["email", "nama", "is_active", "is_superuser", "date_joined"]
    search_fields = ["email", "nama"]
    fieldsets = [
        (None, {"fields": ["email", "password"]}),
        ("Profil", {"fields": ["nama"]}),
        ("Hak akses", {"fields": ["is_active", "is_staff", "is_superuser"]}),
        ("Waktu", {"fields": ["last_login", "date_joined"]}),
    ]
    add_fieldsets = [(None, {"classes": ["wide"], "fields": ["email", "nama", "password1", "password2"]})]
    filter_horizontal = []
    list_filter = ["is_active", "is_superuser"]


class KeanggotaanInline(admin.TabularInline):
    model = Keanggotaan
    extra = 0
    raw_id_fields = ["pengguna"]


@admin.register(Organisasi)
class OrganisasiAdmin(admin.ModelAdmin):
    list_display = ["nama", "slug", "aktif", "dibuat"]
    list_filter = ["aktif"]
    search_fields = ["nama", "slug"]
    inlines = [KeanggotaanInline]


@admin.register(Undangan)
class UndanganAdmin(admin.ModelAdmin):
    list_display = ["email", "organisasi", "peran", "dibuat", "kedaluwarsa", "dipakai_pada", "dibatalkan"]
    exclude = ["token_hash"]
    readonly_fields = ["dipakai_pada", "dipakai_oleh"]


@admin.register(LogAudit)
class LogAuditAdmin(admin.ModelAdmin):
    list_display = ["waktu", "organisasi", "pengguna_email", "aksi", "ringkasan", "ip"]
    list_filter = ["aksi"]
    search_fields = ["pengguna_email", "ringkasan"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
