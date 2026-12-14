from django.contrib import admin

from .models import Acara, Peserta, UlasanAcara

for _m in (Acara, Peserta, UlasanAcara):
    admin.site.register(_m)
