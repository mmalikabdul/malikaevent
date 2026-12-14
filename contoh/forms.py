import re

from django import forms

from .models import Kontak


class FormKontak(forms.ModelForm):
    class Meta:
        model = Kontak
        fields = ["nama", "perusahaan", "email", "telepon", "catatan"]
        widgets = {"catatan": forms.Textarea(attrs={"rows": 4})}

    def clean_telepon(self):
        t = self.cleaned_data["telepon"].strip()
        if t and not re.fullmatch(r"\+?[0-9 ()-]{6,30}", t):
            raise forms.ValidationError("Nomor telepon hanya boleh angka, spasi, +, -, dan tanda kurung.")
        return t

    def clean_email(self):
        return self.cleaned_data["email"].lower()
