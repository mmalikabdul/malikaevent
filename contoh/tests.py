"""Uji modul contoh, termasuk ISOLASI ANTAR ORGANISASI. Salin pola ini untuk setiap modul produk baru."""
from io import BytesIO

from django.test import TestCase
from django.urls import reverse
from openpyxl import load_workbook

from inti.models import LogAudit
from inti.tests import UjiDasar, buat_org

from .models import Kontak


class UjiKontak(UjiDasar):
    def setUp(self):
        super().setUp()
        self.milik_a = Kontak.objects.create(organisasi=self.org, nama="Kontak A", email="a@a.test")
        self.org_b, _ = buat_org("Org B", ("pemilik@b.test", "pemilik"))
        self.milik_b = Kontak.objects.create(organisasi=self.org_b, nama="RAHASIA-B", email="b@b.test")

    def test_daftar_hanya_data_org_sendiri(self):
        self.masuk("pembaca@a.test")
        r = self.client.get(reverse("contoh:daftar"))
        self.assertContains(r, "Kontak A")
        self.assertNotContains(r, "RAHASIA-B")
        self.assertNotContains(self.client.get(reverse("contoh:daftar"), {"q": "RAHASIA"}), "RAHASIA-B</a>")

    def test_id_org_lain_selalu_404(self):
        self.masuk("pemilik@a.test")
        pk = self.milik_b.pk
        self.assertEqual(self.client.get(reverse("contoh:rinci", args=[pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("contoh:ubah", args=[pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("contoh:ubah", args=[pk]), {"nama": "DIBAJAK"}).status_code, 404)
        self.assertEqual(self.client.post(reverse("contoh:hapus", args=[pk])).status_code, 404)
        self.milik_b.refresh_from_db()
        self.assertEqual(self.milik_b.nama, "RAHASIA-B")

    def test_organisasi_tidak_bisa_diisi_dari_formulir(self):
        self.masuk("anggota@a.test")
        self.client.post(reverse("contoh:tambah"), {"nama": "Baru", "organisasi": self.org_b.pk})
        self.assertEqual(Kontak.objects.get(nama="Baru").organisasi, self.org)

    def test_pembaca_hanya_melihat(self):
        self.masuk("pembaca@a.test")
        self.assertEqual(self.client.get(reverse("contoh:rinci", args=[self.milik_a.pk])).status_code, 200)
        self.assertEqual(self.client.get(reverse("contoh:tambah")).status_code, 403)
        self.assertEqual(self.client.post(reverse("contoh:hapus", args=[self.milik_a.pk])).status_code, 403)
        self.assertNotContains(self.client.get(reverse("contoh:daftar")), "Tambah kontak")

    def test_crud_dan_audit(self):
        self.masuk("anggota@a.test")
        r = self.client.post(reverse("contoh:tambah"), {"nama": "Budi", "telepon": "0812-3456-789", "email": "BUDI@X.TEST"})
        x = Kontak.objects.get(nama="Budi")
        self.assertRedirects(r, reverse("contoh:rinci", args=[x.pk]))
        self.assertEqual(x.email, "budi@x.test")
        self.client.post(reverse("contoh:ubah", args=[x.pk]), {"nama": "Budi S", "telepon": "0812-3456-789", "email": "budi@x.test"})
        log = LogAudit.objects.get(aksi="kontak_diubah")
        self.assertEqual(log.perubahan, {"nama": ["Budi", "Budi S"]})
        self.assertEqual(log.organisasi, self.org)
        self.client.post(reverse("contoh:hapus", args=[x.pk]))
        self.assertFalse(Kontak.objects.filter(pk=x.pk).exists())
        self.assertEqual(
            set(LogAudit.objects.filter(aksi__startswith="kontak_").values_list("aksi", flat=True)),
            {"kontak_dibuat", "kontak_diubah", "kontak_dihapus"},
        )

    def test_validasi_telepon(self):
        self.masuk("anggota@a.test")
        r = self.client.post(reverse("contoh:tambah"), {"nama": "X", "telepon": "<script>"})
        self.assertContains(r, "hanya boleh angka")

    def test_teks_di_escape(self):
        Kontak.objects.create(organisasi=self.org, nama="<script>alert(1)</script>")
        self.masuk("pembaca@a.test")
        r = self.client.get(reverse("contoh:daftar"))
        self.assertNotContains(r, "<script>alert(1)</script>")
        self.assertContains(r, "&lt;script&gt;")

    def test_ekspor_excel_aman_dan_terpisah(self):
        Kontak.objects.create(organisasi=self.org, nama="=HYPERLINK(\"http://jahat\")", catatan="+1+1")
        self.masuk("pembaca@a.test")
        r = self.client.get(reverse("contoh:ekspor"))
        self.assertEqual(r.status_code, 200)
        self.assertIn("attachment", r["Content-Disposition"])
        ws = load_workbook(BytesIO(r.content)).active
        nilai = [c for row in ws.iter_rows(values_only=True) for c in row if c is not None]
        self.assertIn("Kontak A", nilai)
        self.assertNotIn("RAHASIA-B", nilai)
        self.assertIn("'=HYPERLINK(\"http://jahat\")", nilai)
        self.assertIn("'+1+1", nilai)
        self.assertTrue(LogAudit.objects.filter(aksi="kontak_diekspor", organisasi=self.org).exists())

    def test_paginasi_dan_cari(self):
        for i in range(30):
            Kontak.objects.create(organisasi=self.org, nama=f"Pelanggan {i:02d}")
        self.masuk("pembaca@a.test")
        r = self.client.get(reverse("contoh:daftar"), {"q": "pelanggan", "hal": 2})
        self.assertEqual(r.context["halaman"].number, 2)
        self.assertEqual(r.context["total"], 30)


class UjiTenantModel(TestCase):
    def test_simpan_tanpa_organisasi_ditolak(self):
        with self.assertRaises(ValueError):
            Kontak(nama="Yatim").save()

    def test_untuk_none_kosong(self):
        self.assertEqual(Kontak.objects.untuk(None).count(), 0)
