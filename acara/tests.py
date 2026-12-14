from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from acara.models import Acara, Peserta, UlasanAcara
from inti.models import Keanggotaan, LogAudit, Organisasi

Pengguna = get_user_model()


class AcaraTestCase(TestCase):
    def setUp(self):
        cache.clear()
        self.org_a = Organisasi.objects.create(nama="MalikaEvent Studio", slug="malikaevent-studio")
        self.org_b = Organisasi.objects.create(nama="Org Lain", slug="org-lain")

        besok = timezone.localdate() + timedelta(days=5)
        self.acara_a = Acara.objects.create(
            organisasi=self.org_a,
            judul="Workshop BRD & BPMN",
            slug="workshop-brd-bpmn",
            kategori="Workshop",
            status="buka",
            ringkasan="Praktik menyusun BRD.",
            deskripsi="Paragraf satu.\n\nParagraf dua.",
            tanggal_mulai=besok,
            mode="hybrid",
            lokasi="Jakarta",
            tautan_online="https://zoom.us/j/1234567890",
            kuota=2,
            harga=0,
        )
        self.acara_draf = Acara.objects.create(
            organisasi=self.org_a,
            judul="Acara Draf Rahasia",
            slug="acara-draf-rahasia",
            status="draf",
            ringkasan="Belum tayang.",
            deskripsi="Draf.",
            tanggal_mulai=besok,
            lokasi="Jakarta",
            kuota=10,
        )
        self.acara_b = Acara.objects.create(
            organisasi=self.org_b,
            judul="Acara Org B",
            slug="acara-org-b",
            status="buka",
            ringkasan="Milik org B.",
            deskripsi="Milik org B.",
            tanggal_mulai=besok,
            lokasi="Bandung",
            kuota=10,
        )
        self.peserta_a = Peserta.objects.create(
            organisasi=self.org_a,
            acara=self.acara_a,
            kode_tiket="MEV-TEST-001",
            nama="Dina Kartika",
            email="dina@contoh.test",
            whatsapp="08123456789",
        )
        self.peserta_b = Peserta.objects.create(
            organisasi=self.org_b,
            acara=self.acara_b,
            kode_tiket="MEV-ORGB-999",
            nama="Peserta B",
            email="b@contoh.test",
        )

        self.admin_a = Pengguna.objects.create_user(email="admin@a.test", password="PasswordKuat123!", nama="Admin A")
        self.staf_a = Pengguna.objects.create_user(email="staf@a.test", password="PasswordKuat123!", nama="Staf A")
        self.pembaca_a = Pengguna.objects.create_user(email="baca@a.test", password="PasswordKuat123!", nama="Pembaca A")
        Keanggotaan.objects.create(pengguna=self.admin_a, organisasi=self.org_a, peran="admin")
        Keanggotaan.objects.create(pengguna=self.staf_a, organisasi=self.org_a, peran="anggota")
        Keanggotaan.objects.create(pengguna=self.pembaca_a, organisasi=self.org_a, peran="pembaca")

    def _masuk(self, pengguna):
        self.client.force_login(pengguna)
        sesi = self.client.session
        sesi["org_id"] = self.org_a.id
        sesi.save()

    # ---------- Situs Publik & E-Ticket QR ----------

    def test_halaman_publik_200_dan_tanpa_inline_csp(self):
        for url in [
            reverse("acara:beranda_publik"),
            reverse("acara:acara_detail", args=[self.acara_a.slug]),
            reverse("acara:tiket_publik", args=[self.peserta_a.kode_tiket]),
            reverse("acara:cek_tiket"),
            reverse("acara:cek_tiket") + "?q=dina@contoh.test",
        ]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f"Gagal 200 pada {url}")
            html = resp.content.decode("utf-8")
            self.assertNotIn(" style=", html, f"Inline style ditemukan di {url}")
            self.assertNotIn("<script>", html, f"Inline script ditemukan di {url}")

        # QR SVG valid
        resp_qr = self.client.get(reverse("acara:tiket_qr", args=[self.peserta_a.kode_tiket]))
        self.assertEqual(resp_qr.status_code, 200)
        self.assertIn("image/svg+xml", resp_qr["Content-Type"])
        self.assertContains(resp_qr, "<svg")

    def test_tiket_gabung_zoom_otomatis_checkin(self):
        r = self.client.get(reverse("acara:tiket_gabung", args=[self.peserta_a.kode_tiket]))
        self.assertEqual(r.status_code, 302)
        self.assertEqual(r["Location"], "https://zoom.us/j/1234567890")
        self.peserta_a.refresh_from_db()
        self.assertEqual(self.peserta_a.status, "hadir")
        self.assertEqual(self.peserta_a.checkin_oleh, "tautan-online")

        # Setelah hadir, peserta bisa mengirim rating & ulasan di halaman E-Ticket
        r_ul = self.client.post(
            reverse("acara:tiket_publik", args=[self.peserta_a.kode_tiket]),
            {"rating": 5, "komentar": "Acara sangat terstruktur dan mudah diikuti."},
        )
        self.assertRedirects(r_ul, reverse("acara:tiket_publik", args=[self.peserta_a.kode_tiket]))
        self.assertTrue(UlasanAcara.objects.untuk(self.org_a).filter(peserta=self.peserta_a, rating=5).exists())

        # Tampil di beranda & detail acara tanpa inline style
        r_home = self.client.get(reverse("acara:beranda_publik"))
        self.assertContains(r_home, "5,0")
        self.assertNotIn(" style=", r_home.content.decode("utf-8"))

    def test_acara_draf_404_dan_tidak_masuk_sitemap(self):
        self.assertEqual(self.client.get(reverse("acara:acara_detail", args=[self.acara_draf.slug])).status_code, 404)
        resp_sm = self.client.get(reverse("acara:sitemap_xml"))
        self.assertContains(resp_sm, "workshop-brd-bpmn")
        self.assertNotContains(resp_sm, "acara-draf-rahasia")
        resp_rb = self.client.get(reverse("acara:robots_txt"))
        self.assertContains(resp_rb, "Disallow: /panel/")

    def test_pendaftaran_kuota_duplikat_dan_honeypot(self):
        url = reverse("acara:acara_detail", args=[self.acara_a.slug])

        # 1. Honeypot terisi -> ditolak diam-diam (tidak tersimpan)
        r_bot = self.client.post(url, {
            "nama": "Bot",
            "email": "bot@spam.test",
            "whatsapp": "08123",
            "situs": "https://spam.example",
        })
        self.assertEqual(r_bot.status_code, 302)
        self.assertEqual(Peserta.objects.untuk(self.org_a).filter(acara=self.acara_a).count(), 1)

        # 2. Email sudah terdaftar -> redirect ke E-Ticket yang sama
        r_dup = self.client.post(url, {
            "nama": "Dina Lagi",
            "email": "DINA@contoh.test",
            "whatsapp": "08123456789",
        })
        self.assertRedirects(r_dup, reverse("acara:tiket_publik", args=[self.peserta_a.kode_tiket]))
        self.assertEqual(Peserta.objects.untuk(self.org_a).filter(acara=self.acara_a).count(), 1)

        # 3. Daftar valid peserta ke-2 (kuota = 2 -> sekarang penuh)
        r_ok = self.client.post(url, {
            "nama": "Budi Baru",
            "email": "budi@contoh.test",
            "whatsapp": "0812999888",
            "instansi": "PT Maju",
        })
        self.assertEqual(r_ok.status_code, 302)
        self.assertEqual(Peserta.objects.untuk(self.org_a).filter(acara=self.acara_a).count(), 2)

        # 4. Peserta ke-3 ditolak karena kuota penuh
        r_penuh = self.client.post(url, {
            "nama": "Cici",
            "email": "cici@contoh.test",
            "whatsapp": "0812777666",
        })
        self.assertEqual(r_penuh.status_code, 200)
        self.assertContains(r_penuh, "kuota penuh")
        self.assertEqual(Peserta.objects.untuk(self.org_a).filter(acara=self.acara_a).count(), 2)

    # ---------- Panel Panitia, Check-in, & Ekspor ----------

    def test_panel_panitia_checkin_ekspor_dan_audit(self):
        self._masuk(self.admin_a)

        # Check-in via meja check-in
        r_ck = self.client.post(reverse("acara:checkin_meja"), {
            "kode": self.peserta_a.kode_tiket,
            "aksi": "konfirmasi",
        })
        self.assertEqual(r_ck.status_code, 302)
        self.peserta_a.refresh_from_db()
        self.assertEqual(self.peserta_a.status, "hadir")
        self.assertIsNotNone(self.peserta_a.checkin_pada)
        self.assertTrue(LogAudit.objects.filter(organisasi=self.org_a, aksi="peserta_checkin").exists())

        # Ekspor Excel peserta
        r_xls = self.client.get(reverse("acara:peserta_ekspor"))
        self.assertEqual(r_xls.status_code, 200)
        self.assertIn("spreadsheetml", r_xls["Content-Type"])

        # Semua halaman admin 200 tanpa inline style/script
        for url in [
            reverse("inti:beranda"),
            reverse("acara:acara_daftar"),
            reverse("acara:acara_tambah"),
            reverse("acara:peserta_daftar"),
            reverse("acara:peserta_rinci", args=[self.peserta_a.pk]),
            reverse("acara:checkin_meja"),
        ]:
            r = self.client.get(url)
            self.assertEqual(r.status_code, 200, f"Gagal 200 pada {url}")
            html = r.content.decode("utf-8")
            self.assertNotIn(" style=", html, f"Inline style di {url}")
            self.assertNotIn("<script>", html, f"Inline script di {url}")

    def test_peran_pembaca_hanya_melihat(self):
        self._masuk(self.pembaca_a)
        self.assertEqual(self.client.get(reverse("acara:acara_daftar")).status_code, 200)
        self.assertEqual(self.client.get(reverse("acara:acara_tambah")).status_code, 403)
        self.assertEqual(self.client.get(reverse("acara:checkin_meja")).status_code, 403)

    # ---------- Isolasi Multi-Tenant ----------

    def test_id_org_lain_selalu_404(self):
        self._masuk(self.admin_a)
        self.assertEqual(self.client.get(reverse("acara:acara_ubah", args=[self.acara_b.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("acara:acara_hapus", args=[self.acara_b.pk])).status_code, 404)
        self.assertEqual(self.client.get(reverse("acara:peserta_rinci", args=[self.peserta_b.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("acara:peserta_hadir", args=[self.peserta_b.pk])).status_code, 404)
