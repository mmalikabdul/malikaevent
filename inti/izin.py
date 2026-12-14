"""Pemeriksaan peran: pembaca < anggota < admin < pemilik."""
from functools import wraps

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect

from .models import TINGKAT_PERAN


def punya_peran(request, minimal):
    k = getattr(request, "keanggotaan", None)
    return bool(k) and TINGKAT_PERAN[k.peran] >= TINGKAT_PERAN[minimal]


def perlu_peran(minimal):
    """Dekorator view: wajib masuk, wajib punya organisasi aktif, dan peran minimal tertentu."""
    if minimal not in TINGKAT_PERAN:
        raise ValueError(f"Peran tidak dikenal: {minimal}")

    def dekorator(view):
        @wraps(view)
        @login_required
        def dibungkus(request, *args, **kwargs):
            if request.org is None:
                return redirect("inti:tanpa_org")
            if not punya_peran(request, minimal):
                raise PermissionDenied
            return view(request, *args, **kwargs)

        return dibungkus

    return dekorator
