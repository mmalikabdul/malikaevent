"""Isi data demo: dua organisasi (untuk menunjukkan pemisahan data), beberapa pengguna per peran, dan kontak.

    python manage.py seed_demo                 # kata sandi acak, dicetak sekali di terminal
    python manage.py seed_demo --sandi "..."   # kata sandi tetap (mis. untuk server demo publik)
Aman dijalankan ulang: akun/organisasi demo yang sudah ada dipakai lagi, kontak tidak digandakan.
"""
import random
import secrets

from django.core.management.base import BaseCommand
from django.db import transaction

from contoh.models import Kontak
from inti.models import Keanggotaan, Organisasi, Pengguna

ORGANISASI = [
    ("Toko Sinar Jaya", "demo-sinar-jaya", [
        ("pemilik@demo.test", "Rina Pemilik", "pemilik"),
        ("admin@demo.test", "Budi Admin", "admin"),
        ("staf@demo.test", "Sari Staf", "anggota"),
        ("tamu@demo.test", "Dedi Pembaca", "pembaca"),
    ]),
    ("CV Maju Bersama", "demo-maju-bersama", [
        ("pemilik2@demo.test", "Agus Pemilik", "pemilik"),
    ]),
]
NAMA = ["Andi", "Bunga", "Citra", "Dimas", "Eka", "Fajar", "Gita", "Hadi", "Indah", "Joko", "Kiki", "Lestari"]
MARGA = ["Pratama", "Santoso", "Wijaya", "Saputra", "Lestari", "Hidayat", "Nugroho", "Kusuma"]
PERUSAHAAN = ["PT Andalan Niaga", "CV Sumber Rejeki", "UD Berkah", "PT Nusa Logistik", "Koperasi Mitra Usaha", ""]


class Command(BaseCommand):
    help = "Isi data demo (organisasi, pengguna per peran, kontak)."

    def add_arguments(self, parser):
        parser.add_argument("--sandi", help="Kata sandi semua akun demo (bawaan: acak).")
        parser.add_argument("--kontak", type=int, default=25, help="Jumlah kontak per organisasi.")

    @transaction.atomic
    def handle(self, *args, sandi=None, kontak=25, **opsi):
        sandi = sandi or secrets.token_urlsafe(12)
        acak = random.Random(42)
        for nama_org, slug, akun in ORGANISASI:
            org, _ = Organisasi.objects.get_or_create(slug=slug, defaults={"nama": nama_org})
            for email, nama, peran in akun:
                p, baru = Pengguna.objects.get_or_create(email=email, defaults={"nama": nama})
                p.set_password(sandi)
                p.save()
                Keanggotaan.objects.update_or_create(organisasi=org, pengguna=p, defaults={"peran": peran})
            sudah = Kontak.objects.untuk(org).count()
            for i in range(sudah, kontak):
                n = f"{acak.choice(NAMA)} {acak.choice(MARGA)}"
                Kontak.objects.create(
                    organisasi=org,
                    nama=n,
                    perusahaan=acak.choice(PERUSAHAAN),
                    email=f"{n.lower().replace(' ', '.')}{i}@contoh.test",
                    telepon=f"08{acak.randint(1000000000, 9999999999)}",
                )
            self.stdout.write(f"  {org.nama}: {len(akun)} akun, {Kontak.objects.untuk(org).count()} kontak")
        self.stdout.write(self.style.SUCCESS("Data demo siap. Akun: " + ", ".join(a[0] for _, _, ak in ORGANISASI for a in ak)))
        self.stdout.write(f"Kata sandi semua akun demo: {sandi}")
