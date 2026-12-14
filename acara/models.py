import secrets
import string

from django.db import models
from django.utils import timezone
from django.utils.text import slugify

from inti.tenant import TenantModel


def _kode_tiket_baru():
    kar = string.ascii_uppercase + string.digits
    acak = "".join(secrets.choice(kar) for _ in range(6))
    return f"MEV-{timezone.localdate().year}-{acak}"


class Acara(TenantModel):
    KATEGORI = [
        ("Workshop", "Workshop"),
        ("Seminar", "Seminar"),
        ("Pelatihan", "Pelatihan"),
        ("Konferensi", "Konferensi"),
    ]
    MODE = [
        ("offline", "Tatap Muka (Offline)"),
        ("online", "Daring (Online)"),
        ("hybrid", "Hybrid (Offline & Online)"),
    ]
    STATUS = [
        ("draf", "Draf"),
        ("buka", "Pendaftaran Dibuka"),
        ("tutup", "Pendaftaran Ditutup"),
        ("selesai", "Selesai"),
    ]

    judul = models.CharField("Judul acara", max_length=160)
    slug = models.SlugField("Slug URL", max_length=180, blank=True)
    kategori = models.CharField("Kategori", max_length=40, choices=KATEGORI, default="Workshop")
    ringkasan = models.CharField("Ringkasan singkat", max_length=240)
    deskripsi = models.TextField("Deskripsi lengkap (paragraf dipisah baris kosong)")
    tanggal_mulai = models.DateField("Tanggal acara")
    waktu_mulai = models.CharField("Jam mulai", max_length=20, default="09:00 WIB")
    waktu_selesai = models.CharField("Jam selesai", max_length=20, default="15:00 WIB")
    mode = models.CharField("Format pelaksanaan", max_length=20, choices=MODE, default="hybrid")
    lokasi = models.CharField("Lokasi / platform", max_length=140)
    alamat = models.CharField("Alamat / keterangan akses", max_length=240, blank=True)
    tautan_online = models.URLField(
        "Tautan Zoom / ruang online (opsional)",
        max_length=300,
        blank=True,
        help_text="Dipakai untuk tombol 'Masuk Ruang Zoom & Check-in' di E-Ticket (mode Daring/Hybrid).",
    )
    kuota = models.PositiveIntegerField("Kuota peserta", default=60)
    harga = models.PositiveIntegerField("Biaya tiket (Rp, 0 = Gratis)", default=0)
    status = models.CharField("Status", max_length=15, choices=STATUS, default="buka")
    pembicara = models.TextField(
        "Pembicara (satu per baris, format: Nama | Jabatan / Instansi)",
        blank=True,
    )
    agenda = models.TextField(
        "Susunan acara (satu per baris, format: Jam | Judul sesi)",
        blank=True,
    )

    class Meta:
        ordering = ["tanggal_mulai", "-id"]
        verbose_name = "Acara"
        verbose_name_plural = "Acara"
        constraints = [models.UniqueConstraint(fields=["organisasi", "slug"], name="unik_slug_acara_org")]

    def __str__(self):
        return self.judul

    def save(self, *args, **kwargs):
        if not self.slug:
            dasar = slugify(self.judul)[:160] or "acara"
            calon, n = dasar, 2
            while Acara.objects.filter(organisasi=self.organisasi, slug=calon).exclude(pk=self.pk).exists():
                calon, n = f"{dasar[:150]}-{n}", n + 1
            self.slug = calon
        super().save(*args, **kwargs)

    def jumlah_terdaftar(self):
        return self.peserta.exclude(status="batal").count()

    def jumlah_hadir(self):
        return self.peserta.filter(status="hadir").count()

    def sisa_kuota(self):
        return max(0, self.kuota - self.jumlah_terdaftar())

    def bisa_daftar(self):
        return self.status == "buka" and self.sisa_kuota() > 0

    def label_harga(self):
        if not self.harga:
            return "Gratis"
        return f"Rp {self.harga:,.0f}".replace(",", ".")

    def paragraf_deskripsi(self):
        return [p.strip() for p in (self.deskripsi or "").split("\n\n") if p.strip()]

    def daftar_pembicara(self):
        hasil = []
        for baris in (self.pembicara or "").splitlines():
            t = baris.strip()
            if not t:
                continue
            bag = [b.strip() for b in t.split("|", 1)]
            hasil.append({"nama": bag[0], "peran": bag[1] if len(bag) > 1 else ""})
        return hasil

    def daftar_agenda(self):
        hasil = []
        for baris in (self.agenda or "").splitlines():
            t = baris.strip()
            if not t:
                continue
            bag = [b.strip() for b in t.split("|", 1)]
            hasil.append({"jam": bag[0], "sesi": bag[1] if len(bag) > 1 else bag[0]})
        return hasil

    def ringkasan_rating(self):
        agg = self.ulasan.aggregate(rata=models.Avg("rating"), jumlah=models.Count("id"))
        if not agg["jumlah"]:
            return {"rata": None, "jumlah": 0}
        return {"rata": round(float(agg["rata"]), 1), "jumlah": agg["jumlah"]}


class Peserta(TenantModel):
    STATUS = [
        ("terdaftar", "Terdaftar"),
        ("hadir", "Sudah Check-in"),
        ("batal", "Dibatalkan"),
    ]

    acara = models.ForeignKey(Acara, on_delete=models.CASCADE, related_name="peserta")
    kode_tiket = models.CharField("Kode tiket", max_length=32, blank=True)
    nama = models.CharField("Nama lengkap", max_length=120)
    email = models.EmailField("Email")
    whatsapp = models.CharField("WhatsApp", max_length=30, blank=True)
    instansi = models.CharField("Perusahaan / instansi", max_length=140, blank=True)
    jabatan = models.CharField("Peran / jabatan", max_length=100, blank=True)
    status = models.CharField("Status kehadiran", max_length=15, choices=STATUS, default="terdaftar")
    checkin_pada = models.DateTimeField("Waktu check-in", null=True, blank=True)
    checkin_oleh = models.CharField("Petugas check-in", max_length=120, blank=True)
    catatan = models.TextField("Catatan panitia", blank=True)

    class Meta:
        ordering = ["-dibuat", "-id"]
        verbose_name = "Peserta"
        verbose_name_plural = "Peserta"
        constraints = [
            models.UniqueConstraint(fields=["organisasi", "kode_tiket"], name="unik_kode_tiket_org"),
        ]

    def __str__(self):
        return f"{self.kode_tiket} · {self.nama}"

    def save(self, *args, **kwargs):
        if not self.kode_tiket:
            calon = _kode_tiket_baru()
            while Peserta.objects.filter(organisasi=self.organisasi, kode_tiket=calon).exists():
                calon = _kode_tiket_baru()
            self.kode_tiket = calon
        super().save(*args, **kwargs)


class UlasanAcara(TenantModel):
    NILAI = [(5, "5 — Sangat Bermanfaat"), (4, "4 — Baik"), (3, "3 — Cukup"), (2, "2 — Kurang"), (1, "1 — Perlu Perbaikan")]

    acara = models.ForeignKey(Acara, on_delete=models.CASCADE, related_name="ulasan")
    peserta = models.OneToOneField(Peserta, on_delete=models.SET_NULL, null=True, blank=True, related_name="ulasan")
    nama = models.CharField("Nama peserta", max_length=120)
    instansi = models.CharField("Instansi", max_length=140, blank=True)
    rating = models.PositiveSmallIntegerField("Rating", choices=NILAI, default=5)
    komentar = models.TextField("Ulasan singkat", blank=True)

    class Meta:
        ordering = ["-dibuat", "-id"]
        verbose_name = "Ulasan acara"
        verbose_name_plural = "Ulasan acara"

    def __str__(self):
        return f"{self.rating}/5 · {self.nama}"

    def daftar_bintang(self):
        return range(self.rating)
