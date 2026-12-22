#!/usr/bin/env python3
"""Memeriksa bahwa pemeriksa dan penulis satu bab adalah agen yang berbeda.

Orkestrator mencatat setiap agen yang dijalankannya di jejak-agen.csv (folder naskah/),
memakai ID yang dikembalikan alat subagen. Skrip menolak bab bila:
  J1  jejak bab belum ada, atau tidak ada baris penulis;
  J2  satu agen tercatat menulis/memperbaiki DAN memeriksa bab yang sama;
  J3  pemeriksa tidak berkonteks bersih (fork mewarisi konteks penulis);
  J4  peran pemeriksa wajib belum dijalankan;
  J5  berkas laporan pemeriksa tidak ada;
  J6  temuan di laporan tidak memuat pertanyaan.
Batasnya: skrip memercayai catatan orkestrator; ia tidak dapat membuktikan ID yang dicatat benar.

Mencatat (ditolak bila melanggar J2 atau J3):
    python cek_pemisahan.py --folder naskah --catat --bab 1 --peran 04 --tugas tulis --agen <id>
    python cek_pemisahan.py --folder naskah --catat --bab 1 --peran 26 --tugas periksa \\
        --agen <id> --isolasi bersih --berkas ulasan/bab01-konsep.md
Memeriksa:
    python cek_pemisahan.py --folder naskah --bab 1 --wajib 05 10 26

Kode keluar 0 bila sah, 1 bila ada pelanggaran.
"""
from __future__ import annotations

import argparse
import csv
import re
import sys
from datetime import datetime
from pathlib import Path

try:
    import fcntl
except ImportError:  # Windows
    fcntl = None

NAMA = "jejak-agen.csv"
KOLOM = ["waktu", "bab", "peran", "tugas", "agen", "isolasi", "berkas"]
MEMBUAT = {"tulis", "perbaiki"}
TUGAS = sorted(MEMBUAT | {"periksa"})
ISOLASI = ["bersih", "fork", "tanpa-isolasi"]


def nomor(bab) -> str:
    """'bab01', 'bab-01', 'bab01-ml', dan 1 menunjuk bab yang sama."""
    m = re.search(r"\d+", str(bab))
    return str(int(m.group())) if m else str(bab).strip().lower()


def baca(folder: Path) -> list[dict]:
    p = Path(folder) / NAMA
    if not p.exists():
        return []
    with p.open(encoding="utf-8", newline="") as fh:
        return [{k: (r.get(k) or "").strip() for k in KOLOM} for r in csv.DictReader(fh)]


def bentrok(baris: list[dict]) -> list[str]:
    membuat = {r["agen"]: r["peran"] for r in baris if r["tugas"] in MEMBUAT}
    return [f"J2 agen {r['agen']} menulis atau memperbaiki (peran {membuat[r['agen']]}) dan memeriksa "
            f"(peran {r['peran']}) bab yang sama"
            for r in baris if r["tugas"] == "periksa" and r["agen"] in membuat]


def temuan_tanpa_pertanyaan(teks: str) -> list[str]:
    """Temuan '**M1. …**', butir bernomor di '## MINOR', atau '- [ ] [mayor] …' yang tidak memuat '?'."""
    teks = re.sub(r"<!--.*?-->", "", teks, flags=re.S)
    awal = re.compile(r"^(?:\*\*[A-Z]{1,3}-?\d+\.|\s*-\s*\[[ xX]\]\s*\[(?:mayor|minor)\])", re.I)
    blok, kini, minor = [], None, False
    for no, l in enumerate(teks.splitlines(), 1):
        if l.startswith("#"):
            kini, minor = None, bool(re.match(r"#+\s+MINOR\b", l, re.I))
        elif awal.match(l) or (minor and re.match(r"\d+\.\s", l)):
            kini = [no, l]
            blok.append(kini)
        elif kini is not None:
            kini[1] += "\n" + l
    return [f"baris {no}: {isi.strip().splitlines()[0][:60]}" for no, isi in blok if "?" not in isi]


def periksa(folder: Path, bab, wajib=()) -> list[str]:
    folder = Path(folder)
    baris = [r for r in baca(folder) if nomor(r["bab"]) == nomor(bab)]
    if not baris:
        return [f"J1 {NAMA} belum memuat bab {bab}; catat setiap agen dengan cek_pemisahan.py --catat"]
    salah = []
    for r in baris:
        if not r["agen"] or r["tugas"] not in TUGAS:
            salah.append(f"J1 baris peran {r['peran']}: agen kosong atau tugas {r['tugas']!r} tidak dikenal")
    if not any(r["tugas"] == "tulis" for r in baris):
        salah.append("J1 penulis bab belum tercatat (tugas tulis)")
    salah += bentrok(baris)
    cek = [r for r in baris if r["tugas"] == "periksa"]
    # bab lolos bila pemeriksaan TERAKHIR setiap peran berkonteks bersih
    akhir = {r["peran"].upper(): r for r in cek}
    salah += [f"J3 pemeriksa {p}: isolasi '{r['isolasi'] or 'kosong'}', seharusnya bersih"
              for p, r in akhir.items() if r["isolasi"] != "bersih"]
    kurang = [w for w in wajib if w.upper() not in akhir]
    if kurang:
        salah.append("J4 pemeriksa wajib belum dijalankan: " + ", ".join(kurang))
    for p, r in akhir.items():
        lap = folder / r["berkas"]
        if not r["berkas"] or not lap.is_file():
            salah.append(f"J5 laporan pemeriksa {p} tidak ada: {r['berkas'] or '(kosong)'}")
            continue
        for t in temuan_tanpa_pertanyaan(lap.read_text(encoding="utf-8")):
            salah.append(f"J6 {r['berkas']} {t}: temuan tanpa pertanyaan")
    return salah


def wajib_bab(teks: str, selalu, rumus="", kode="") -> list[str]:
    """Pemeriksa rumus wajib bila bab memuat rumus; pemeriksa kode bila bab memuat blok kode."""
    out = list(selalu)
    polos = re.sub(r"^(`{3,}).*?^\1\s*$", "", teks, flags=re.S | re.M)
    if rumus and re.search(r"\$\$|\$[^$\s][^$\n]*\$|\\begin\{(?:equation|align)", polos):
        out.append(rumus)
    if kode and re.search(r"^```+\s*\{?\.?(?:r|python|py|julia|stan)\b", teks, flags=re.M | re.I):
        out.append(kode)
    return out


def catat(folder: Path, baru: dict) -> list[str]:
    folder = Path(folder)
    if baru["tugas"] == "periksa" and baru["isolasi"] == "fork":
        return ["J3 fork mewarisi konteks penulis; jalankan subagen baru"]
    folder.mkdir(parents=True, exist_ok=True)
    p = folder / NAMA
    with p.open("a+", encoding="utf-8", newline="") as fh:
        if fcntl:
            fcntl.flock(fh, fcntl.LOCK_EX)
        sama = [r for r in baca(folder) if nomor(r["bab"]) == nomor(baru["bab"]) and r["agen"] == baru["agen"]]
        salah = bentrok(sama + [baru])
        if salah:
            return salah
        fh.seek(0, 2)
        w = csv.DictWriter(fh, KOLOM)
        if fh.tell() == 0:
            w.writeheader()
        w.writerow(baru)
    return []


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--folder", type=Path, required=True, help="folder naskah/ yang memuat " + NAMA)
    ap.add_argument("--bab", required=True)
    ap.add_argument("--wajib", nargs="*", default=[])
    ap.add_argument("--catat", action="store_true")
    ap.add_argument("--peran")
    ap.add_argument("--tugas", choices=TUGAS)
    ap.add_argument("--agen", help="ID yang dikembalikan alat subagen")
    ap.add_argument("--isolasi", choices=ISOLASI, default="")
    ap.add_argument("--berkas", default="", help="laporan pemeriksa, relatif terhadap --folder")
    a = ap.parse_args()
    if a.catat:
        if not (a.peran and a.tugas and a.agen):
            ap.error("--catat memerlukan --peran, --tugas, dan --agen")
        if a.tugas == "periksa" and not (a.isolasi and a.berkas):
            ap.error("--tugas periksa memerlukan --isolasi dan --berkas")
        salah = catat(a.folder, {"waktu": f"{datetime.now():%Y-%m-%d %H:%M}", "bab": a.bab, "peran": a.peran,
                                 "tugas": a.tugas, "agen": a.agen, "isolasi": a.isolasi, "berkas": a.berkas})
    else:
        salah = periksa(a.folder, a.bab, a.wajib)
    for s in salah:
        print("SALAH:", s)
    if not salah:
        print("tercatat" if a.catat else f"benar: penulis dan pemeriksa bab {a.bab} berbeda agen")
    return 1 if salah else 0


if __name__ == "__main__":
    sys.exit(main())
