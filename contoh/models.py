"""Modul contoh. Untuk modul produk baru: salin folder contoh/, ganti model & kolom, pertahankan polanya."""
from django.db import models

from inti.tenant import TenantModel


class Kontak(TenantModel):
    nama = models.CharField("nama", max_length=150)
    perusahaan = models.CharField("perusahaan", max_length=150, blank=True)
    email = models.EmailField("email", blank=True)
    telepon = models.CharField("telepon", max_length=30, blank=True)
    catatan = models.TextField("catatan", blank=True)

    class Meta:
        verbose_name = "kontak"
        verbose_name_plural = "kontak"
        ordering = ["nama", "id"]
        indexes = [models.Index(fields=["organisasi", "nama"], name="kontak_org_nama")]

    def __str__(self):
        return self.nama
