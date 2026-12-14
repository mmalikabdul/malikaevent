from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = "inti"

urlpatterns = [
    path("panel/", views.beranda, name="beranda"),
    path("sehat/", views.sehat, name="sehat"),
    path("masuk/", views.Masuk.as_view(), name="masuk"),
    path("keluar/", auth_views.LogoutView.as_view(), name="keluar"),
    path("daftar/", views.daftar, name="daftar"),
    path("organisasi/baru/", views.org_baru, name="org_baru"),
    path("organisasi/pilih/", views.pilih_org, name="pilih_org"),
    path("organisasi/kosong/", views.tanpa_org, name="tanpa_org"),
    path("organisasi/pengaturan/", views.pengaturan_org, name="pengaturan_org"),
    path("anggota/", views.anggota, name="anggota"),
    path("anggota/<int:pk>/peran/", views.anggota_ubah_peran, name="anggota_ubah_peran"),
    path("anggota/<int:pk>/keluarkan/", views.anggota_keluarkan, name="anggota_keluarkan"),
    path("undangan/<int:pk>/batal/", views.undangan_batal, name="undangan_batal"),
    path("undangan/<str:token>/", views.undangan, name="undangan"),
    path("audit/", views.log_audit, name="log_audit"),
    path("profil/", views.profil, name="profil"),
    path("profil/sandi/", views.GantiSandi.as_view(), name="ganti_sandi"),
]
