"""Setelan malika-starter.

Semua nilai yang berbeda antar lingkungan dibaca dari variabel lingkungan berawalan STARTER_.
Untuk pengembangan: salin .env.contoh menjadi .env (berkas .env tidak pernah masuk Git).
Variabel lingkungan yang sudah ada selalu menang atas isi .env.
"""
import os
from pathlib import Path
from urllib.parse import parse_qs, unquote, urlparse

from django.core.exceptions import ImproperlyConfigured

BASE_DIR = Path(__file__).resolve().parent.parent


def _muat_env(berkas):
    if not berkas.exists():
        return
    for baris in berkas.read_text(encoding="utf-8").splitlines():
        baris = baris.strip()
        if not baris or baris.startswith("#") or "=" not in baris:
            continue
        kunci, nilai = baris.split("=", 1)
        os.environ.setdefault(kunci.strip(), nilai.strip().strip('"').strip("'"))


_muat_env(BASE_DIR / ".env")


def env(nama, bawaan=""):
    return os.environ.get(nama, bawaan)


def env_bool(nama, bawaan=False):
    nilai = os.environ.get(nama)
    if nilai is None or nilai == "":
        return bawaan
    return nilai.strip().lower() in ("1", "true", "ya", "yes", "on")


def env_daftar(nama, bawaan=""):
    return [x.strip() for x in env(nama, bawaan).split(",") if x.strip()]


DEBUG = env_bool("STARTER_DEBUG")

SECRET_KEY = env("STARTER_SECRET_KEY")
if not SECRET_KEY:
    if DEBUG:
        SECRET_KEY = "hanya-untuk-pengembangan-jangan-dipakai-di-server-" + "0" * 20
    else:
        raise ImproperlyConfigured(
            "STARTER_SECRET_KEY belum diisi. Untuk pengembangan: salin .env.contoh menjadi .env."
        )

ALLOWED_HOSTS = env_daftar("STARTER_ALLOWED_HOSTS", "localhost,127.0.0.1" if DEBUG else "")
CSRF_TRUSTED_ORIGINS = env_daftar("STARTER_CSRF_TRUSTED_ORIGINS")

NAMA_APLIKASI = env("STARTER_NAMA_APLIKASI", "MalikaEvent")
MODE_DEMO = env_bool("STARTER_MODE_DEMO", True)
# SaaS: siapa pun boleh mendaftar dan membuat organisasi sendiri. Matikan untuk pemasangan satu klien.
DAFTAR_TERBUKA = env_bool("STARTER_DAFTAR_TERBUKA", True)
# Alamat admin bawaan Django (khusus operator platform / superuser). Jangan pakai /admin/.
ADMIN_PATH = env("STARTER_ADMIN_PATH", "kelola-platform/").strip("/") + "/"

# Menu modul produk: (label, nama URL, keterangan). Produk baru menambah modulnya di sini.
MENU_MODUL = [
    ("Acara", "acara:acara_daftar", "Buat dan kelola daftar acara, jadwal, kuota, dan status pendaftaran."),
    ("Peserta", "acara:peserta_daftar", "Lihat semua pendaftar, filter per acara, dan ekspor ke Excel."),
    ("Meja Check-in", "acara:checkin_meja", "Verifikasi kode tiket QR di pintu masuk acara secara real-time."),
]

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.humanize",
    "inti",
    "acara",
    "contoh",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "inti.middleware.HeaderKeamananMiddleware",
    "inti.middleware.OrganisasiMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "inti.context_processors.organisasi",
            ],
        },
    },
]


def _database(url):
    """sqlite:///jalur  atau  postgresql://user:sandi@host:5432/nama  atau  postgresql:///nama?host=/var/run/postgresql"""
    if not url:
        (BASE_DIR / "data").mkdir(exist_ok=True)
        return {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "data" / "dev.sqlite3"}
    u = urlparse(url)
    if u.scheme == "sqlite":
        return {"ENGINE": "django.db.backends.sqlite3", "NAME": unquote(u.path.lstrip("/")) or ":memory:"}
    if u.scheme in ("postgres", "postgresql"):
        q = parse_qs(u.query)
        return {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": unquote(u.path.lstrip("/")),
            "USER": unquote(u.username or ""),
            "PASSWORD": unquote(u.password or ""),
            "HOST": u.hostname or q.get("host", [""])[0],
            "PORT": str(u.port or ""),
            "CONN_MAX_AGE": 60,
            "CONN_HEALTH_CHECKS": True,
        }
    raise ImproperlyConfigured(f"Skema STARTER_DATABASE_URL tidak dikenal: {u.scheme}")


DATABASES = {"default": _database(env("STARTER_DATABASE_URL"))}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_USER_MODEL = "inti.Pengguna"
LOGIN_URL = "inti:masuk"
LOGIN_REDIRECT_URL = "inti:beranda"
LOGOUT_REDIRECT_URL = "inti:masuk"
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 10}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
# Batas percobaan masuk yang gagal (per alamat IP dan per email) dalam jendela waktu tertentu.
BATAS_GAGAL_MASUK = int(env("STARTER_BATAS_GAGAL_MASUK", "5"))
JENDELA_GAGAL_MASUK = int(env("STARTER_JENDELA_GAGAL_MASUK", "900"))
UNDANGAN_BERLAKU_HARI = int(env("STARTER_UNDANGAN_BERLAKU_HARI", "7"))

CACHES = {"default": {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"}}

LANGUAGE_CODE = "id"
TIME_ZONE = "Asia/Jakarta"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = Path(env("STARTER_STATIC_ROOT", str(BASE_DIR / "data" / "static")))
# Produksi: nama berkas statis diberi sidik isi (mis. app.3f2a1c9e.css), jadi setelah rilis browser langsung
# mengambil CSS/JS baru dan tidak memakai salinan lama dari cache. Butuh collectstatic (rilis.sh menjalankannya).
if not DEBUG:
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.ManifestStaticFilesStorage"},
    }

# Keamanan: di belakang Nginx (HTTPS) set STARTER_TRUST_PROXY=1.
TRUST_PROXY = env_bool("STARTER_TRUST_PROXY")
if TRUST_PROXY:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_AGE = 60 * 60 * 12
CSRF_COOKIE_SAMESITE = "Lax"
X_FRAME_OPTIONS = "DENY"
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
if not DEBUG:
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SESSION_COOKIE_NAME = "__Host-sesi"
    CSRF_COOKIE_NAME = "__Host-csrf"
    SECURE_SSL_REDIRECT = env_bool("STARTER_SSL_REDIRECT", True)
    SECURE_HSTS_SECONDS = int(env("STARTER_HSTS_SECONDS", "31536000"))
    # HSTS untuk semua subdomain / daftar preload berlaku ke seluruh domain, jadi diputuskan per domain, bukan per aplikasi.
    SECURE_HSTS_INCLUDE_SUBDOMAINS = env_bool("STARTER_HSTS_SUBDOMAINS")
    SECURE_HSTS_PRELOAD = env_bool("STARTER_HSTS_PRELOAD")
    SILENCED_SYSTEM_CHECKS = [k for k, aktif in (("security.W005", SECURE_HSTS_INCLUDE_SUBDOMAINS),
                                                  ("security.W021", SECURE_HSTS_PRELOAD)) if not aktif]
    SECURE_REDIRECT_EXEMPT = [r"^sehat/$"]

EMAIL_BACKEND = env("STARTER_EMAIL_BACKEND", "django.core.mail.backends.console.EmailBackend")
DEFAULT_FROM_EMAIL = env("STARTER_EMAIL_DARI", "noreply@localhost")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"konsol": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["konsol"], "level": env("STARTER_LOG_LEVEL", "INFO")},
}

# Saat menjalankan uji: hash kata sandi cepat dan log permintaan 4xx tidak membanjiri keluaran.
import sys  # noqa: E402

if len(sys.argv) > 1 and sys.argv[1] == "test":
    PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
    LOGGING["loggers"] = {"django.request": {"level": "ERROR"}}
    # Uji tidak menjalankan collectstatic, jadi pakai penyimpanan statis biasa (tanpa manifest).
    STORAGES = {
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }
    SECURE_SSL_REDIRECT = False   # klien uji memakai http://testserver; setelan keamanan lain tetap seperti produksi
