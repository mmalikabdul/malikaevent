from django.contrib import admin

from .models import Kontak


@admin.register(Kontak)
class KontakAdmin(admin.ModelAdmin):
    list_display = ["nama", "perusahaan", "email", "organisasi", "diubah"]
    list_filter = ["organisasi"]
    search_fields = ["nama", "perusahaan", "email"]
