from django.urls import path

from . import views

app_name = "contoh"

urlpatterns = [
    path("", views.daftar, name="daftar"),
    path("tambah/", views.tambah, name="tambah"),
    path("ekspor/", views.ekspor, name="ekspor"),
    path("<int:pk>/", views.rinci, name="rinci"),
    path("<int:pk>/ubah/", views.ubah, name="ubah"),
    path("<int:pk>/hapus/", views.hapus, name="hapus"),
]
