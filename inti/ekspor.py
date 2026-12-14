"""Ekspor Excel yang aman: sel yang diawali = + - @ diberi awalan ' agar tidak dijalankan sebagai rumus."""
from io import BytesIO

from django.http import HttpResponse
from django.utils import timezone
from openpyxl import Workbook
from openpyxl.styles import Font
from openpyxl.utils import get_column_letter

BAHAYA = ("=", "+", "-", "@", "\t", "\r")


def aman(v):
    if isinstance(v, str) and v.startswith(BAHAYA):
        return "'" + v
    return v


def respons_excel(nama_berkas, judul_lembar, kolom, baris):
    wb = Workbook()
    ws = wb.active
    ws.title = judul_lembar[:31]
    ws.append(kolom)
    for c in ws[1]:
        c.font = Font(bold=True)
    lebar = [len(str(k)) for k in kolom]
    for b in baris:
        b = [aman(v) for v in b]
        ws.append(b)
        lebar = [max(lebar[i], min(len(str(v or "")), 60)) for i, v in enumerate(b)]
    for i, w in enumerate(lebar, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w + 2
    ws.freeze_panes = "A2"
    buf = BytesIO()
    wb.save(buf)
    stempel = timezone.localtime().strftime("%Y%m%d-%H%M")
    r = HttpResponse(buf.getvalue(), content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    r["Content-Disposition"] = f'attachment; filename="{nama_berkas}-{stempel}.xlsx"'
    return r
