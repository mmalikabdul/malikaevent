from django.conf import settings

from .izin import punya_peran
from .models import Keanggotaan


def organisasi(request):
    data = {
        "NAMA_APLIKASI": settings.NAMA_APLIKASI,
        "MODE_DEMO": getattr(settings, "MODE_DEMO", False),
        "DAFTAR_TERBUKA": settings.DAFTAR_TERBUKA,
        "MENU_MODUL": settings.MENU_MODUL,
    }
    if getattr(request, "user", None) is not None and request.user.is_authenticated:
        data.update(
            org=getattr(request, "org", None),
            keanggotaan=getattr(request, "keanggotaan", None),
            daftar_org=Keanggotaan.objects.filter(pengguna=request.user, organisasi__aktif=True)
            .select_related("organisasi")
            .order_by("organisasi__nama"),
            bisa_ubah=punya_peran(request, "anggota"),
            bisa_kelola=punya_peran(request, "admin"),
        )
    return data
