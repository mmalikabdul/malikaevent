from django.conf import settings

from .models import Keanggotaan

CSP = (
    "default-src 'self'; img-src 'self' data:; style-src 'self'; script-src 'self'; "
    "font-src 'self'; connect-src 'self'; form-action 'self'; frame-ancestors 'none'; "
    "base-uri 'self'; object-src 'none'"
)


class HeaderKeamananMiddleware:
    """CSP ketat (tanpa skrip/gaya inline) + kebijakan izin browser."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        respons = self.get_response(request)
        if not request.path.startswith("/" + settings.ADMIN_PATH):   # admin Django memakai gaya inline
            respons.setdefault("Content-Security-Policy", CSP)
        respons.setdefault("Permissions-Policy", "camera=(), microphone=(), geolocation=(), payment=()")
        respons.setdefault("Cross-Origin-Opener-Policy", "same-origin")
        return respons


class OrganisasiMiddleware:
    """Menetapkan request.org (organisasi aktif) dan request.keanggotaan untuk pengguna yang masuk.

    Organisasi aktif disimpan di sesi; bila tidak valid lagi (dikeluarkan / organisasi nonaktif),
    otomatis pindah ke organisasi lain milik pengguna, atau None.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        request.org = None
        request.keanggotaan = None
        if request.user.is_authenticated:
            qs = Keanggotaan.objects.filter(pengguna=request.user, organisasi__aktif=True).select_related("organisasi")
            oid = request.session.get("org_id")
            k = qs.filter(organisasi_id=oid).first() if oid else None
            if k is None:
                k = qs.first()
                if k is not None:
                    request.session["org_id"] = k.organisasi_id
                elif oid:
                    request.session.pop("org_id", None)
            if k is not None:
                request.org = k.organisasi
                request.keanggotaan = k
        return self.get_response(request)
