"""Model inti untuk SaaS: pengguna, organisasi (tenant), keanggotaan + peran, undangan, log audit."""
import hashlib
import secrets
from datetime import timedelta

from django.conf import settings
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.db import models
from django.utils import timezone

PERAN = [
    ("pemilik", "Pemilik"),
    ("admin", "Admin"),
    ("anggota", "Anggota"),
    ("pembaca", "Pembaca"),
]
TINGKAT_PERAN = {"pembaca": 1, "anggota": 2, "admin": 3, "pemilik": 4}


class PenggunaManager(BaseUserManager):
    use_in_migrations = True

    def _buat(self, email, password, **extra):
        if not email:
            raise ValueError("Email wajib diisi.")
        user = self.model(email=self.normalize_email(email).lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_user(self, email, password=None, **extra):
        extra.setdefault("is_staff", False)
        extra.setdefault("is_superuser", False)
        return self._buat(email, password, **extra)

    def create_superuser(self, email, password=None, **extra):
        extra.update(is_staff=True, is_superuser=True)
        return self._buat(email, password, **extra)


class Pengguna(AbstractUser):
    """Masuk dengan email. Satu pengguna bisa menjadi anggota beberapa organisasi."""

    username = None
    first_name = None
    last_name = None
    email = models.EmailField("email", unique=True)
    nama = models.CharField("nama", max_length=150)

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["nama"]
    objects = PenggunaManager()

    class Meta:
        verbose_name = "pengguna"
        verbose_name_plural = "pengguna"

    def __str__(self):
        return f"{self.nama} <{self.email}>"

    def get_full_name(self):
        return self.nama

    def get_short_name(self):
        return self.nama.split(" ")[0] if self.nama else self.email


class Organisasi(models.Model):
    """Tenant. Semua data bisnis wajib menempel ke satu organisasi (lihat inti.tenant.TenantModel)."""

    nama = models.CharField("nama organisasi", max_length=150)
    slug = models.SlugField(unique=True, max_length=60)
    aktif = models.BooleanField(default=True)
    dibuat = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "organisasi"
        verbose_name_plural = "organisasi"
        ordering = ["nama"]

    def __str__(self):
        return self.nama


class Keanggotaan(models.Model):
    organisasi = models.ForeignKey(Organisasi, on_delete=models.CASCADE, related_name="keanggotaan")
    pengguna = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="keanggotaan")
    peran = models.CharField(max_length=10, choices=PERAN, default="anggota")
    dibuat = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "keanggotaan"
        verbose_name_plural = "keanggotaan"
        constraints = [models.UniqueConstraint(fields=["organisasi", "pengguna"], name="anggota_unik_per_org")]
        ordering = ["dibuat"]

    def __str__(self):
        return f"{self.pengguna.email} @ {self.organisasi} ({self.peran})"

    def minimal(self, peran):
        return TINGKAT_PERAN[self.peran] >= TINGKAT_PERAN[peran]


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


class UndanganQuerySet(models.QuerySet):
    def aktif(self):
        return self.filter(dipakai_pada__isnull=True, dibatalkan=False, kedaluwarsa__gt=timezone.now())


class Undangan(models.Model):
    """Tautan undangan sekali pakai. Token asli hanya ditampilkan sekali; yang disimpan hanya hash-nya."""

    organisasi = models.ForeignKey(Organisasi, on_delete=models.CASCADE, related_name="undangan")
    email = models.EmailField()
    peran = models.CharField(max_length=10, choices=[p for p in PERAN if p[0] != "pemilik"], default="anggota")
    token_hash = models.CharField(max_length=64, unique=True, editable=False)
    dibuat_oleh = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    dibuat = models.DateTimeField(auto_now_add=True)
    kedaluwarsa = models.DateTimeField()
    dibatalkan = models.BooleanField(default=False)
    dipakai_pada = models.DateTimeField(null=True, blank=True)
    dipakai_oleh = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )

    objects = UndanganQuerySet.as_manager()

    class Meta:
        verbose_name = "undangan"
        verbose_name_plural = "undangan"
        ordering = ["-dibuat"]

    @classmethod
    def buat(cls, organisasi, email, peran, oleh):
        token = secrets.token_urlsafe(32)
        u = cls.objects.create(
            organisasi=organisasi,
            email=email.lower(),
            peran=peran,
            token_hash=hash_token(token),
            dibuat_oleh=oleh,
            kedaluwarsa=timezone.now() + timedelta(days=settings.UNDANGAN_BERLAKU_HARI),
        )
        return u, token

    @property
    def masih_berlaku(self):
        return not self.dibatalkan and self.dipakai_pada is None and self.kedaluwarsa > timezone.now()


class LogAudit(models.Model):
    """Catatan siapa melakukan apa. Hanya ditambah, tidak pernah diubah dari aplikasi."""

    organisasi = models.ForeignKey(Organisasi, null=True, blank=True, on_delete=models.CASCADE, related_name="+")
    pengguna = models.ForeignKey(
        settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+"
    )
    pengguna_email = models.CharField(max_length=254, blank=True)
    aksi = models.CharField(max_length=40)
    objek_jenis = models.CharField(max_length=60, blank=True)
    objek_id = models.CharField(max_length=40, blank=True)
    ringkasan = models.CharField(max_length=255, blank=True)
    perubahan = models.JSONField(default=dict, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    waktu = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "log audit"
        verbose_name_plural = "log audit"
        ordering = ["-waktu", "-id"]
        indexes = [models.Index(fields=["organisasi", "-waktu"], name="audit_org_waktu")]

    def __str__(self):
        return f"{self.waktu:%Y-%m-%d %H:%M} {self.pengguna_email} {self.aksi}"
