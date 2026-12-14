from django.apps import AppConfig


class IntiConfig(AppConfig):
    name = "inti"
    verbose_name = "Inti (akun, organisasi, audit)"

    def ready(self):
        from . import sinyal  # noqa: F401  mendaftarkan pencatat masuk/keluar
