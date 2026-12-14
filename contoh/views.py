from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Q
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from inti.audit import catat, potret, selisih
from inti.ekspor import respons_excel
from inti.izin import perlu_peran
from inti.tenant import ambil_atau_404

from .forms import FormKontak
from .models import Kontak


def _cari(request):
    qs = Kontak.objects.untuk(request.org)
    q = request.GET.get("q", "").strip()[:100]
    if q:
        qs = qs.filter(Q(nama__icontains=q) | Q(perusahaan__icontains=q) | Q(email__icontains=q) | Q(telepon__icontains=q))
    return qs, q


@perlu_peran("pembaca")
def daftar(request):
    qs, q = _cari(request)
    halaman = Paginator(qs, 20).get_page(request.GET.get("hal"))
    return render(request, "contoh/daftar.html", {"halaman": halaman, "q": q, "total": qs.count()})


@perlu_peran("pembaca")
def rinci(request, pk):
    return render(request, "contoh/rinci.html", {"x": ambil_atau_404(Kontak, request, pk=pk)})


@perlu_peran("anggota")
def tambah(request):
    form = FormKontak(request.POST or None)
    if request.method == "POST" and form.is_valid():
        x = form.save(commit=False)
        x.organisasi = request.org
        x.save()
        catat(request, "kontak_dibuat", x, perubahan=potret(x))
        messages.success(request, f"Kontak {x.nama} ditambahkan.")
        return redirect("contoh:rinci", pk=x.pk)
    return render(request, "contoh/form.html", {"form": form, "judul": "Tambah kontak"})


@perlu_peran("anggota")
def ubah(request, pk):
    x = ambil_atau_404(Kontak, request, pk=pk)
    lama = potret(x)
    form = FormKontak(request.POST or None, instance=x)
    if request.method == "POST" and form.is_valid():
        x = form.save()
        beda = selisih(lama, potret(x))
        if beda:
            catat(request, "kontak_diubah", x, perubahan=beda)
        messages.success(request, "Perubahan disimpan.")
        return redirect("contoh:rinci", pk=x.pk)
    return render(request, "contoh/form.html", {"form": form, "judul": f"Ubah {x.nama}", "x": x})


@perlu_peran("anggota")
@require_POST
def hapus(request, pk):
    x = ambil_atau_404(Kontak, request, pk=pk)
    catat(request, "kontak_dihapus", x, perubahan=potret(x))
    x.delete()
    messages.success(request, f"Kontak {x.nama} dihapus.")
    return redirect("contoh:daftar")


@perlu_peran("pembaca")
def ekspor(request):
    qs, q = _cari(request)
    catat(request, "kontak_diekspor", ringkasan=f"Ekspor {qs.count()} kontak" + (f" (cari: {q})" if q else ""))
    return respons_excel(
        "kontak",
        "Kontak",
        ["Nama", "Perusahaan", "Email", "Telepon", "Catatan", "Dibuat"],
        ([x.nama, x.perusahaan, x.email, x.telepon, x.catatan, timezone.localtime(x.dibuat).replace(tzinfo=None)] for x in qs.iterator()),
    )
