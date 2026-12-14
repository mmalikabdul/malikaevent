from datetime import timedelta

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from .models import Keanggotaan, LogAudit, Organisasi, Pengguna, Undangan

SANDI = "Sandi-Uji-Panjang-123"


def buat_org(nama, *akun):
    """akun: (email, peran). Mengembalikan (org, {email: pengguna})."""
    org = Organisasi.objects.create(nama=nama, slug=nama.lower().replace(" ", "-"))
    hasil = {}
    for email, peran in akun:
        p = Pengguna.objects.filter(email=email).first() or Pengguna.objects.create_user(email, SANDI, nama=email.split("@")[0])
        Keanggotaan.objects.create(organisasi=org, pengguna=p, peran=peran)
        hasil[email] = p
    return org, hasil


class UjiDasar(TestCase):
    def setUp(self):
        cache.clear()
        self.org, self.akun = buat_org(
            "Org A", ("pemilik@a.test", "pemilik"), ("admin@a.test", "admin"),
            ("anggota@a.test", "anggota"), ("pembaca@a.test", "pembaca"),
        )

    def masuk(self, email):
        self.client.force_login(self.akun[email] if email in self.akun else Pengguna.objects.get(email=email))


class UjiDaftarMasuk(UjiDasar):
    def test_daftar_membuat_org_dan_pemilik(self):
        r = self.client.post(reverse("inti:daftar"), {
            "nama": "Nina", "email": "Nina@Baru.test", "nama_organisasi": "Usaha Nina",
            "password1": SANDI, "password2": SANDI,
        })
        self.assertRedirects(r, reverse("inti:beranda"))
        p = Pengguna.objects.get(email="nina@baru.test")
        k = Keanggotaan.objects.get(pengguna=p)
        self.assertEqual((k.organisasi.nama, k.peran), ("Usaha Nina", "pemilik"))
        self.assertTrue(LogAudit.objects.filter(aksi="organisasi_dibuat", organisasi=k.organisasi).exists())
        self.assertContains(self.client.get(reverse("inti:beranda")), "Usaha Nina")

    def test_daftar_email_ganda_dan_sandi_lemah_ditolak(self):
        r = self.client.post(reverse("inti:daftar"), {
            "nama": "X", "email": "ADMIN@a.test", "nama_organisasi": "X", "password1": "123", "password2": "123",
        })
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, "sudah terdaftar")
        self.assertEqual(Organisasi.objects.count(), 1)

    @override_settings(DAFTAR_TERBUKA=False)
    def test_daftar_bisa_ditutup(self):
        self.assertEqual(self.client.get(reverse("inti:daftar")).status_code, 404)

    def test_masuk_email_tanpa_beda_huruf_besar(self):
        r = self.client.post(reverse("inti:masuk"), {"username": "ADMIN@A.test", "password": SANDI})
        self.assertRedirects(r, reverse("inti:beranda"))
        self.assertTrue(LogAudit.objects.filter(aksi="masuk", pengguna_email="admin@a.test").exists())

    def test_batas_percobaan_gagal(self):
        for _ in range(5):
            r = self.client.post(reverse("inti:masuk"), {"username": "admin@a.test", "password": "salah-salah"})
            self.assertContains(r, "Email atau kata sandi salah")
        r = self.client.post(reverse("inti:masuk"), {"username": "admin@a.test", "password": SANDI})
        self.assertContains(r, "Terlalu banyak percobaan")
        self.assertEqual(LogAudit.objects.filter(aksi="masuk_gagal").count(), 5)

    def test_halaman_butuh_masuk(self):
        for nama in ["inti:beranda", "inti:anggota", "inti:log_audit", "contoh:daftar"]:
            r = self.client.get(reverse(nama))
            self.assertEqual(r.status_code, 302, nama)
            self.assertIn(reverse("inti:masuk"), r["Location"])

    def test_keluar_hanya_post(self):
        self.masuk("admin@a.test")
        self.assertEqual(self.client.get(reverse("inti:keluar")).status_code, 405)
        self.client.post(reverse("inti:keluar"))
        self.assertEqual(self.client.get(reverse("inti:beranda")).status_code, 302)


class UjiOrganisasi(UjiDasar):
    def test_pindah_org_hanya_ke_org_sendiri(self):
        org_b, _ = buat_org("Org B", ("lain@b.test", "pemilik"))
        self.masuk("admin@a.test")
        self.assertEqual(self.client.post(reverse("inti:pilih_org"), {"org_id": org_b.id}).status_code, 404)
        Keanggotaan.objects.create(organisasi=org_b, pengguna=self.akun["admin@a.test"], peran="pembaca")
        self.client.post(reverse("inti:pilih_org"), {"org_id": org_b.id})
        self.assertContains(self.client.get(reverse("inti:beranda")), "Org B")

    def test_tanpa_org_diarahkan(self):
        p = Pengguna.objects.create_user("sendiri@x.test", SANDI, nama="Sendiri")
        self.client.force_login(p)
        self.assertRedirects(self.client.get(reverse("inti:beranda")), reverse("inti:tanpa_org"))
        self.client.post(reverse("inti:org_baru"), {"nama": "Org Sendiri"})
        self.assertEqual(Keanggotaan.objects.get(pengguna=p).peran, "pemilik")

    def test_org_nonaktif_tidak_bisa_dibuka(self):
        self.masuk("admin@a.test")
        Organisasi.objects.filter(pk=self.org.pk).update(aktif=False)
        self.assertRedirects(self.client.get(reverse("inti:beranda")), reverse("inti:tanpa_org"))

    def test_hak_halaman_kelola(self):
        for email, kode in [("pembaca@a.test", 403), ("anggota@a.test", 403), ("admin@a.test", 200), ("pemilik@a.test", 200)]:
            self.masuk(email)
            for nama in ["inti:anggota", "inti:log_audit", "inti:pengaturan_org"]:
                self.assertEqual(self.client.get(reverse(nama)).status_code, kode, f"{email} {nama}")


class UjiAnggota(UjiDasar):
    def k(self, email):
        return Keanggotaan.objects.get(organisasi=self.org, pengguna__email=email)

    def test_admin_tidak_bisa_menyentuh_pemilik(self):
        self.masuk("admin@a.test")
        r = self.client.post(reverse("inti:anggota_ubah_peran", args=[self.k("pemilik@a.test").pk]), {"peran": "pembaca"})
        self.assertEqual(r.status_code, 403)
        r = self.client.post(reverse("inti:anggota_ubah_peran", args=[self.k("anggota@a.test").pk]), {"peran": "pemilik"})
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.client.post(reverse("inti:anggota_keluarkan", args=[self.k("pemilik@a.test").pk])).status_code, 403)

    def test_admin_mengatur_anggota_tercatat(self):
        self.masuk("admin@a.test")
        self.client.post(reverse("inti:anggota_ubah_peran", args=[self.k("anggota@a.test").pk]), {"peran": "pembaca"})
        self.assertEqual(self.k("anggota@a.test").peran, "pembaca")
        log = LogAudit.objects.get(aksi="peran_diubah")
        self.assertEqual(log.perubahan, {"peran": ["anggota", "pembaca"]})
        self.client.post(reverse("inti:anggota_keluarkan", args=[self.k("pembaca@a.test").pk]))
        self.assertFalse(Keanggotaan.objects.filter(pengguna__email="pembaca@a.test").exists())

    def test_pemilik_terakhir_tidak_bisa_turun(self):
        self.masuk("pemilik@a.test")
        self.client.post(reverse("inti:anggota_ubah_peran", args=[self.k("pemilik@a.test").pk]), {"peran": "admin"})
        self.assertEqual(self.k("pemilik@a.test").peran, "pemilik")
        self.client.post(reverse("inti:anggota_keluarkan", args=[self.k("pemilik@a.test").pk]))
        self.assertTrue(Keanggotaan.objects.filter(pengguna__email="pemilik@a.test").exists())
        # dengan pemilik kedua, boleh
        self.client.post(reverse("inti:anggota_ubah_peran", args=[self.k("admin@a.test").pk]), {"peran": "pemilik"})
        self.client.post(reverse("inti:anggota_ubah_peran", args=[self.k("pemilik@a.test").pk]), {"peran": "admin"})
        self.assertEqual(self.k("pemilik@a.test").peran, "admin")

    def test_tidak_bisa_mengatur_anggota_org_lain(self):
        org_b, _ = buat_org("Org B", ("lain@b.test", "anggota"))
        kb = Keanggotaan.objects.get(organisasi=org_b)
        self.masuk("pemilik@a.test")
        self.assertEqual(self.client.post(reverse("inti:anggota_ubah_peran", args=[kb.pk]), {"peran": "pembaca"}).status_code, 404)
        self.assertEqual(self.client.post(reverse("inti:anggota_keluarkan", args=[kb.pk])).status_code, 404)


class UjiUndangan(UjiDasar):
    def undang(self, email="baru@x.test", peran="anggota"):
        self.masuk("admin@a.test")
        r = self.client.post(reverse("inti:anggota"), {"email": email, "peran": peran})
        tautan = r.context["tautan_baru"]
        self.client.logout()
        return tautan.split("testserver")[1]

    def test_undangan_pengguna_baru(self):
        url = self.undang()
        u = Undangan.objects.get()
        self.assertEqual(len(u.token_hash), 64)
        self.assertNotIn(u.token_hash, url)
        r = self.client.post(url, {"nama": "Orang Baru", "password1": SANDI, "password2": SANDI})
        self.assertRedirects(r, reverse("inti:beranda"))
        self.assertEqual(Keanggotaan.objects.get(pengguna__email="baru@x.test").peran, "anggota")
        self.assertEqual(self.client.get(url).status_code, 410)   # sekali pakai

    def test_undangan_pengguna_lama_harus_masuk_dengan_email_yang_sama(self):
        org_b, akun_b = buat_org("Org B", ("lama@b.test", "pemilik"))
        url = self.undang("lama@b.test", "pembaca")
        self.assertContains(self.client.get(url), "Masuk dulu")
        self.masuk("anggota@a.test")
        self.assertEqual(self.client.post(url).status_code, 403)
        self.client.force_login(akun_b["lama@b.test"])
        self.client.post(url)
        self.assertEqual(Keanggotaan.objects.get(organisasi=self.org, pengguna__email="lama@b.test").peran, "pembaca")

    def test_undangan_kedaluwarsa_dan_dibatalkan(self):
        url = self.undang()
        Undangan.objects.update(kedaluwarsa=timezone.now() - timedelta(minutes=1))
        self.assertEqual(self.client.get(url).status_code, 410)
        url2 = self.undang("dua@x.test")
        u2 = Undangan.objects.get(email="dua@x.test")
        self.masuk("admin@a.test")
        self.client.post(reverse("inti:undangan_batal", args=[u2.pk]))
        self.client.logout()
        self.assertEqual(self.client.get(url2).status_code, 410)
        self.assertEqual(self.client.get("/undangan/token-asal/").status_code, 410)

    def test_tidak_bisa_mengundang_pemilik(self):
        self.masuk("admin@a.test")
        r = self.client.post(reverse("inti:anggota"), {"email": "x@x.test", "peran": "pemilik"})
        self.assertIsNone(r.context["tautan_baru"])
        self.assertFalse(Undangan.objects.exists())


class UjiKeamanan(UjiDasar):
    def test_header_keamanan(self):
        r = self.client.get(reverse("inti:masuk"))
        self.assertIn("script-src 'self'", r["Content-Security-Policy"])
        self.assertIn("frame-ancestors 'none'", r["Content-Security-Policy"])
        self.assertEqual(r["X-Frame-Options"], "DENY")
        self.assertEqual(r["X-Content-Type-Options"], "nosniff")

    def test_sehat(self):
        r = self.client.get(reverse("inti:sehat"))
        self.assertEqual((r.status_code, r.content), (200, b"ok"))

    def test_log_audit_hanya_org_sendiri(self):
        org_b, _ = buat_org("Org B", ("lain@b.test", "pemilik"))
        LogAudit.objects.create(organisasi=org_b, aksi="rahasia_b", ringkasan="RAHASIA-B")
        self.masuk("admin@a.test")
        self.assertNotContains(self.client.get(reverse("inti:log_audit")), "RAHASIA-B")


class UjiTampilanAnggota(UjiDasar):
    def test_admin_tidak_melihat_kontrol_pemilik(self):
        self.masuk("admin@a.test")
        r = self.client.get(reverse("inti:anggota"))
        k_pemilik = Keanggotaan.objects.get(organisasi=self.org, peran="pemilik")
        self.assertNotContains(r, reverse("inti:anggota_keluarkan", args=[k_pemilik.pk]))
        self.assertNotContains(r, '<option value="pemilik"')
        self.masuk("pemilik@a.test")
        self.assertContains(self.client.get(reverse("inti:anggota")), '<option value="pemilik"')
