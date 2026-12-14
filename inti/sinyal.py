from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from .audit import catat


@receiver(user_logged_in)
def _masuk(sender, request, user, **kwargs):
    catat(request, "masuk", pengguna=user, organisasi=None, ringkasan="Masuk berhasil")


@receiver(user_logged_out)
def _keluar(sender, request, user, **kwargs):
    if user is not None:
        catat(request, "keluar", pengguna=user, organisasi=None, ringkasan="Keluar")


@receiver(user_login_failed)
def _gagal(sender, credentials, request=None, **kwargs):
    email = str(credentials.get("username") or credentials.get("email") or "")[:120]
    catat(request, "masuk_gagal", organisasi=None, ringkasan=f"Gagal masuk: {email}")
