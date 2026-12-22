"""Uji mandiri untuk skrip skill buku-praktikum."""
from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "buku-praktikum" / "scripts"
FIXTURE = Path(__file__).resolve().parent / "fixtures" / "proyek-contoh"
HAS_R = shutil.which("Rscript") is not None


def run(script: str, *args, cwd: Path | None = None) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(SCRIPTS / script), *map(str, args)],
                          capture_output=True, text=True, cwd=cwd, timeout=600)


# ------------------------------------------------------------------ cek_turunan.py
def test_turunan_benar_lolos_simbolik(tmp_path):
    f = tmp_path / "t.txt"
    f.write_text(
        "simbol: mu: real\nsimbol: n: integer, positive\nindeks: x\n"
        "langkah: Sum((x[i] - mu)**2, (i, 1, n))\n"
        "langkah: Sum(x[i]**2, (i, 1, n)) - 2*mu*Sum(x[i], (i, 1, n)) + n*mu**2 | jabarkan\n",
        encoding="utf-8")
    p = run("cek_turunan.py", f, "--json")
    assert p.returncode == 0, p.stdout
    status = [e["status"] for e in json.loads(p.stdout)[0]["langkah"]]
    assert status == ["AWAL", "SIMBOLIK-OK"]


def test_turunan_salah_ditolak_dengan_titik_pembantah(tmp_path):
    f = tmp_path / "t.txt"
    f.write_text("simbol: a, b: real\nlangkah: (a + b)**2\nlangkah: a**2 + b**2\n", encoding="utf-8")
    p = run("cek_turunan.py", f, "--json")
    assert p.returncode == 1
    last = json.loads(p.stdout)[0]["langkah"][-1]
    assert last["status"] == "GAGAL" and "titik pembantah" in last["catatan"]


def test_persamaan_mengkuadratkan_menambah_akar(tmp_path):
    f = tmp_path / "t.txt"
    f.write_text("simbol: a: real\npersamaan: 2*a - 4 = 0\npersamaan: a = 2\npersamaan: a**2 = 4\n",
                 encoding="utf-8")
    p = run("cek_turunan.py", f, "--json")
    st = [e["status"] for e in json.loads(p.stdout)[0]["langkah"]]
    assert st == ["AWAL", "SIMBOLIK-OK", "GAGAL"]


def test_persamaan_faktor_memuat_besaran_dicari_ditolak(tmp_path):
    f = tmp_path / "t.txt"
    f.write_text("simbol: b0, b1, x, y, n: real\ntak-diketahui: b0, b1\n"
                 "persamaan: n*y - n*b0 - n*b1*x = 0\npersamaan: b0 = y + b1*x\n", encoding="utf-8")
    p = run("cek_turunan.py", f, "--json")
    assert json.loads(p.stdout)[0]["langkah"][-1]["status"] == "GAGAL"


def test_manual_dan_sintaks(tmp_path):
    f = tmp_path / "t.txt"
    f.write_text("manual: E[X] = mu | definisi\nlangkah: ((\n", encoding="utf-8")
    p = run("cek_turunan.py", f, "--json")
    st = [e["status"] for e in json.loads(p.stdout)[0]["langkah"]]
    assert st == ["MANUAL", "GALAT-SINTAKS"] and p.returncode == 1


# ------------------------------------------------------------------ cek_istilah.py
NASKAH_ISTILAH = """---
title: uji
---
Setiap variabel diamati, lalu peubah lain dihitung. Data diinstall dulu.

Kita memakai *bootstrap*, lalu bootstrap tanpa huruf miring. Struktur disimpan sebagai *array*.
Fungsi *likelihood* (kemungkinan) dipakai. Nilai *varians* dicetak miring. Galat baku (*standard error*)
dihitung, lalu galat (*error*) model diasumsikan normal.

```{r}
sebaran <- 1  # kata di kode tidak diperiksa
```

Rumus $x_{sebaran}$ dan kode `sebaran` juga tidak diperiksa.
"""


def test_istilah_mendeteksi_temuan(tmp_path):
    f = tmp_path / "bab.qmd"
    f.write_text(NASKAH_ISTILAH, encoding="utf-8")
    p = run("cek_istilah.py", f, "--json")
    found = json.loads(p.stdout)
    kode = {(x["kode"], x["pesan"].split("'")[1]) for x in found}
    assert ("K1", "peubah") in kode
    assert ("K3", "bootstrap") in kode
    assert ("K2", "array") in kode
    assert ("K4", "varians") in kode
    assert ("K5", "diinstall") in kode
    assert not any("sebaran" in x["pesan"] for x in found), "kode dan rumus harus diabaikan"
    assert not any(x["kode"] == "K6" and "'galat'" in x["pesan"] for x in found), \
        "galat di dalam 'galat baku' tidak boleh dihitung sebagai kemunculan pertama 'galat'"
    assert p.returncode == 1


def test_istilah_naskah_bersih_lolos(tmp_path):
    f = tmp_path / "bab.qmd"
    f.write_text("Setiap variabel diamati dan rata-rata dihitung. Struktur disimpan sebagai *array* (larik).\n",
                 encoding="utf-8")
    p = run("cek_istilah.py", f)
    assert p.returncode == 0, p.stdout


# ------------------------------------------------------------------ jalankan_kode.py
NASKAH_KODE = """Teks.

```{python}
x = 41
```

```{python}
x + 1
```

```{python}
#| error: true
raise ValueError("diharapkan")
```

```{python}
#| eval: false
import modul_tidak_ada
```

````markdown
```{python}
raise RuntimeError("blok di dalam contoh markdown tidak boleh dijalankan")
```
````
"""


def test_jalankan_kode_python(tmp_path):
    f = tmp_path / "bab.qmd"
    f.write_text(NASKAH_KODE, encoding="utf-8")
    p = run("jalankan_kode.py", f, "--json")
    assert p.returncode == 0, p.stdout
    blocks = json.loads(p.stdout)["berkas"][str(f)]
    assert [b["status"] for b in blocks] == ["OK", "OK", "GALAT DIHARAPKAN", "DILEWATI"]
    assert blocks[1]["output"].strip() == "42", "sesi harus berlanjut antarblok"


def test_jalankan_kode_galat_tak_terduga(tmp_path):
    f = tmp_path / "bab.qmd"
    f.write_text("```{python}\n1/0\n```\n", encoding="utf-8")
    p = run("jalankan_kode.py", f, "--json")
    assert p.returncode == 1
    assert "ZeroDivisionError" in json.loads(p.stdout)["berkas"][str(f)][0]["error"]


@pytest.mark.skipif(not HAS_R, reason="Rscript tidak tersedia")
def test_jalankan_kode_r(tmp_path):
    f = tmp_path / "bab.qmd"
    f.write_text("```{r}\nx <- c(1, 2, 3)\n```\n\n```{r}\nmean(x)\nas.integer('a')\n```\n", encoding="utf-8")
    p = run("jalankan_kode.py", f, "--json")
    blocks = json.loads(p.stdout)["berkas"][str(f)]
    assert p.returncode == 0
    assert "[1] 2" in blocks[1]["output"] and blocks[1]["warnings"]


# ------------------------------------------------------------------ init_naskah.py + cek_gerbang.py
def test_init_dan_gerbang_templat_kosong_gagal(tmp_path):
    p = run("init_naskah.py", "--root", tmp_path, "--judul", "Uji")
    assert p.returncode == 0
    run("init_naskah.py", "--root", tmp_path, "--bab-baru", "1")
    for rel in ("00-brief.md", "01-literatur.md", "02-rancangan.md", "glosarium.csv", "_quarto.yml",
                "harness/STATE.md", "harness/gerbang.json", "03-kerangka/bab-01.md", "bab/bab-01.qmd"):
        assert (tmp_path / "naskah" / rel).exists(), rel
    p = run("cek_gerbang.py", "--root", tmp_path, "--lewati-perintah")
    assert p.returncode == 1
    for g in ("G0 GAGAL", "G1 GAGAL", "G2 GAGAL", "G3 GAGAL"):
        assert g in p.stdout
    assert "pertanyaan pemandu kosong" in p.stdout


def test_init_tidak_menimpa(tmp_path):
    run("init_naskah.py", "--root", tmp_path)
    brief = tmp_path / "naskah" / "00-brief.md"
    brief.write_text("isi pengguna", encoding="utf-8")
    run("init_naskah.py", "--root", tmp_path)
    assert brief.read_text(encoding="utf-8") == "isi pengguna"


def _proyek(tmp_path) -> Path:
    dst = tmp_path / "proyek"
    shutil.copytree(FIXTURE, dst)
    return dst


def test_gerbang_proyek_contoh_lolos(tmp_path):
    proj = _proyek(tmp_path)
    p = run("cek_gerbang.py", "--root", proj, "--gerbang", "G0", "G1", "G2", "G3", "G4", "G6", "G7", "G8")
    assert p.returncode == 0, p.stdout
    assert "GAGAL" not in p.stdout


@pytest.mark.skipif(not HAS_R, reason="Rscript tidak tersedia")
def test_gerbang_kode_proyek_contoh(tmp_path):
    proj = _proyek(tmp_path)
    p = run("cek_gerbang.py", "--root", proj, "--gerbang", "G5")
    assert p.returncode == 0, p.stdout


def test_gerbang_menangkap_kesalahan(tmp_path):
    proj = _proyek(tmp_path)
    n = proj / "naskah"
    bab = n / "bab" / "bab-01.qmd"
    bab.write_text(bab.read_text(encoding="utf-8").replace("[@casella2002]", "[@casella2002; @fiktif2020]")
                   .replace("pengamatan menjadi", "pengamatan dan setiap peubah menjadi"), encoding="utf-8")
    ul = n / "ulasan" / "bab-01.md"
    ul.write_text(ul.read_text(encoding="utf-8").replace("- [x] [mayor]", "- [ ] [mayor]"), encoding="utf-8")
    lit = n / "01-literatur.md"
    lit.write_text(lit.read_text(encoding="utf-8").replace("| TERVERIFIKASI |", "| DIUSULKAN |"), encoding="utf-8")
    with (n / "turunan" / "bab-01-jumlah.txt").open("a", encoding="utf-8") as fh:
        fh.write("langkah: Sum(x[i]**2, (i, 1, n)) + n*mu**2 | salah\n")
    p = run("cek_gerbang.py", "--root", proj, "--gerbang", "G1", "G3", "G4", "G6", "G7", "G8")
    assert p.returncode == 1
    for g in ("G1 GAGAL", "G3 GAGAL", "G4 GAGAL", "G6 GAGAL", "G7 GAGAL", "G8 GAGAL"):
        assert g in p.stdout, g
    assert "fiktif2020" in p.stdout


# ------------------------------------------------------------------ adaptasi dari buku-ajar
def test_cek_rumus_menolak_dan_meloloskan(tmp_path):
    buruk = tmp_path / "buruk.qmd"
    buruk.write_text("$\\beta$ diestimasi dengan kuadrat terkecil.\n", encoding="utf-8")
    p = run("cek_rumus.py", buruk, "--json")
    assert p.returncode == 1
    assert any(t["kode"] == "R1" for t in json.loads(p.stdout)["temuan"])
    baik = tmp_path / "baik.qmd"
    baik.write_text("Rata-rata sampel didefinisikan sebagai\n$$\n\\bar x = \\frac{1}{n}\\sum_{i=1}^{n} x_i,\n$$\n"
                    "dengan $n$ menyatakan ukuran sampel dan $x_i$ menyatakan nilai amatan ke-$i$.\n", encoding="utf-8")
    p = run("cek_rumus.py", baik, "--json")
    assert p.returncode == 0, p.stdout
    assert json.loads(p.stdout)["warning"] == 0, p.stdout


def test_gerbang_g4_aturan_adaptasi(tmp_path):
    proj = tmp_path / "p"
    shutil.copytree(FIXTURE, proj)
    cfg_path = proj / "naskah" / "harness" / "gerbang.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    cfg.update({"angka_inline": True, "lebar_kode_maks": 40})
    cfg_path.write_text(json.dumps(cfg), encoding="utf-8")
    bab = proj / "naskah" / "bab" / "bab-01.qmd"
    t = bab.read_text(encoding="utf-8")
    t = t.replace("## Rata-rata sampel", "## Apa itu rata-rata sampel?")
    t = t.replace("## Rangkuman", "## Pertanyaan Sokratik")
    t = t.replace("Akibatnya, rata-rata", "Seperti pada Persamaan (1), rata-rata")
    t = t.replace("x <- c(812, 945, 1020, 760, 1105)", "x <- c(812, 945, 1020, 760, 1105, 999, 888, 777)")
    bab.write_text(t, encoding="utf-8")
    p = run("cek_gerbang.py", "--root", proj, "--gerbang", "G4")
    assert p.returncode != 0
    for frasa in ("Nama teknik pengajaran", "bukan kalimat tanya", "'persamaan' huruf kecil",
                  "Struktur bab", "kode inline", "Baris kode"):
        assert frasa in p.stdout, (frasa, p.stdout)


# ------------------------------------------------------------------ U1, U2, U4, U5 (0.3.0)
def _set_cfg(proj: Path, **kw) -> None:
    cfg_path = proj / "naskah" / "harness" / "gerbang.json"
    cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
    cfg.update(kw)
    cfg_path.write_text(json.dumps(cfg), encoding="utf-8")


KUNCI_BAIK = """# Kunci jawaban Bab 1

### Tugas 1

**Ringkasan soal.** Hitung rata-rata sampel.

**Pembahasan.** Jumlahkan lalu bagi dengan $n$.

> **Jawaban akhir:** rata-rata sampel 928,4.

| Kriteria | Skor |
|---|---|
| Langkah benar | 6 |
| Interpretasi | 4 |

### Tugas 2

**Pembahasan.** Bandingkan dua sampel.

> **Jawaban akhir:** rata-rata berbeda karena sampelnya berbeda.

```r
skor <- c(5, 3, 2)
stopifnot(sum(skor) == 10)
```
"""


def _proyek_kunci(tmp_path) -> Path:
    proj = _proyek(tmp_path)
    bab = proj / "naskah" / "bab" / "bab-01.qmd"
    bab.write_text(bab.read_text(encoding="utf-8").replace(
        "## Rangkuman", "## Tugas praktikum\n\n1. Hitung rata-rata sampel.\n2. Bandingkan dua sampel.\n\n## Rangkuman"),
        encoding="utf-8")
    (proj / "naskah" / "kunci").mkdir()
    (proj / "naskah" / "kunci" / "bab-01.qmd").write_text(KUNCI_BAIK, encoding="utf-8")
    _set_cfg(proj, kunci_jawaban=True)
    return proj


def test_gk_kunci_lengkap_lolos(tmp_path):
    proj = _proyek_kunci(tmp_path)
    p = run("cek_gerbang.py", "--root", proj, "--gerbang", "GK", "--bab", "1")
    assert p.returncode == 0, p.stdout


def test_gk_menangkap_kunci_cacat(tmp_path):
    proj = _proyek_kunci(tmp_path)
    k = proj / "naskah" / "kunci" / "bab-01.qmd"
    k.write_text(KUNCI_BAIK.replace("| Interpretasi | 4 |", "| Interpretasi | 3 |")
                 .replace("> **Jawaban akhir:** rata-rata berbeda", "Rata-rata berbeda"), encoding="utf-8")
    (proj / "naskah" / "kunci" / "temuan-soal.md").write_text(
        "| Bab | Soal | Masalah | Status |\n|---|---|---|---|\n| 1 | 2 | data kurang | Terbuka |\n", encoding="utf-8")
    p = run("cek_gerbang.py", "--root", proj, "--gerbang", "GK", "--bab", "1")
    assert p.returncode == 1
    for frasa in ("tugas 1: 9", "Jawaban akhir", "Temuan soal"):
        assert frasa in p.stdout, (frasa, p.stdout)


def test_gg_tahap_gaya(tmp_path):
    proj = _proyek(tmp_path)
    _set_cfg(proj, tahap_gaya=True)
    p = run("cek_gerbang.py", "--root", proj, "--gerbang", "GG", "--bab", "1")
    assert p.returncode == 1 and "gaya-bab-01.md belum ada" in p.stdout, p.stdout
    bab = proj / "naskah" / "bab" / "bab-01.qmd"
    bab.write_text(bab.read_text(encoding="utf-8") + "\nAnda dapat mengulang langkah ini.\n", encoding="utf-8")
    p = run("cek_gerbang.py", "--root", proj, "--gerbang", "GG", "--bab", "1")
    assert "Tanpa 'Anda'" in p.stdout and "1×" in p.stdout, p.stdout


def test_gg_nonaktif_tidak_menghalangi(tmp_path):
    proj = _proyek(tmp_path)
    p = run("cek_gerbang.py", "--root", proj, "--gerbang", "GG", "GK", "--bab", "1")
    assert p.returncode == 0, p.stdout


def test_istilah_terlarang_g4(tmp_path):
    proj = _proyek(tmp_path)
    _set_cfg(proj, istilah_terlarang=[{"pola": r"\bestimasi area kecil\b", "saran": "pendugaan area kecil"}])
    bab = proj / "naskah" / "bab" / "bab-01.qmd"
    bab.write_text(bab.read_text(encoding="utf-8").replace(
        "## Rangkuman", "Gagasan ini dipakai juga dalam estimasi area kecil.\n\n## Rangkuman"), encoding="utf-8")
    p = run("cek_gerbang.py", "--root", proj, "--gerbang", "G4")
    assert p.returncode == 1 and "pendugaan area kecil" in p.stdout, p.stdout


def test_g9_terbit_butuh_editor(tmp_path):
    proj = _proyek(tmp_path)
    _set_cfg(proj, terbit=True)
    p = run("cek_gerbang.py", "--root", proj, "--gerbang", "G9", "--lewati-perintah")
    assert "editor-penerbitan.md belum ada" in p.stdout, p.stdout


def test_init_keputusan_dan_kunci(tmp_path):
    run("init_naskah.py", "--root", tmp_path)
    n = tmp_path / "naskah"
    assert (n / "KEPUTUSAN.md").exists()
    cfg = json.loads((n / "harness" / "gerbang.json").read_text(encoding="utf-8"))
    assert cfg["sapaan"] == "kita" and cfg["kunci_jawaban"] is False
    cfg.update({"kunci_jawaban": True, "tahap_gaya": True})
    (n / "harness" / "gerbang.json").write_text(json.dumps(cfg), encoding="utf-8")
    run("init_naskah.py", "--root", tmp_path, "--bab-baru", 2)
    for rel in ("kunci/bab-02.qmd", "kunci/temuan-soal.md", "ulasan/gaya-bab-02.md"):
        assert (n / rel).exists(), rel
    # templat telaah gaya belum berisi tindak lanjut nyata → GG belum lolos
    p = run("cek_gerbang.py", "--root", tmp_path, "--gerbang", "GG", "--bab", "2")
    assert "Tindak lanjut" in p.stdout


# ------------------------------------------------------------------ model per peran (0.4.0)
SKILL_DIR = ROOT / "buku-praktikum"
AGEN_DIR = SKILL_DIR / "claude-agents"
sys.path.insert(0, str(SCRIPTS))
import cek_agen  # noqa: E402


def test_claude_agents_frontmatter_sah():
    berkas = sorted(AGEN_DIR.glob("buku-praktikum-*.md"))
    assert berkas
    for b in berkas:
        fm = cek_agen.frontmatter(b.read_text(encoding="utf-8"))
        assert fm is not None, b.name
        assert fm["name"] == b.stem and fm["description"].endswith(".")
        assert fm["model"] in {"opus", "sonnet", "haiku", "fable"}, b.name
        assert set(fm) <= {"name", "description", "model", "tools"}, b.name
    p = run("cek_agen.py")
    assert p.returncode == 0, p.stdout


def test_setiap_peran_punya_pasangan_agen():
    peran = {p.stem for p in (SKILL_DIR / "agents").glob("a*.md")} - {"a0-orkestrator"}
    pasangan = {b.stem.removeprefix("buku-praktikum-") for b in AGEN_DIR.glob("buku-praktikum-*.md")}
    assert peran == pasangan
    assert {"a2v-verifikator-klaim", "a11v-pemeriksa-kunci"} <= pasangan


def test_tabel_model_a0_sama_dengan_claude_agents():
    """Tabel "Pilih model per peran" di A0 dan frontmatter claude-agents tidak boleh menyimpang."""
    teks = (SKILL_DIR / "agents" / "a0-orkestrator.md").read_text(encoding="utf-8")
    tabel = dict(re.findall(r"^\| (A\d+v?) [^|]*\| \*\*(\w+)\*\*", teks, re.M))
    assert len(tabel) == 17
    for b in AGEN_DIR.glob("buku-praktikum-*.md"):
        kode = "A" + b.stem.removeprefix("buku-praktikum-a").split("-")[0]
        assert tabel[kode] == cek_agen.frontmatter(b.read_text(encoding="utf-8"))["model"], b.name


def _salin_agen(tmp_path) -> Path:
    d = tmp_path / "agents"
    shutil.copytree(AGEN_DIR, d)
    return d


def test_model_tidak_sah_ditolak(tmp_path):
    d = _salin_agen(tmp_path)
    f = d / "buku-praktikum-a7-verifikator-matematis.md"
    f.write_text(f.read_text(encoding="utf-8").replace("model: opus", "model: gpt-4"), encoding="utf-8")
    p = run("cek_agen.py", "--folder", d)
    assert p.returncode == 1 and "gpt-4" in p.stdout


def test_cek_agen_menolak_pasangan_hilang_dan_frontmatter_rusak(tmp_path):
    d = _salin_agen(tmp_path)
    (d / "buku-praktikum-a11v-pemeriksa-kunci.md").unlink()
    f = d / "buku-praktikum-a5-penulis.md"
    f.write_text(f.read_text(encoding="utf-8").replace("name: buku-praktikum-a5-penulis", "nama salah"),
                 encoding="utf-8")
    p = run("cek_agen.py", "--folder", d)
    assert p.returncode == 1
    assert "a11v-pemeriksa-kunci.md: 0 pasangan" in p.stdout and "a5-penulis.md: frontmatter" in p.stdout


def test_init_pasang_agen_menyalin(tmp_path):
    run("init_naskah.py", "--root", tmp_path)
    assert not (tmp_path / ".claude").exists()      # bawaan: tidak dipasang
    p = run("init_naskah.py", "--root", tmp_path, "--pasang-agen")
    assert p.returncode == 0, p.stderr
    tujuan = tmp_path / ".claude" / "agents"
    sumber = sorted(b.name for b in AGEN_DIR.glob("*.md"))
    assert sorted(b.name for b in tujuan.glob("*.md")) == sumber
    for nama in sumber:
        assert (tujuan / nama).read_bytes() == (AGEN_DIR / nama).read_bytes()
    assert run("cek_agen.py", "--folder", tujuan).returncode == 0
    # tidak menimpa tanpa --force
    (tujuan / sumber[0]).write_text("lokal", encoding="utf-8")
    run("init_naskah.py", "--root", tmp_path, "--pasang-agen")
    assert (tujuan / sumber[0]).read_text(encoding="utf-8") == "lokal"


# ------------------------------------------------------------------ GD, GP, telaah dengan pertanyaan
TEMUAN_BAIK = ("- [x] [mayor] [definisi] 1.1 (baris 9): \"rata-rata\".\n  Tanya: rata-rata sampel atau populasi?\n"
               "  Bukti: casella2002.\n  Usulan: tulis rata-rata sampel.\n")
KONSEP_BAIK = ("# Konsep\n\n## Definisi\n\n| Baris | Konsep | Definisi | Sumber dan lokasi | Status |\n|---|---|---|---|---|\n"
               "| 9 | rata-rata sampel | jumlah dibagi n | Casella 2002, Def. 5.2.2 | COCOK |\n\n"
               "## Temuan\n\n" + TEMUAN_BAIK + "\n## Putusan\n\nPutusan: LOLOS\n")


def _catat(n: Path, peran: str, tugas: str, agen: str, berkas: str = "", isolasi: str = "bersih"):
    x = ["--isolasi", isolasi, "--berkas", berkas] if tugas == "periksa" else []
    return run("cek_pemisahan.py", "--folder", n, "--catat", "--bab", 1, "--peran", peran, "--tugas", tugas,
               "--agen", agen, *x)


def _proyek_terpisah(tmp_path) -> Path:
    proj = _proyek(tmp_path)
    n = proj / "naskah"
    _set_cfg(proj, periksa_konsep=True, pemisahan_agen=True)
    (n / "ulasan" / "konsep-bab-01.md").write_text(KONSEP_BAIK, encoding="utf-8")
    (n / "ulasan" / "bab-01.md").write_text("## Temuan\n\n" + TEMUAN_BAIK + "\nPutusan: LOLOS\n", encoding="utf-8")
    (n / "ulasan" / "kode-bab-01.md").write_text("Putusan: LOLOS\n", encoding="utf-8")
    assert _catat(n, "A5", "tulis", "ag-1").returncode == 0
    for peran, agen, berkas in (("A6", "ag-2", "ulasan/kode-bab-01.md"), ("A7", "ag-3", "laporan/rumus-bab-01.md"),
                                ("A8", "ag-4", "ulasan/bab-01.md"), ("A15", "ag-5", "ulasan/konsep-bab-01.md")):
        assert _catat(n, peran, "periksa", agen, berkas).returncode == 0
    return proj


def test_gd_gp_lolos(tmp_path):
    p = run("cek_gerbang.py", "--root", _proyek_terpisah(tmp_path), "--gerbang", "GD", "GP")
    assert p.returncode == 0, p.stdout


def test_gd_menolak_definisi_salah_dan_tanpa_sumber(tmp_path):
    proj = _proyek_terpisah(tmp_path)
    f = proj / "naskah" / "ulasan" / "konsep-bab-01.md"
    f.write_text(KONSEP_BAIK.replace("Casella 2002, Def. 5.2.2 | COCOK |", " | COCOK |\n| 12 | nilai-p | peluang H0 benar | ASA 2016 | SALAH |"),
                 encoding="utf-8")
    p = run("cek_gerbang.py", "--root", proj, "--gerbang", "GD")
    assert p.returncode == 1 and "Tidak ada definisi SALAH: nilai-p" in p.stdout
    assert "sumber dan lokasinya: rata-rata sampel" in p.stdout


def test_catat_menolak_pembuat_sebagai_pemeriksa(tmp_path):
    n = _proyek_terpisah(tmp_path) / "naskah"
    sebelum = (n / "jejak-agen.csv").read_text(encoding="utf-8")
    p = _catat(n, "A7", "periksa", "ag-1", "laporan/rumus-bab-01.md")
    assert p.returncode == 1 and "J2" in p.stdout
    p = _catat(n, "A5", "perbaiki", "ag-5")     # pemeriksa konsep tidak boleh memperbaiki
    assert p.returncode == 1 and "J2" in p.stdout
    p = _catat(n, "A7", "periksa", "ag-9", "laporan/rumus-bab-01.md", isolasi="fork")
    assert p.returncode == 1 and "J3" in p.stdout
    assert (n / "jejak-agen.csv").read_text(encoding="utf-8") == sebelum


def test_gp_menangkap_pelanggaran(tmp_path):
    proj = _proyek_terpisah(tmp_path)
    j = proj / "naskah" / "jejak-agen.csv"
    baris = [l for l in j.read_text(encoding="utf-8").splitlines() if ",A7," not in l]
    j.write_text("\n".join(baris) + "\nx,01,A9,perbaiki,ag-4,,\n", encoding="utf-8")
    f = proj / "naskah" / "ulasan" / "konsep-bab-01.md"
    f.write_text(KONSEP_BAIK.replace("populasi?", "populasi."), encoding="utf-8")
    p = run("cek_gerbang.py", "--root", proj, "--gerbang", "GP")
    assert p.returncode == 1
    for kode in ("J2 agen ag-4", "J4 pemeriksa wajib belum dijalankan: A7", "J6"):
        assert kode in p.stdout, (kode, p.stdout)


def test_gp_gagal_tanpa_jejak_dan_tanpa_isolasi(tmp_path):
    proj = _proyek_terpisah(tmp_path)
    n = proj / "naskah"
    _catat(n, "A8", "periksa", "ag-7", "ulasan/bab-01.md", isolasi="tanpa-isolasi")
    p = run("cek_gerbang.py", "--root", proj, "--gerbang", "GP")
    assert p.returncode == 1 and "J3 pemeriksa A8" in p.stdout
    (n / "jejak-agen.csv").unlink()
    p = run("cek_gerbang.py", "--root", proj, "--gerbang", "GP")
    assert p.returncode == 1 and "J1" in p.stdout


def test_proyek_baru_mengaktifkan_gd_gp(tmp_path):
    run("init_naskah.py", "--root", tmp_path)
    run("init_naskah.py", "--root", tmp_path, "--bab-baru", 1)
    cfg = json.loads((tmp_path / "naskah" / "harness" / "gerbang.json").read_text(encoding="utf-8"))
    assert cfg["periksa_konsep"] and cfg["pemisahan_agen"]
    p = run("cek_gerbang.py", "--root", tmp_path, "--gerbang", "GD", "GP", "--bab", 1)
    assert "GD GAGAL" in p.stdout and "GP GAGAL" in p.stdout
