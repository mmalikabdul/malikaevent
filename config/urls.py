from django.conf import settings
from django.contrib import admin
from django.urls import include, path

admin.site.site_header = f"{settings.NAMA_APLIKASI} · operator platform"
admin.site.site_title = settings.NAMA_APLIKASI

urlpatterns = [
    path(settings.ADMIN_PATH, admin.site.urls),
    path("kontak/", include("contoh.urls")),
    path("", include("acara.urls")),
    path("", include("inti.urls")),
]
