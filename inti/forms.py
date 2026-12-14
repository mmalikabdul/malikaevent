from django import forms
from django.conf import settings
from django.contrib.auth import password_validation
from django.contrib.auth.forms import AuthenticationForm
from django.core.cache import cache
from django.utils.text import slugify

from .audit import ip_dari
from .models import PERAN, Organisasi, Pengguna


class FormMasuk(AuthenticationForm):
    """Masuk dengan email + pembatasan percobaan gagal per IP dan per email."""

    username = forms.EmailField(label="Email", widget=forms.EmailInput(attrs={"autofocus": True, "autocomplete": "email"}))
    error_messages = {
        "invalid_login": "Email atau kata sandi salah.",
        "inactive": "Akun ini dinonaktifkan.",
        "terlalu_banyak": "Terlalu banyak percobaan gagal. Coba lagi dalam beberapa menit.",
    }

    def _kunci(self, email):
        return [f"gagal-masuk:ip:{ip_dari(self.request)}", f"gagal-masuk:email:{email}"]

    def clean(self):
        email = (self.cleaned_data.get("username") or "").lower()
        self.cleaned_data["username"] = email
        kunci = self._kunci(email)
        if any((cache.get(k) or 0) >= settings.BATAS_GAGAL_MASUK for k in kunci):
            raise forms.ValidationError(self.error_messages["terlalu_banyak"], code="terlalu_banyak")
        try:
            return super().clean()
        except forms.ValidationError:
            for k in kunci:
                cache.add(k, 0, settings.JENDELA_GAGAL_MASUK)
                try:
                    cache.incr(k)
                except ValueError:
                    cache.set(k, 1, settings.JENDELA_GAGAL_MASUK)
            raise


class _FormSandi(forms.Form):
    password1 = forms.CharField(label="Kata sandi", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))
    password2 = forms.CharField(label="Ulangi kata sandi", strip=False, widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}))

    def _pengguna_calon(self):
        return Pengguna(email=self.cleaned_data.get("email", ""), nama=self.cleaned_data.get("nama", ""))

    def clean(self):
        data = super().clean()
        p1, p2 = data.get("password1"), data.get("password2")
        if p1 and p2 and p1 != p2:
            self.add_error("password2", "Kata sandi tidak sama.")
        elif p1:
            try:
                password_validation.validate_password(p1, self._pengguna_calon())
            except forms.ValidationError as e:
                self.add_error("password1", e)
        return data


class FormDaftar(_FormSandi):
    nama = forms.CharField(label="Nama lengkap", max_length=150)
    email = forms.EmailField(label="Email kerja")
    nama_organisasi = forms.CharField(label="Nama usaha / organisasi", max_length=150)
    field_order = ["nama", "email", "nama_organisasi", "password1", "password2"]

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if Pengguna.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("Email ini sudah terdaftar. Silakan masuk.")
        return email


class FormTerimaUndangan(_FormSandi):
    nama = forms.CharField(label="Nama lengkap", max_length=150)
    field_order = ["nama", "password1", "password2"]

    def __init__(self, *args, email="", **kwargs):
        self._email = email
        super().__init__(*args, **kwargs)

    def _pengguna_calon(self):
        return Pengguna(email=self._email, nama=self.cleaned_data.get("nama", ""))


class FormOrganisasi(forms.ModelForm):
    class Meta:
        model = Organisasi
        fields = ["nama"]


class FormUndangan(forms.Form):
    email = forms.EmailField(label="Email")
    peran = forms.ChoiceField(label="Peran", choices=[p for p in PERAN if p[0] != "pemilik"], initial="anggota")

    def clean_email(self):
        return self.cleaned_data["email"].lower()


class FormProfil(forms.ModelForm):
    class Meta:
        model = Pengguna
        fields = ["nama"]


def slug_unik(nama):
    dasar = slugify(nama)[:50] or "organisasi"
    slug, n = dasar, 2
    while Organisasi.objects.filter(slug=slug).exists():
        slug = f"{dasar}-{n}"
        n += 1
    return slug
