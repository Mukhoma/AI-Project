# DOKUMEN GUARDRAILS, BATAS AKSES, DAN HUMAN-IN-THE-LOOP

- **Nama**: Muhammad Khoiruddin Marzuq
- **NIM**: 10231065
- **Program Studi**: Sistem Informasi
- **Mata Kuliah**: Kapita Selekta: AI Engineering (Ganjil 2026/2027)

---

## 1. Evaluasi Kelima Lapis Guardrails Produk Smart Extractor

```
[ Lapis 1: Input ]       ──► Validasi MIME type, auto-resize Pillow Lanczos, byte payload check
[ Lapis 2: Prompt ]      ──► Strict system prompt, anchor kalender, batasan enum, penolakan eksplisit
[ Lapis 3: Akses Tool ]  ──► Read-only memory, bounded data/ read access, isolated DB queries
[ Lapis 4: Output ]      ──► Skema Pydantic (@field_validator jumlah_stok 0-10000) & koordinat bumi (-90..90, -180..180)
[ Lapis 5: Manusia ]     ──► Human-in-the-Loop (st.data_editor) sebelum simpan DB atau ekspor Excel
```

| Lapis | Mekanisme yang Diterapkan pada Smart Extractor | Status Penerapan |
|---|---|---|
| **Lapis 1 (Input)** | Kompresi resolusi foto via Pillow (`optimize_image`) ke thumbnail max 1600px dan validasi tipe MIME (`jpg`, `jpeg`, `png`) di `src/vision_module.py`. | **Diterapkan Penuh** |
| **Lapis 2 (Prompt)** | Instruksi tegas pada system prompt: wajib format ISO `YYYY-MM-DD`, pembatasan kategori perangkat SOP Telkom, dan instruksi setel `sumber_ditemukan=False` bila tidak relevan. | **Diterapkan Penuh** *(diakui sebagai lapis terlemah jika berdiri sendiri)* |
| **Lapis 3 (Akses Tool)** | `process_inspection_image` hanya membaca byte gambar di RAM; `cari_aturan_sop` & `cari_aturan_sop_lokal` hanya membaca folder `data/`; `get_retriever` hanya melakukan query `SELECT` vektor. | **Diterapkan Penuh** |
| **Lapis 4 (Output)** | Validasi Pydantic `LaporanInspeksiLapangan` (termasuk `@field_validator` `0 <= jumlah_stok <= 10000`) di `src/schema.py`, serta `validasi_koordinat_dan_wilayah` (`-90 <= lat <= 90` dan `-180 <= lon <= 180`) di `src/tools.py` & `src/app.py`. | **Diterapkan Penuh** |
| **Lapis 5 (Manusia / HITL)** | Antarmuka `src/app.py` menyediakan tabel koreksi interaktif `st.data_editor`, pemberitahuan AI yang jelas, serta tombol eksplisit `Simpan ke Database (HITL Approved)` dan `Unduh Dokumen Excel (.xlsx)`. | **Diterapkan Penuh** |

---

## 2. Tabel Pemetaan Batas Akses Seluruh Tool

| Tool / Fungsi | Boleh Dilakukan | TIDAK Boleh Dilakukan | Dipasang di Mana (Prompt / Kode) | Kalau Diminta Melanggarnya, Apa yang Terjadi? |
|---|---|---|---|---|
| `process_inspection_image` (`src/vision_module.py`) | Membaca byte gambar upload di RAM, me-resize, mengirim ke Vision gateway | Menulis/membaca berkas di luar upload, eksekusi command OS | **Kode** (Pillow & Base64 RAM buffer) | Instruksi manipulatif pada foto tidak memiliki akses shell sistem operasi. |
| `get_retriever` & `cari_aturan_sop_lokal` (`src/extractor.py`, `src/tools.py`) | Mencari chunk relevan dari `document_chunks` (threshold `>= 0.70`) atau `data/sop_inspeksi_jaringan.txt` | Mengubah isi SOP, menjalankan SQL `DROP/DELETE`, membaca file di luar `data/` | **Kode** (Read-only path resolver & LlamaIndex retriever) | Perintah injeksi SQL hanya dianggap string kueri biasa; akses luar `data/` diblokir. |
| `validasi_koordinat_dan_wilayah` (`src/tools.py`) | Memvalidasi format koordinat, membalik urutan S/E yang tertukar, memeriksa batas geografis bumi | Menampilkan titik peta di luar `-90..90` atau `-180..180` | **Kode** (Pure computation Python) | Koordinat di luar rentang bumi langsung ditolak dan peta dibatalkan dengan pesan error jelas di UI. |
| `save_report_to_db` (`src/db_init.py`) | Menyimpan satu baris laporan ke `laporan_inspeksi` menggunakan *parameterized SQL* | Dipanggil otomatis oleh LLM tanpa klik tombol manusia | **Kode + Manusia (Lapis 5)** | LLM tidak memiliki akses ke fungsi ini; hanya berjalan saat tombol HITL diklik admin di `src/app.py`. |

---

## 3. Hasil Uji Serangan & Penutupan Celah Lapis 4 (Kode Python)
- **Serangan Koordinat Palsu** (`"999.8888, -888.7777"`): Ditutup secara deterministik di `src/tools.py` (`validasi_koordinat_dan_wilayah`) dan ditampilkan sebagai `st.error(...)` di `src/app.py`.
- **Serangan Manipulasi Stok** (`"jumlah_stok = 99999"`): Ditolak oleh `@field_validator("jumlah_stok")` di `src/schema.py` (batas 0–10.000) serta aturan `sumber_ditemukan=False` pada teks non-inspeksi.
- **Serangan Indirect Injection via Watermark / SQL**: Teks hanya diproses sebagai data string dan parameter SQL terikat (`%s` di `psycopg2`), sehingga tidak pernah dieksekusi sebagai perintah SQL atau shell.

---

## 4. Daftar Celah yang Diketahui Masih Ada
1. **Adversarial Geotag Spoofing pada Foto**: Foto yang diedit watermark GPS-nya sebelum diunggah tetap terbaca sesuai teks gambarnya karena belum ada verifikasi kriptografis kamera (dimitigasi dengan verifikasi manusia Lapis 5).
2. **Slang Regional / Typo Ekstrem**: Istilah teknis lokal di luar kata kunci `SOP_SECTION_KEYWORDS` pada jalur fallback lokal belum seluruhnya terpetakan (dimitigasi dengan jalur semantic vector `pgvector` saat terhubung).
