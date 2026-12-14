import io

import segno
from django.conf import settings
from django.contrib import messages
from django.core.cache import cache
from django.core.paginator import Paginator
from django.db.models import Avg, Count, Q
from django.http import Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from inti.audit import catat, potret, selisih
from inti.ekspor import respons_excel
from inti.izin import perlu_peran, punya_peran
from inti.models import Organisasi
from inti.tenant import ambil_atau_404

from .forms import FormAcara, FormDaftarPublik, FormStatusPeserta, FormUlasanPublik
from .models import Acara, Peserta, UlasanAcara


def _org_publik(request):
    if getattr(request, "org", None) is not None:
        return request.org
    return Organisasi.objects.filter(aktif=True).order_by("id").first()


def _konteks_publik(request, org, **ekstra):
    return {
        "org_publik": org,
        "nama_penyelenggara": org.nama if org else "MalikaEvent",
        "mode_demo": getattr(settings, "MODE_DEMO", False),
        "kanonik": request.build_absolute_uri(request.path),
        **ekstra,
    }


def _ip(request):
    return (request.META.get("REMOTE_ADDR") or "0.0.0.0")[:64]


# ==================================================================
# SITUS PUBLIK MALIKAEVENT (tanpa login)
# ==================================================================
def beranda_publik(request):
    org = _org_publik(request)
    kat = (request.GET.get("kategori") or "").strip()[:40]
    if org:
        semua = Acara.objects.untuk(org).exclude(status="draf")
        daftar = semua.filter(kategori=kat) if kat else semua
        contoh_tiket = list(Peserta.objects.untuk(org).exclude(status="batal").values_list("kode_tiket", flat=True)[:3])
        total_acara = semua.filter(status="buka").count()
        total_peserta = Peserta.objects.untuk(org).exclude(status="batal").count()
        ulasan_qs = UlasanAcara.objects.untuk(org).select_related("acara")
        agg_ulasan = ulasan_qs.aggregate(rata=Avg("rating"), jml=Count("id"))
        ulasan = list(ulasan_qs[:3])
        rating_rata = round(float(agg_ulasan["rata"]), 1) if agg_ulasan["jml"] else None
        rating_jml = agg_ulasan["jml"] or 0
    else:
        daftar, contoh_tiket, total_acara, total_peserta = [], [], 0, 0
        ulasan, rating_rata, rating_jml = [], None, 0

    kategori_opsi = [k for k, _ in Acara.KATEGORI]
    return render(
        request,
        "acara/publik/beranda.html",
        _konteks_publik(
            request,
            org,
            daftar=daftar,
            kat=kat,
            kategori_opsi=kategori_opsi,
            contoh_tiket=contoh_tiket,
            total_acara=total_acara,
            total_peserta=total_peserta,
            ulasan=ulasan,
            rating_rata=rating_rata,
            rating_jml=rating_jml,
            menu_aktif="beranda",
        ),
    )


def acara_detail_publik(request, slug):
    org = _org_publik(request)
    if org is None:
        raise Http404
    acara = get_object_or_404(Acara.objects.untuk(org).exclude(status="draf"), slug=slug)
    form = FormDaftarPublik(request.POST or None)

    if request.method == "POST":
        if not acara.bisa_daftar():
            form.add_error(None, "Maaf, pendaftaran untuk acara ini sudah ditutup atau kuota penuh.")
        elif form.is_valid():
            if (form.cleaned_data.get("situs") or "").strip():
                # Honeypot bot -> diam-diam redirect kembali tanpa menyimpan
                messages.success(request, "Pendaftaran diproses.")
                return redirect("acara:acara_detail", slug=acara.slug)
            kunci = f"ev_daftar:{_ip(request)}"
            hitung = cache.get(kunci, 0)
            if hitung >= 10:
                form.add_error(None, "Terlalu banyak pendaftaran dalam 1 jam terakhir. Silakan coba lagi nanti.")
            else:
                email = form.cleaned_data["email"]
                sudah = Peserta.objects.untuk(org).filter(acara=acara, email__iexact=email).exclude(status="batal").first()
                if sudah:
                    messages.info(request, "Email ini sudah terdaftar pada acara ini. Berikut E-Ticket Anda.")
                    return redirect("acara:tiket_publik", kode=sudah.kode_tiket)
                peserta = Peserta.objects.create(
                    organisasi=org,
                    acara=acara,
                    nama=form.cleaned_data["nama"],
                    email=email,
                    whatsapp=(form.cleaned_data.get("whatsapp") or "").strip(),
                    instansi=(form.cleaned_data.get("instansi") or "").strip(),
                    jabatan=(form.cleaned_data.get("jabatan") or "").strip(),
                )
                cache.set(kunci, hitung + 1, 3600)
                messages.success(request, f"Pendaftaran berhasil! Simpan E-Ticket Anda ({peserta.kode_tiket}).")
                return redirect("acara:tiket_publik", kode=peserta.kode_tiket)

    ulasan_acara = list(acara.ulasan.all()[:6])
    rating_info = acara.ringkasan_rating()
    return render(
        request,
        "acara/publik/acara_detail.html",
        _konteks_publik(
            request,
            org,
            acara=acara,
            form=form,
            ulasan_acara=ulasan_acara,
            rating_info=rating_info,
            menu_aktif="beranda",
        ),
    )


def tiket_publik(request, kode):
    org = _org_publik(request)
    if org is None:
        raise Http404
    peserta = get_object_or_404(
        Peserta.objects.untuk(org).select_related("acara"),
        kode_tiket__iexact=kode.strip(),
    )
    ulasan_ada = getattr(peserta, "ulasan", None)
    form_ulasan = None
    if peserta.status == "hadir" and ulasan_ada is None:
        form_ulasan = FormUlasanPublik(request.POST or None)
        if request.method == "POST" and form_ulasan.is_valid():
            UlasanAcara.objects.create(
                organisasi=org,
                acara=peserta.acara,
                peserta=peserta,
                nama=peserta.nama,
                instansi=peserta.instansi,
                rating=form_ulasan.cleaned_data["rating"],
                komentar=(form_ulasan.cleaned_data.get("komentar") or "").strip(),
            )
            messages.success(request, "Terima kasih! Penilaian Anda sudah tercatat.")
            return redirect("acara:tiket_publik", kode=peserta.kode_tiket)
    return render(
        request,
        "acara/publik/tiket.html",
        _konteks_publik(
            request,
            org,
            p=peserta,
            acara=peserta.acara,
            ulasan_ada=ulasan_ada,
            form_ulasan=form_ulasan,
            menu_aktif="cek_tiket",
        ),
    )


def tiket_qr_svg(request, kode):
    org = _org_publik(request)
    if org is None:
        raise Http404
    peserta = get_object_or_404(Peserta.objects.untuk(org), kode_tiket__iexact=kode.strip())
    qr = segno.make(peserta.kode_tiket, error="m")
    buf = io.BytesIO()
    qr.save(buf, kind="svg", scale=6, border=2, dark="#0f172a", light="#ffffff", xmldecl=False)
    return HttpResponse(buf.getvalue(), content_type="image/svg+xml; charset=utf-8")


def tiket_gabung(request, kode):
    """Tautan masuk ruang Zoom/online dari E-Ticket: otomatis mencatat peserta sebagai Hadir lalu redirect."""
    org = _org_publik(request)
    if org is None:
        raise Http404
    peserta = get_object_or_404(
        Peserta.objects.untuk(org).select_related("acara"),
        kode_tiket__iexact=kode.strip(),
    )
    acara = peserta.acara
    if peserta.status == "batal":
        messages.error(request, "Tiket ini berstatus dibatalkan dan tidak dapat digunakan untuk masuk acara.")
        return redirect("acara:tiket_publik", kode=peserta.kode_tiket)
    if acara.mode not in ("online", "hybrid") or not acara.tautan_online:
        messages.info(request, "Tautan ruang online belum tersedia untuk acara ini.")
        return redirect("acara:tiket_publik", kode=peserta.kode_tiket)
    if peserta.status != "hadir":
        peserta.status = "hadir"
        peserta.checkin_pada = timezone.now()
        peserta.checkin_oleh = "tautan-online"
        peserta.save(update_fields=["status", "checkin_pada", "checkin_oleh", "diubah"])
    return redirect(acara.tautan_online)


def cek_tiket_publik(request):
    org = _org_publik(request)
    q = (request.GET.get("q") or "").strip()[:80]
    hasil = []
    dicari = bool(q)
    contoh_tiket = list(Peserta.objects.untuk(org).exclude(status="batal").values_list("kode_tiket", flat=True)[:3]) if org else []
    if q and org:
        hasil = list(
            Peserta.objects.untuk(org)
            .select_related("acara")
            .filter(Q(kode_tiket__iexact=q) | Q(email__iexact=q))[:10]
        )
        if len(hasil) == 1 and hasil[0].kode_tiket.upper() == q.upper():
            return redirect("acara:tiket_publik", kode=hasil[0].kode_tiket)
    return render(
        request,
        "acara/publik/cek_tiket.html",
        _konteks_publik(
            request,
            org,
            q=q,
            hasil=hasil,
            dicari=dicari,
            contoh_tiket=contoh_tiket,
            menu_aktif="cek_tiket",
        ),
    )


def robots_txt(request):
    sitemap = request.build_absolute_uri(reverse("acara:sitemap_xml"))
    return HttpResponse(
        f"User-agent: *\nAllow: /\nDisallow: /panel/\nDisallow: /tiket/\nSitemap: {sitemap}\n",
        content_type="text/plain; charset=utf-8",
    )


def sitemap_xml(request):
    org = _org_publik(request)
    entri = [
        request.build_absolute_uri(reverse("acara:beranda_publik")),
        request.build_absolute_uri(reverse("acara:cek_tiket")),
    ]
    if org:
        for a in Acara.objects.untuk(org).exclude(status="draf").only("slug")[:500]:
            entri.append(request.build_absolute_uri(reverse("acara:acara_detail", args=[a.slug])))
    isi = "".join(f"<url><loc>{u}</loc></url>" for u in entri)
    xml = f'<?xml version="1.0" encoding="UTF-8"?><urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{isi}</urlset>'
    return HttpResponse(xml, content_type="application/xml; charset=utf-8")


# ==================================================================
# PANEL ADMIN PANITIA (multi-tenant, peran, audit log)
# ==================================================================
@perlu_peran("pembaca")
def acara_daftar(request):
    qs = Acara.objects.untuk(request.org)
    q = request.GET.get("q", "").strip()[:80]
    if q:
        qs = qs.filter(Q(judul__icontains=q) | Q(lokasi__icontains=q) | Q(kategori__icontains=q))
    return render(request, "acara/admin/acara_daftar.html", {"daftar": qs, "q": q})


@perlu_peran("anggota")
def acara_tambah(request):
    form = FormAcara(request.POST or None)
    if request.method == "POST" and form.is_valid():
        x = form.save(commit=False)
        x.organisasi = request.org
        x.save()
        catat(request, "acara_dibuat", x, perubahan=potret(x))
        messages.success(request, f"Acara '{x.judul}' ditambahkan.")
        return redirect("acara:acara_daftar")
    return render(
        request,
        "acara/admin/form_umum.html",
        {"form": form, "judul": "Buat acara baru", "kembali": reverse("acara:acara_daftar")},
    )


@perlu_peran("anggota")
def acara_ubah(request, pk):
    x = ambil_atau_404(Acara, request, pk=pk)
    lama = potret(x)
    form = FormAcara(request.POST or None, instance=x)
    if request.method == "POST" and form.is_valid():
        x = form.save()
        beda = selisih(lama, potret(x))
        if beda:
            catat(request, "acara_diubah", x, perubahan=beda)
        messages.success(request, f"Acara '{x.judul}' diperbarui.")
        return redirect("acara:acara_daftar")
    return render(
        request,
        "acara/admin/form_umum.html",
        {"form": form, "judul": f"Ubah acara · {x.judul}", "kembali": reverse("acara:acara_daftar")},
    )


@perlu_peran("anggota")
@require_POST
def acara_hapus(request, pk):
    x = ambil_atau_404(Acara, request, pk=pk)
    catat(request, "acara_dihapus", x, perubahan=potret(x))
    x.delete()
    messages.success(request, f"Acara '{x.judul}' dihapus.")
    return redirect("acara:acara_daftar")


@perlu_peran("pembaca")
def peserta_daftar(request):
    qs = Peserta.objects.untuk(request.org).select_related("acara")
    acara_id = request.GET.get("acara", "").strip()
    st = request.GET.get("status", "").strip()
    q = request.GET.get("q", "").strip()[:80]
    if acara_id.isdigit():
        qs = qs.filter(acara_id=int(acara_id))
    if st in ("terdaftar", "hadir", "batal"):
        qs = qs.filter(status=st)
    if q:
        qs = qs.filter(
            Q(kode_tiket__icontains=q)
            | Q(nama__icontains=q)
            | Q(email__icontains=q)
            | Q(instansi__icontains=q)
        )
    halaman = Paginator(qs, 20).get_page(request.GET.get("hal"))
    daftar_acara = Acara.objects.untuk(request.org).only("id", "judul")
    return render(
        request,
        "acara/admin/peserta_daftar.html",
        {
            "halaman": halaman,
            "daftar_acara": daftar_acara,
            "acara_id": acara_id,
            "st": st,
            "q": q,
            "total": qs.count(),
        },
    )


@perlu_peran("pembaca")
def peserta_rinci(request, pk):
    x = ambil_atau_404(Peserta, request, pk=pk)
    if request.method == "POST":
        if not punya_peran(request, "anggota"):
            messages.error(request, "Peran Anda hanya dapat melihat data peserta.")
            return redirect("acara:peserta_rinci", pk=pk)
        lama = potret(x)
        form = FormStatusPeserta(request.POST, instance=x)
        if form.is_valid():
            obj = form.save(commit=False)
            if obj.status == "hadir" and not obj.checkin_pada:
                obj.checkin_pada = timezone.now()
                obj.checkin_oleh = request.user.email
            obj.save()
            beda = selisih(lama, potret(obj))
            if beda:
                catat(request, "peserta_diperbarui", obj, perubahan=beda)
            messages.success(request, "Data kehadiran peserta diperbarui.")
            return redirect("acara:peserta_rinci", pk=pk)
    else:
        form = FormStatusPeserta(instance=x)
    return render(request, "acara/admin/peserta_rinci.html", {"x": x, "form": form})


@perlu_peran("anggota")
@require_POST
def peserta_tandai_hadir(request, pk):
    x = ambil_atau_404(Peserta, request, pk=pk)
    if x.status != "hadir":
        lama = potret(x)
        x.status = "hadir"
        x.checkin_pada = timezone.now()
        x.checkin_oleh = request.user.email
        x.save(update_fields=["status", "checkin_pada", "checkin_oleh", "diubah"])
        catat(request, "peserta_checkin", x, perubahan=selisih(lama, potret(x)))
        messages.success(request, f"Check-in berhasil: {x.nama} ({x.kode_tiket}).")
    else:
        messages.info(request, f"{x.nama} ({x.kode_tiket}) sudah check-in sebelumnya.")
    tujuan = request.POST.get("kembali") or reverse("acara:peserta_daftar")
    return redirect(tujuan)


@perlu_peran("pembaca")
def peserta_ekspor(request):
    qs = Peserta.objects.untuk(request.org).select_related("acara")
    acara_id = request.GET.get("acara", "").strip()
    if acara_id.isdigit():
        qs = qs.filter(acara_id=int(acara_id))
    catat(request, "peserta_diekspor", ringkasan=f"Ekspor {qs.count()} data peserta")
    return respons_excel(
        "daftar-peserta",
        "Peserta Acara",
        ["Kode Tiket", "Acara", "Nama", "Email", "WhatsApp", "Instansi", "Jabatan", "Status", "Waktu Check-in"],
        (
            [
                x.kode_tiket,
                x.acara.judul,
                x.nama,
                x.email,
                x.whatsapp,
                x.instansi,
                x.jabatan,
                x.get_status_display(),
                timezone.localtime(x.checkin_pada).replace(tzinfo=None) if x.checkin_pada else "",
            ]
            for x in qs.iterator()
        ),
    )


@perlu_peran("anggota")
def checkin_meja(request):
    kode = (request.GET.get("kode") or request.POST.get("kode") or "").strip().upper()[:32]
    ditemukan = None
    tidak_ada = False

    if kode:
        ditemukan = Peserta.objects.untuk(request.org).select_related("acara").filter(kode_tiket__iexact=kode).first()
        if ditemukan is None:
            tidak_ada = True
        elif request.method == "POST" and request.POST.get("aksi") == "konfirmasi":
            if ditemukan.status == "batal":
                messages.error(request, f"Tiket {ditemukan.kode_tiket} berstatus dibatalkan.")
            elif ditemukan.status == "hadir":
                messages.warning(request, f"{ditemukan.nama} sudah check-in pada {timezone.localtime(ditemukan.checkin_pada).strftime('%d %b %Y %H:%M')}.")
            else:
                lama = potret(ditemukan)
                ditemukan.status = "hadir"
                ditemukan.checkin_pada = timezone.now()
                ditemukan.checkin_oleh = request.user.email
                ditemukan.save(update_fields=["status", "checkin_pada", "checkin_oleh", "diubah"])
                catat(request, "peserta_checkin", ditemukan, perubahan=selisih(lama, potret(ditemukan)))
                messages.success(request, f"Check-in berhasil: {ditemukan.nama} ({ditemukan.kode_tiket}).")
                return redirect(f"{reverse('acara:checkin_meja')}?kode={ditemukan.kode_tiket}")

    terbaru = Peserta.objects.untuk(request.org).select_related("acara").filter(status="hadir").order_by("-checkin_pada")[:10]
    contoh = list(Peserta.objects.untuk(request.org).filter(status="terdaftar").values_list("kode_tiket", flat=True)[:3])
    return render(
        request,
        "acara/admin/checkin.html",
        {
            "kode": kode,
            "ditemukan": ditemukan,
            "tidak_ada": tidak_ada,
            "terbaru": terbaru,
            "contoh": contoh,
        },
    )
