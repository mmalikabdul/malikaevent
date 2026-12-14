"""Isi data contoh realistis untuk live demo MalikaEvent (PT Malika Event Nusantara).

Jalankan:
  python manage.py seed_acara
  python manage.py seed_acara --reset
"""
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from acara.models import Acara, Peserta, UlasanAcara
from inti.models import Organisasi


class Command(BaseCommand):
    help = "Buat data contoh acara dan peserta untuk live demo MalikaEvent."

    def add_arguments(self, parser):
        parser.add_argument("--reset", action="store_true", help="Hapus acara & peserta lama organisasi utama lalu isi ulang.")

    def handle(self, *args, **opts):
        org = Organisasi.objects.filter(aktif=True).order_by("id").first()
        if org is None:
            org = Organisasi.objects.create(nama="MalikaEvent Studio", slug="malikaevent-studio")
        else:
            if org.nama == "Toko Sinar Jaya":
                org.nama = "MalikaEvent Studio"
                org.save(update_fields=["nama"])

        if opts["reset"]:
            UlasanAcara.objects.filter(organisasi=org).delete()
            Peserta.objects.filter(organisasi=org).delete()
            Acara.objects.filter(organisasi=org).delete()

        hari_ini = timezone.localdate()

        if not Acara.objects.filter(organisasi=org).exists():
            a1 = Acara.objects.create(
                organisasi=org,
                judul="Workshop Business Analysis: Dari Proses Manual ke BRD & BPMN",
                slug="workshop-business-analysis-brd-bpmn",
                kategori="Workshop",
                status="buka",
                ringkasan="Praktik langsung menyusun dokumen kebutuhan sistem (BRD), diagram proses BPMN, dan skenario UAT dari studi kasus nyata.",
                deskripsi=(
                    "Banyak proyek aplikasi terlambat bukan karena tim teknisnya lambat, melainkan karena kebutuhan bisnis belum disepakati dengan jelas sejak awal.\n\n"
                    "Dalam workshop satu hari ini, peserta akan membedah contoh alur kerja manual di spreadsheet lalu mengubahnya menjadi dokumen BRD, diagram BPMN, user story, serta acceptance criteria yang siap dikerjakan developer dan diuji QA.\n\n"
                    "Setiap peserta mendapat template BRD siap pakai dan akses rekaman sesi."
                ),
                tanggal_mulai=hari_ini + timedelta(days=7),
                waktu_mulai="09:00 WIB",
                waktu_selesai="15:30 WIB",
                mode="hybrid",
                lokasi="Menara Digitech · Jakarta Selatan & Zoom",
                alamat="Jl. TB Simatupang Kav. 18, Jakarta Selatan (tautan Zoom aktif lewat tombol E-Ticket)",
                tautan_online="https://zoom.us/j/99887766550",
                kuota=60,
                harga=0,
                pembicara=(
                    "M Abdul Malik | IT Business Analyst & Pendiri MalikaTech\n"
                    "Rina Kusuma | Senior QA Lead"
                ),
                agenda=(
                    "09:00 - 09:30 | Registrasi & Check-in QR\n"
                    "09:30 - 11:30 | Membedah Alur Manual & Pemodelan BPMN\n"
                    "13:00 - 14:30 | Menyusun BRD, Acceptance Criteria, & Kasus Gagal\n"
                    "14:30 - 15:30 | Simulasi UAT & Tanya Jawab"
                ),
            )
            a2 = Acara.objects.create(
                organisasi=org,
                judul="Forum Transformasi Digital & Otomasi Operasional UMKM 2026",
                slug="forum-transformasi-digital-umkm-2026",
                kategori="Seminar",
                status="buka",
                ringkasan="Berbagi pengalaman praktis merapikan stok, pesanan pelanggan, dan laporan keuangan harian dengan aplikasi web ringan.",
                deskripsi=(
                    "Transformasi digital tidak harus dimulai dengan biaya ERP ratusan juta. Forum ini membahas langkah realistis bagi pelaku UMKM, distributor, dan tim operasional untuk beralih dari catatan kertas ke sistem terpusat.\n\n"
                    "Peserta akan melihat demo langsung aplikasi pencatatan stok, helpdesk layanan pelanggan, hingga integrasi notifikasi WhatsApp dan laporan Excel otomatis."
                ),
                tanggal_mulai=hari_ini + timedelta(days=14),
                waktu_mulai="13:00 WIB",
                waktu_selesai="17:00 WIB",
                mode="offline",
                lokasi="Auditorium BSD Digital Hub · Tangerang",
                alamat="Kawasan BSD Green Office Park, Tangerang Selatan",
                kuota=120,
                harga=0,
                pembicara=(
                    "Hendra Pratama | Praktisi Operasional Ritel\n"
                    "Nadia Lestari | Konsultan Sistem UMKM"
                ),
                agenda=(
                    "13:00 - 13:30 | Check-in Peserta & Networking\n"
                    "13:30 - 15:00 | Peta Jalan Digitalisasi Tanpa Membebani Tim\n"
                    "15:15 - 16:30 | Demo Aplikasi & Studi Kasus Efisiensi\n"
                    "16:30 - 17:00 | Sesi Diskusi Terbuka"
                ),
            )
            a3 = Acara.objects.create(
                organisasi=org,
                judul="Pelatihan Membangun Aplikasi Web Bisnis Multi-Tenant dengan Django",
                slug="pelatihan-django-multi-tenant-bisnis",
                kategori="Pelatihan",
                status="buka",
                ringkasan="Kelas praktik 2 sesi membangun aplikasi bisnis siap pakai lengkap dengan hak akses peran, log audit, dan ekspor Excel.",
                deskripsi=(
                    "Pelatihan intensif bagi developer Python yang ingin membangun aplikasi bisnis yang aman, mudah dirawat, dan cepat di-deploy ke VPS Linux.\n\n"
                    "Materi mencakup pemisahan data antar organisasi (multi-tenant), pencegahan XSS/CSP ketat, pengujian otomatis, hingga konfigurasi Gunicorn, PostgreSQL, dan Nginx HTTPS."
                ),
                tanggal_mulai=hari_ini + timedelta(days=21),
                waktu_mulai="19:00 WIB",
                waktu_selesai="21:30 WIB",
                mode="online",
                lokasi="Zoom Meeting (Daring)",
                alamat="Klik tombol 'Masuk Ruang Zoom & Check-in' di halaman E-Ticket Anda.",
                tautan_online="https://zoom.us/j/99887766551",
                kuota=40,
                harga=150000,
                pembicara="Tim Engineering MalikaTech | Full-Stack Python & DevOps",
                agenda=(
                    "19:00 - 20:00 | Arsitektur Multi-Tenant & Model Data\n"
                    "20:00 - 21:00 | Hak Akses Peran, Audit Log, & Uji Otomatis\n"
                    "21:00 - 21:30 | Deploy Produksi di VPS & Tanya Jawab"
                ),
            )
            Acara.objects.create(
                organisasi=org,
                judul="Draf: Konferensi Produk & Data Nusantara 2027",
                slug="konferensi-produk-data-nusantara-2027",
                kategori="Konferensi",
                status="draf",
                ringkasan="Contoh acara berstatus draf — hanya tampil di panel admin panitia, belum tayang di halaman publik.",
                deskripsi="Acara ini sengaja dibuat berstatus draf untuk menunjukkan pemisahan konten draf dan tayang di panel panitia.",
                tanggal_mulai=hari_ini + timedelta(days=60),
                waktu_mulai="08:30 WIB",
                waktu_selesai="17:00 WIB",
                mode="offline",
                lokasi="Jakarta Convention Center",
                kuota=300,
                harga=250000,
            )

            now = timezone.now()
            peserta_awal = [
                (a1, "MEV-2026-0001", "Dina Kartika", "dina@nusantaratech.contoh", "08123450001", "PT Nusantara Digital", "Business Analyst", "hadir", now - timedelta(hours=2)),
                (a1, "MEV-2026-0002", "Bambang Wijaya", "bambang@logistikmaju.contoh", "08123450002", "PT Logistik Maju", "IT Supervisor", "terdaftar", None),
                (a1, "MEV-2026-0003", "Siti Rahmawati", "siti@karyaabadi.contoh", "08123450003", "CV Karya Abadi", "Product Owner", "terdaftar", None),
                (a1, "MEV-2026-0004", "Reza Mahendra", "reza@sentosajaya.contoh", "08123450004", "PT Sentosa Jaya", "System Analyst", "hadir", now - timedelta(hours=1)),
                (a2, "MEV-2026-0005", "Andi Saputra", "andi@sumberpangan.contoh", "08138800005", "UD Sumber Pangan", "Pemilik Usaha", "terdaftar", None),
                (a2, "MEV-2026-0006", "Laras Putri", "laras@kreasirumah.contoh", "08138800006", "Kreasi Rumah ID", "Manajer Operasional", "hadir", now - timedelta(minutes=35)),
                (a3, "MEV-2026-0007", "Fajar Nugroho", "fajar@kodekreatif.contoh", "08119900007", "Studio Kode Kreatif", "Backend Developer", "terdaftar", None),
                (a3, "MEV-2026-0008", "Tania Permata", "tania@fintechid.contoh", "08119900008", "PT Solusi Finansial", "Software Engineer", "terdaftar", None),
            ]
            peserta_obj = {}
            for ac, kt, nm, em, wa, ins, jb, st, ck in peserta_awal:
                peserta_obj[kt] = Peserta.objects.create(
                    organisasi=org,
                    acara=ac,
                    kode_tiket=kt,
                    nama=nm,
                    email=em,
                    whatsapp=wa,
                    instansi=ins,
                    jabatan=jb,
                    status=st,
                    checkin_pada=ck,
                    checkin_oleh="admin@demo.test" if ck else "",
                )

            ulasan_awal = [
                (a1, peserta_obj["MEV-2026-0001"], 5, "Proses daftar cepat dan E-Ticket QR langsung bisa dipakai check-in tanpa antre panjang. Materi BRD & BPMN-nya sangat aplikatif."),
                (a1, peserta_obj["MEV-2026-0004"], 5, "Contoh studi kasus alur manual ke acceptance criteria sangat membantu tim analis kami. Meja check-in panitia juga rapi."),
                (a2, peserta_obj["MEV-2026-0006"], 5, "Susunan acaranya tepat waktu dan demo aplikasinya mudah dipahami untuk tim operasional kami."),
            ]
            for ac, ps, rt, km in ulasan_awal:
                UlasanAcara.objects.create(
                    organisasi=org,
                    acara=ac,
                    peserta=ps,
                    nama=ps.nama,
                    instansi=ps.instansi,
                    rating=rt,
                    komentar=km,
                )

        self.stdout.write(self.style.SUCCESS(f"Data demo MalikaEvent siap untuk organisasi: {org.nama}"))
