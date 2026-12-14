from django.urls import path

from . import views

app_name = "acara"

urlpatterns = [
    # Situs publik MalikaEvent
    path("", views.beranda_publik, name="beranda_publik"),
    path("acara/<slug:slug>/", views.acara_detail_publik, name="acara_detail"),
    path("tiket/<str:kode>/", views.tiket_publik, name="tiket_publik"),
    path("tiket/<str:kode>/gabung/", views.tiket_gabung, name="tiket_gabung"),
    path("tiket/<str:kode>/qr.svg", views.tiket_qr_svg, name="tiket_qr"),
    path("cek-tiket/", views.cek_tiket_publik, name="cek_tiket"),
    path("robots.txt", views.robots_txt, name="robots_txt"),
    path("sitemap.xml", views.sitemap_xml, name="sitemap_xml"),

    # Panel Admin Panitia (multi-tenant, peran, audit log)
    path("panel/acara/", views.acara_daftar, name="acara_daftar"),
    path("panel/acara/tambah/", views.acara_tambah, name="acara_tambah"),
    path("panel/acara/<int:pk>/ubah/", views.acara_ubah, name="acara_ubah"),
    path("panel/acara/<int:pk>/hapus/", views.acara_hapus, name="acara_hapus"),
    path("panel/peserta/", views.peserta_daftar, name="peserta_daftar"),
    path("panel/peserta/<int:pk>/", views.peserta_rinci, name="peserta_rinci"),
    path("panel/peserta/<int:pk>/hadir/", views.peserta_tandai_hadir, name="peserta_hadir"),
    path("panel/peserta/ekspor/", views.peserta_ekspor, name="peserta_ekspor"),
    path("panel/checkin/", views.checkin_meja, name="checkin_meja"),
]
