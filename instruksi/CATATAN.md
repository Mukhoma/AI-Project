# LOG PERUBAHAN VERSI SYSTEM PROMPT

| Versi | Tanggal | Yang Diubah | Alasan | Efek yang Terlihat |
|---|---|---|---|---|
| **v1.0** | 28/09/2026 | System prompt awal 6 bagian dasar | Fondasi ekstraksi awal Blok B | Berhasil pada input ideal; namun gagal pada kata ganti waktu relatif dan tetap memaksakan ekstraksi pada input non-inspeksi |
| **v2.0** | 29/09/2026 | Penambahan anchor kalender dan token penolakan | Menangani edge case teknisi lapangan dan menangkal input sampah | Input non-inspeksi berhasil ditolak, kata ganti waktu relatif terkonversi tepat |
| **v3.0** | 05/10/2026 | Integrasi skema Pydantic (`LaporanInspeksiLapangan`) melalui Instructor, penambahan enum pembatas kategori dan field bukti kalkulasi | Menerapkan Structured Output ketat di level kompilasi kode | Output 100% konsisten mengikuti skema JSON Pydantic, tipe data divalidasi otomatis tanpa backtick markdown |
