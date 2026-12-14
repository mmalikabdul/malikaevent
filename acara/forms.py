from django import forms

from .models import Acara, Peserta, UlasanAcara


class FormAcara(forms.ModelForm):
    class Meta:
        model = Acara
        fields = [
            "judul",
            "slug",
            "kategori",
            "status",
            "ringkasan",
            "deskripsi",
            "tanggal_mulai",
            "waktu_mulai",
            "waktu_selesai",
            "mode",
            "lokasi",
            "alamat",
            "tautan_online",
            "kuota",
            "harga",
            "pembicara",
            "agenda",
        ]
        widgets = {
            "tanggal_mulai": forms.DateInput(attrs={"type": "date"}),
            "ringkasan": forms.Textarea(attrs={"rows": 2}),
            "deskripsi": forms.Textarea(attrs={"rows": 5}),
            "pembicara": forms.Textarea(attrs={"rows": 3, "placeholder": "Nama Pembicara | Jabatan / Instansi"}),
            "agenda": forms.Textarea(attrs={"rows": 4, "placeholder": "09:00 - 10:30 | Sesi Pembuka & Materi Inti"}),
        }


class FormDaftarPublik(forms.Form):
    nama = forms.CharField(label="Nama lengkap", max_length=120)
    email = forms.EmailField(label="Email aktif (untuk E-Ticket)")
    whatsapp = forms.CharField(label="Nomor WhatsApp", max_length=30)
    instansi = forms.CharField(label="Perusahaan / instansi (opsional)", max_length=140, required=False)
    jabatan = forms.CharField(label="Peran / jabatan (opsional)", max_length=100, required=False)
    # Honeypot anti-spam
    situs = forms.CharField(required=False, max_length=100)

    def clean_nama(self):
        v = (self.cleaned_data.get("nama") or "").strip()
        if len(v) < 2:
            raise forms.ValidationError("Mohon isi nama lengkap Anda.")
        return v

    def clean_email(self):
        return (self.cleaned_data.get("email") or "").strip().lower()


class FormStatusPeserta(forms.ModelForm):
    class Meta:
        model = Peserta
        fields = ["status", "catatan"]
        widgets = {"catatan": forms.Textarea(attrs={"rows": 3})}


class FormUlasanPublik(forms.Form):
    rating = forms.TypedChoiceField(
        label="Penilaian Anda",
        choices=UlasanAcara.NILAI,
        coerce=int,
        initial=5,
    )
    komentar = forms.CharField(
        label="Ulasan singkat (opsional)",
        max_length=500,
        required=False,
        widget=forms.Textarea(attrs={"rows": 3, "placeholder": "Bagaimana kesan Anda terhadap materi, pembicara, atau proses check-in?"}),
    )
