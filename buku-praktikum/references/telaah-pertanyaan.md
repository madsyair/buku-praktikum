# Telaah dengan pertanyaan (metode bersama semua pemeriksa)

Berkas ini mengikat A2v, A6, A7, A8, A11v, A14, A15, dan telaah A12. Metodenya diadaptasi dari skill buku-ajar. "Sokratik" dan "Feynman" hanya label internal; keduanya tidak ditulis di naskah atau di teks pengganti (G4).

Pertanyaan menuntun penulis menemukan sendiri letak masalahnya. Bukti menjaga agar pertanyaan itu tidak kabur. Keduanya selalu ada.

## Langkah

1. **Baca artefak dari berkas** sebagai mahasiswa sasaran di brief.
2. **Tulis satu kalimat inti per subbab** hanya dari naskah. Bila tidak dapat disusun, itu temuan.
3. **Interogasi** dengan enam jenis pertanyaan:

   | Jenis | Pertanyaan |
   |---|---|
   | klarifikasi | Apa arti istilah, lambang, argumen fungsi, atau angka ini? |
   | asumsi | Anggapan apa yang dipakai, dan apakah disebut? |
   | alasan | Mengapa begitu, dan dari mana hasilnya? Ulangi "mengapa" sampai dua tingkat. |
   | sudut pandang | Apa bedanya dengan cara, fungsi, atau definisi lain? |
   | implikasi | Apa yang boleh dan tidak boleh disimpulkan dari keluaran ini? |
   | batas | Kapan tidak berlaku, dan salah paham apa yang lazim? |

4. **Saring.** Laporkan pertanyaan yang tidak terjawab dan dibutuhkan pembaca untuk melanjutkan, setelah memeriksa paragraf lain dan bab terdahulu. Kesalahan yang terbukti (rumus, definisi, kode, angka) **selalu** dilaporkan, juga dalam bentuk pertanyaan yang menghadapkan kesalahan itu dengan buktinya.
5. Jangan mencari-cari temuan. Sebut juga bagian yang diperiksa dan tidak bermasalah.

Setiap peran cukup menginterogasi hal yang menjadi tugasnya.

## Format temuan

```text
- [ ] [mayor|minor] [jenis celah] letak (baris): "kutipan pendek".
  Tanya: pertanyaan yang belum terjawab atau yang menghadapkan kesalahan?
  Bukti: sumber dan lokasinya, penurunan ulang, atau kode dan keluarannya.
  Usulan: teks atau kode pengganti siap tempel.
```

- **mayor**: isi salah, atau pembaca sasaran salah paham atau tidak dapat melanjutkan. **minor**: tersendat, tetapi masih dipahami.
- Jenis celah: `istilah`, `definisi`, `lompatan`, `rumus`, `kode`, `interpretasi`, `asumsi`, `sumber`, `alur`, `fitur`.
- Temuan tanpa tanda tanya ditolak GP. Tingkat dan bukti ditulis terang; pertanyaan tidak dipakai untuk mengaburkan kesalahan.
- Jangan mengarang sumber, angka, atau keluaran. Yang tidak dapat diperiksa ditulis **belum terverifikasi**.

Contoh:

> - [ ] [mayor] [rumus] 2.3 (baris 118): "Var(X+Y) = Var(X) + Var(Y)".
>   Tanya: syarat apa tentang X dan Y yang membuat suku kovariansnya nol, dan di mana pembaca diberi tahu?
>   Bukti: penurunan ulang memberi Var(X) + Var(Y) + 2Cov(X, Y).
>   Usulan: tambahkan "karena X dan Y saling bebas, Cov(X, Y) = 0" sebelum baris itu.

## Menutup temuan

Penulis (A5) menjawab setiap temuan dengan *diperbaiki* (lokasi) atau *tidak diterapkan* (bukti), lalu mencentangnya. **Pemeriksa**, bukan penulis, yang menilai jawaban itu pada putaran berikutnya dan menulis putusan.
