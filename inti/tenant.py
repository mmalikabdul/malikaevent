"""Pemisahan data antar organisasi (multi-tenant, satu database, kolom organisasi).

Aturan untuk setiap modul produk:
1. Model data bisnis mewarisi TenantModel.
2. Query SELALU lewat Model.objects.untuk(request.org) — jangan Model.objects.all()/get() langsung.
3. Ambil satu objek dengan ambil_atau_404(Model, request, pk=...), sehingga id milik organisasi lain = 404.
4. organisasi diisi dari request.org di view, tidak pernah dari input formulir.
Uji isolasi ada di contoh/tests.py; salin pola ujinya untuk setiap modul baru.
"""
from django.db import models
from django.http import Http404


class TenantQuerySet(models.QuerySet):
    def untuk(self, organisasi):
        if organisasi is None:
            return self.none()
        return self.filter(organisasi=organisasi)


class TenantModel(models.Model):
    organisasi = models.ForeignKey("inti.Organisasi", on_delete=models.CASCADE, related_name="+", editable=False)
    dibuat = models.DateTimeField(auto_now_add=True)
    diubah = models.DateTimeField(auto_now=True)

    objects = TenantQuerySet.as_manager()

    class Meta:
        abstract = True

    def save(self, *args, **kwargs):
        if not self.organisasi_id:
            raise ValueError(f"{type(self).__name__} wajib punya organisasi (isi dari request.org).")
        super().save(*args, **kwargs)


def ambil_atau_404(model, request, **filter_):
    try:
        return model.objects.untuk(request.org).get(**filter_)
    except (model.DoesNotExist, ValueError):
        raise Http404
