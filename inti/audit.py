"""Pencatatan log audit. Pakai catat(...) di setiap view yang mengubah data."""
from decimal import Decimal

from django.conf import settings
from django.db import models

from .models import LogAudit


def ip_dari(request):
    if request is None:
        return None
    if settings.TRUST_PROXY:
        xff = request.META.get("HTTP_X_FORWARDED_FOR", "")
        if xff:
            return xff.split(",")[-1].strip() or None   # alamat yang ditambahkan Nginx kita sendiri
    return request.META.get("REMOTE_ADDR") or None


def _nilai(v):
    if v is None or isinstance(v, (str, int, float, bool)):
        return v
    if isinstance(v, Decimal):
        return str(v)
    if isinstance(v, models.Model):
        return str(v.pk)
    return str(v)


def potret(obj, kolom=None):
    """Nilai kolom objek (untuk dibandingkan sebelum/sesudah). Kolom teknis dilewati."""
    lewati = {"id", "organisasi", "dibuat", "diubah", "password"}
    hasil = {}
    for f in obj._meta.concrete_fields:
        if f.name in lewati or (kolom and f.name not in kolom):
            continue
        hasil[f.name] = _nilai(getattr(obj, f.attname))
    return hasil


def selisih(lama, baru):
    return {k: [lama.get(k), baru.get(k)] for k in sorted(set(lama) | set(baru)) if lama.get(k) != baru.get(k)}


def catat(request, aksi, objek=None, ringkasan="", perubahan=None, organisasi=None, pengguna=None):
    if pengguna is None and request is not None and request.user.is_authenticated:
        pengguna = request.user
    if organisasi is None and request is not None:
        organisasi = getattr(request, "org", None)
    return LogAudit.objects.create(
        organisasi=organisasi,
        pengguna=pengguna,
        pengguna_email=(pengguna.email if pengguna else "")[:254],
        aksi=aksi[:40],
        objek_jenis=(objek._meta.label if objek is not None else "")[:60],
        objek_id=(str(objek.pk) if objek is not None else "")[:40],
        ringkasan=(ringkasan or (str(objek) if objek is not None else ""))[:255],
        perubahan=perubahan or {},
        ip=ip_dari(request),
    )
