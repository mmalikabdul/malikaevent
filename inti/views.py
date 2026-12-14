from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.paginator import Paginator
from django.db import connection, transaction
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from .audit import catat
from .forms import FormDaftar, FormMasuk, FormOrganisasi, FormProfil, FormTerimaUndangan, FormUndangan, slug_unik
from .izin import perlu_peran
from .models import TINGKAT_PERAN, Keanggotaan, LogAudit, Organisasi, Pengguna, Undangan, hash_token


@require_GET
def sehat(request):
    """Cek kesehatan untuk rilis.sh / pemantauan: aplikasi hidup dan database bisa dibaca."""
    with connection.cursor() as c:
        c.execute("SELECT 1")
    return HttpResponse("ok", content_type="text/plain")


class Masuk(auth_views.LoginView):
    form_class = FormMasuk
    template_name = "inti/masuk.html"
    redirect_authenticated_user = True


def _buat_organisasi(request, pengguna, nama):
    org = Organisasi.objects.create(nama=nama, slug=slug_unik(nama))
    Keanggotaan.objects.create(organisasi=org, pengguna=pengguna, peran="pemilik")
    catat(request, "organisasi_dibuat", org, organisasi=org, pengguna=pengguna)
    return org


def daftar(request):
    if not settings.DAFTAR_TERBUKA:
        raise Http404
    if request.user.is_authenticated:
        return redirect("inti:beranda")
    form = FormDaftar(request.POST or None)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        with transaction.atomic():
            pengguna = Pengguna.objects.create_user(email=d["email"], password=d["password1"], nama=d["nama"])
            org = _buat_organisasi(request, pengguna, d["nama_organisasi"])
        login(request, pengguna, backend="django.contrib.auth.backends.ModelBackend")
        request.session["org_id"] = org.id
        messages.success(request, f"Selamat datang! Organisasi {org.nama} sudah siap.")
        return redirect("inti:beranda")
    return render(request, "inti/daftar.html", {"form": form})


@login_required
def beranda(request):
    if request.org is None:
        return redirect("inti:tanpa_org")
    from acara.models import Acara, Peserta

    k = request.keanggotaan
    semua_acara = list(Acara.objects.untuk(request.org))
    acara_buka = [a for a in semua_acara if a.status == "buka"]
    total_kuota = sum(a.kuota for a in acara_buka)
    peserta_qs = Peserta.objects.untuk(request.org).select_related("acara").exclude(status="batal")
    total_daftar = peserta_qs.count()
    total_hadir = peserta_qs.filter(status="hadir").count()
    daftar_buka = peserta_qs.filter(acara__status="buka").count()
    tingkat_hadir = round((total_hadir / total_daftar) * 100, 1) if total_daftar else 0

    ringkasan_acara = []
    for a in semua_acara[:6]:
        terdaftar = a.jumlah_terdaftar()
        hadir = a.jumlah_hadir()
        persen = min(100, round((terdaftar / a.kuota) * 100)) if a.kuota else 0
        ringkasan_acara.append({
            "obj": a,
            "terdaftar": terdaftar,
            "hadir": hadir,
            "persen": persen,
        })

    data = {
        "modul": settings.MENU_MODUL,
        "jumlah_anggota": Keanggotaan.objects.filter(organisasi=request.org).count(),
        "kpi": {
            "acara_buka": len(acara_buka),
            "total_acara": len(semua_acara),
            "total_daftar": total_daftar,
            "total_kuota": total_kuota,
            "total_hadir": total_hadir,
            "tingkat_hadir": tingkat_hadir,
            "sisa_kursi": max(0, total_kuota - daftar_buka),
        },
        "ringkasan_acara": ringkasan_acara,
        "peserta_terbaru": list(peserta_qs[:6]),
    }
    if k.minimal("admin"):
        data["aktivitas"] = LogAudit.objects.filter(organisasi=request.org)[:7]
    return render(request, "inti/beranda.html", data)


@login_required
def tanpa_org(request):
    if request.org is not None:
        return redirect("inti:beranda")
    return render(request, "inti/tanpa_org.html")


@login_required
def org_baru(request):
    form = FormOrganisasi(request.POST or None)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            org = _buat_organisasi(request, request.user, form.cleaned_data["nama"])
        request.session["org_id"] = org.id
        messages.success(request, f"Organisasi {org.nama} dibuat.")
        return redirect("inti:beranda")
    return render(request, "inti/org_baru.html", {"form": form})


@login_required
@require_POST
def pilih_org(request):
    k = Keanggotaan.objects.filter(
        pengguna=request.user, organisasi_id=request.POST.get("org_id") or 0, organisasi__aktif=True
    ).first()
    if k is None:
        raise Http404
    request.session["org_id"] = k.organisasi_id
    return redirect("inti:beranda")


@perlu_peran("admin")
def pengaturan_org(request):
    lama = request.org.nama
    form = FormOrganisasi(request.POST or None, instance=request.org)
    if request.method == "POST" and form.is_valid():
        org = form.save()
        if org.nama != lama:
            catat(request, "organisasi_diubah", org, perubahan={"nama": [lama, org.nama]})
        messages.success(request, "Pengaturan organisasi disimpan.")
        return redirect("inti:pengaturan_org")
    return render(request, "inti/pengaturan_org.html", {"form": form})


# ---------- Anggota dan undangan ----------

def _tautan_undangan(request, token):
    return request.build_absolute_uri(reverse("inti:undangan", args=[token]))


@perlu_peran("admin")
def anggota(request):
    form = FormUndangan(request.POST or None)
    tautan_baru = None
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"]
        if Keanggotaan.objects.filter(organisasi=request.org, pengguna__email__iexact=email).exists():
            form.add_error("email", "Orang ini sudah menjadi anggota.")
        else:
            u, token = Undangan.buat(request.org, email, form.cleaned_data["peran"], request.user)
            catat(request, "undangan_dibuat", u, ringkasan=f"Undang {email} sebagai {u.get_peran_display()}")
            tautan_baru = _tautan_undangan(request, token)
            form = FormUndangan()
    return render(
        request,
        "inti/anggota.html",
        {
            "form": form,
            "tautan_baru": tautan_baru,
            "daftar_anggota": _daftar_anggota(request),
            "undangan": Undangan.objects.filter(organisasi=request.org).aktif(),
            "pilihan_peran": [
                p for p in Keanggotaan._meta.get_field("peran").choices
                if p[0] != "pemilik" or request.keanggotaan.peran == "pemilik"
            ],
            "berlaku_hari": settings.UNDANGAN_BERLAKU_HARI,
        },
    )


def _daftar_anggota(request):
    saya = request.keanggotaan
    hasil = list(Keanggotaan.objects.filter(organisasi=request.org).select_related("pengguna"))
    for k in hasil:
        k.bisa_diatur = TINGKAT_PERAN[k.peran] <= TINGKAT_PERAN[saya.peran] and (
            k.peran != "pemilik" or saya.peran == "pemilik"
        )
    return hasil


def _jumlah_pemilik(org):
    return Keanggotaan.objects.filter(organisasi=org, peran="pemilik").count()


def _boleh_atur(request, target, peran_baru=None):
    """Admin boleh mengatur anggota/pembaca/admin lain; hanya pemilik yang boleh menyentuh pemilik.
    Pemilik terakhir tidak boleh diturunkan atau dikeluarkan."""
    saya = request.keanggotaan
    if target.peran == "pemilik" or peran_baru == "pemilik":
        if saya.peran != "pemilik":
            raise PermissionDenied
    if TINGKAT_PERAN[target.peran] > TINGKAT_PERAN[saya.peran]:
        raise PermissionDenied
    if target.peran == "pemilik" and peran_baru != "pemilik" and _jumlah_pemilik(request.org) <= 1:
        return "Organisasi harus punya minimal satu pemilik."
    return None


@perlu_peran("admin")
@require_POST
def anggota_ubah_peran(request, pk):
    target = get_object_or_404(Keanggotaan, pk=pk, organisasi=request.org)
    peran_baru = request.POST.get("peran")
    if peran_baru not in TINGKAT_PERAN:
        raise Http404
    with transaction.atomic():
        target = Keanggotaan.objects.select_for_update().get(pk=target.pk)
        galat = _boleh_atur(request, target, peran_baru)
        if galat:
            messages.error(request, galat)
        elif peran_baru != target.peran:
            lama = target.peran
            target.peran = peran_baru
            target.save(update_fields=["peran"])
            catat(request, "peran_diubah", target, ringkasan=f"{target.pengguna.email}: {lama} → {peran_baru}",
                  perubahan={"peran": [lama, peran_baru]})
            messages.success(request, f"Peran {target.pengguna.nama} diubah.")
    return redirect("inti:anggota")


@perlu_peran("admin")
@require_POST
def anggota_keluarkan(request, pk):
    target = get_object_or_404(Keanggotaan, pk=pk, organisasi=request.org)
    with transaction.atomic():
        target = Keanggotaan.objects.select_for_update().get(pk=target.pk)
        galat = _boleh_atur(request, target)
        if galat:
            messages.error(request, galat)
        else:
            email = target.pengguna.email
            catat(request, "anggota_dikeluarkan", target, ringkasan=f"Keluarkan {email}")
            target.delete()
            messages.success(request, f"{email} dikeluarkan dari organisasi.")
    if target.pengguna_id == request.user.id:
        return redirect("inti:beranda")
    return redirect("inti:anggota")


@perlu_peran("admin")
@require_POST
def undangan_batal(request, pk):
    u = get_object_or_404(Undangan, pk=pk, organisasi=request.org)
    if u.masih_berlaku:
        u.dibatalkan = True
        u.save(update_fields=["dibatalkan"])
        catat(request, "undangan_dibatalkan", u, ringkasan=f"Batalkan undangan {u.email}")
        messages.success(request, f"Undangan untuk {u.email} dibatalkan.")
    return redirect("inti:anggota")


def undangan(request, token):
    u = Undangan.objects.filter(token_hash=hash_token(token)).select_related("organisasi").first()
    if u is None or not u.masih_berlaku or not u.organisasi.aktif:
        return render(request, "inti/undangan_tidak_berlaku.html", status=410)
    konteks = {"undangan": u}

    if request.user.is_authenticated:
        if request.user.email.lower() != u.email:
            konteks["email_lain"] = True
            return render(request, "inti/undangan.html", konteks, status=403)
        if request.method == "POST":
            _terima(request, u, request.user)
            return redirect("inti:beranda")
        return render(request, "inti/undangan.html", konteks)

    if Pengguna.objects.filter(email__iexact=u.email).exists():
        konteks["perlu_masuk"] = True
        konteks["tautan_masuk"] = f"{reverse('inti:masuk')}?next={request.path}"
        return render(request, "inti/undangan.html", konteks)

    form = FormTerimaUndangan(request.POST or None, email=u.email)
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            pengguna = Pengguna.objects.create_user(
                email=u.email, password=form.cleaned_data["password1"], nama=form.cleaned_data["nama"]
            )
            _terima(request, u, pengguna)
        login(request, pengguna, backend="django.contrib.auth.backends.ModelBackend")
        request.session["org_id"] = u.organisasi_id
        return redirect("inti:beranda")
    konteks["form"] = form
    return render(request, "inti/undangan.html", konteks)


def _terima(request, u, pengguna):
    with transaction.atomic():
        u = Undangan.objects.select_for_update().get(pk=u.pk)
        if not u.masih_berlaku:
            raise Http404
        Keanggotaan.objects.get_or_create(organisasi=u.organisasi, pengguna=pengguna, defaults={"peran": u.peran})
        u.dipakai_pada = timezone.now()
        u.dipakai_oleh = pengguna
        u.save(update_fields=["dipakai_pada", "dipakai_oleh"])
        catat(request, "undangan_diterima", u, organisasi=u.organisasi, pengguna=pengguna,
              ringkasan=f"{pengguna.email} bergabung sebagai {u.get_peran_display()}")
    request.session["org_id"] = u.organisasi_id
    messages.success(request, f"Anda sekarang anggota {u.organisasi.nama}.")


# ---------- Log audit dan profil ----------

@perlu_peran("admin")
def log_audit(request):
    qs = LogAudit.objects.filter(organisasi=request.org)
    aksi = request.GET.get("aksi", "")
    if aksi:
        qs = qs.filter(aksi=aksi)
    halaman = Paginator(qs, 50).get_page(request.GET.get("hal"))
    daftar_aksi = (
        LogAudit.objects.filter(organisasi=request.org).order_by("aksi").values_list("aksi", flat=True).distinct()
    )
    return render(request, "inti/log_audit.html", {"halaman": halaman, "aksi": aksi, "daftar_aksi": daftar_aksi})


@login_required
def profil(request):
    lama = request.user.nama
    form = FormProfil(request.POST or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        if lama != request.user.nama:
            catat(request, "profil_diubah", request.user, organisasi=None, perubahan={"nama": [lama, request.user.nama]})
        messages.success(request, "Profil disimpan.")
        return redirect("inti:profil")
    return render(request, "inti/profil.html", {"form": form})


class GantiSandi(auth_views.PasswordChangeView):
    template_name = "inti/ganti_sandi.html"

    def get_success_url(self):
        return reverse("inti:profil")

    def form_valid(self, form):
        respons = super().form_valid(form)
        catat(self.request, "sandi_diganti", self.request.user, organisasi=None, ringkasan="Kata sandi diganti")
        messages.success(self.request, "Kata sandi diganti.")
        return respons
