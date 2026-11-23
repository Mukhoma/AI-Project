# Smart Extractor: Otomatisasi Ekstraksi Laporan Inspeksi Lapangan Berbasis Multimodal RAG

[![Python](https://img.shields.io/badge/Python-3.11%20%7C%203.14-blue.svg)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/UI-Streamlit-FF4B4B.svg)](https://streamlit.io/)
[![LlamaIndex](https://img.shields.io/badge/RAG-LlamaIndex-purple.svg)](https://www.llamaindex.ai/)
[![Pydantic](https://img.shields.io/badge/Validation-Pydantic%20v2-green.svg)](https://docs.pydantic.dev/)
[![OpenRouter](https://img.shields.io/badge/Gateway-OpenRouter-6C5CE7.svg)](https://openrouter.ai/)
[![PostgreSQL](https://img.shields.io/badge/VectorDB-pgvector-336791.svg)](https://github.com/pgvector/pgvector)

Sistem rekayasa kecerdasan buatan (*AI Engineering*) terpadu yang mentransformasikan **foto fisik ber-watermark** dan **catatan lapangan tidak terstruktur** dari teknisi infrastruktur jaringan telekomunikasi (Telkom) menjadi **data terstruktur baku berformat JSON dan tabel spreadsheet**. 

Sistem ini diperkuat oleh arsitektur **Multimodal Vision**, **Grounding RAG (Retrieval-Augmented Generation)** terhadap dokumen Standar Operasional Prosedur (SOP) resmi, validasi skema ketat menggunakan **Pydantic + Instructor**, serta perlindungan keamanan **Guardrails Berlapis** dengan kendali manusia (*Human-in-the-Loop*).

---

## Identitas Proyek
- **Mata Kuliah**: Kapita Selekta: AI Engineering (2 SKS) — Semester Ganjil 2026/2027
- **Pengembang**: Muhammad Khoiruddin Marzuq (NIM: `10231065`)
- **Program Studi**: Sistem Informasi
- **Dosen Pengampu**: Aidil Saputra Kirsan, S.ST., M.Tr.Kom.
- **Topik Blok**: Blok A (Fondasi) $\rightarrow$ Blok B (Kendali) $\rightarrow$ Blok C (Grounding) $\rightarrow$ Blok D (Agentic & Guardrails)

---

## Latar Belakang & Persoalan Riil

Dalam kegiatan pemeliharaan infrastruktur jaringan telekomunikasi di lapangan (FTTH, kabel fiber optik, dan perangkat aktif/pasif):
1. **Pencatatan Non-Standar**: Teknisi mengirimkan laporan via aplikasi pesan instan (WhatsApp/Telegram) dengan bahasa informal, singkatan lokal, kata ganti hari relatif (*"kemarin sore"*, *"kamis minggu lalu"*), dan format titik koordinat GPS yang sering tertukar atau tidak beraturan.
2. **Foto Ber-watermark Tanpa Terbaca Otomatis**: Informasi penting (waktu, geotag GPS, alamat) menyatu di dalam watermark foto kamera lapangan bersama objek fisik perangkat (modem, router, splitter, kabel drop, lampu indikator).
3. **Kendala Cara Konvensional**: 
   - Admin operasional harus menyalin data satu per satu ke lembar kerja (*spreadsheet*), lambat dan rentan salah ketik angka koordinat.
   - Sistem berbasis aturan kaku (*RegEx*) gagal menangani ragam bahasa natural teknisi.
   - Model bahasa biasa tanpa grounding rentan berhalusinasi mengarang aturan spesifikasi perangkat.

---

## Solusi & Fitur Utama

```
                     ARSITEKTUR SMART EXTRACTOR
                     
   [Foto Lapangan Multi-Upload]              [Catatan Teks Lapangan Bebas]
               │                                           │
               ▼                                           │
   ┌───────────────────────┐                               │
   │  Vision Module (AI)   │                               │
   │  - Kompresi Pillow    │                               │
   │  - OCR Watermark GPS  │                               │
   │  - Deteksi Fisik/LOS  │                               │
   └───────────┬───────────┘                               │
               │                                           │
               └───────────────►[ Teks Terpadu ]◄──────────┘
                                       │
                                       ▼
                         ┌───────────────────────────┐
                         │   LlamaIndex RAG Engine   │◄───► [pgvector DB /
                         │   - Semantic Retrieval    │       SOP Jaringan]
                         │   - Top-3 SOP Chunks      │
                         └─────────────┬─────────────┘
                                       │
                                       ▼
                         ┌───────────────────────────┐
                         │   Instructor + Pydantic   │
                         │   - Anchor Date Calendar  │
                         │   - Strict Schema Enum    │
                         │   - 3-Step Error Handling │
                         └─────────────┬─────────────┘
                                       │
                    ┌──────────────────┴──────────────────┐
                    ▼                                     ▼
        [Guardrails Lapis 4: Kode]             [Guardrails Lapis 5: HITL]
        - Range GPS (-90<=lat<=90)             - Review Interaktif Streamlit
        - Render Peta Geospasial               - Ekspor Excel Resmi (.xlsx)
```

### 1. Multimodal Vision Processing (`vision_module.py`)
- Menerima batch unggahan multi-foto sekaligus (JPG, PNG).
- Mengompresi dan me-resize gambar menggunakan algoritma Lanczos (maksimal 1600px) untuk menghemat kuota token tanpa mengorbankan keterbacaan teks watermark.
- Membaca metadata geotag, alamat, dan tanggal dari watermark foto.
- Mengidentifikasi perangkat fisik dan indikator lampu (LOS, PON, Power) dengan auto-fallback 4 model Vision (Gemma, Llama Vision, Gemini Flash).

### 2. Grounding RAG terhadap SOP Telekomunikasi (`extractor.py` & `ingest.py`)
- Di-grounding langsung ke dokumen Standar Operasional Prosedur (SOP) Inspeksi Jaringan Telkom ([data/sop_inspeksi_jaringan.txt](data/sop_inspeksi_jaringan.txt)).
- Menggunakan **LlamaIndex** dan basis data vektor **PostgreSQL (pgvector)** di cloud Supabase.
- Dilengkapi **Dual-path Fallback Cerdas**: jika koneksi vector cloud terbatas, sistem otomatis membaca seksi SOP lokal yang relevan berdasarkan kata kunci perangkat.
- Menolak menjawab secara tegas jika aturan teknis tidak tercantum di dalam SOP.

### 3. Ekstraksi Terstruktur & Kalibrasi Waktu (`schema.py`)
- Penegakan skema objek Pydantic `LaporanInspeksiLapangan` melalui **Instructor**:
  - `penjelasan_kalkulasi_tanggal`: Logika penalaran *Chain-of-Thought (CoT)* pencocokan waktu relatif terhadap anchor kalender hari ini.
  - `tanggal_inspeksi`: Format tanggal baku ISO 8601 (`YYYY-MM-DD`).
  - `koordinat_lokasi`: Titik latitude dan longitude desimal yang tervalidasi.
  - `kategori_produk`: Pembatasan enum resmi (`Modem`, `Router`, `Access Point`, `Switch`, `ODP/ODC`, `Lainnya`).
  - `jumlah_stok`: Jumlah unit fisik (default 1 sesuai Aturan Umum SOP).
  - `indikator_lampu_atau_redaman`: Status lampu indikator atau nilai redaman optik OPM (dBm).
  - `kondisi_fisik_kabel`: Kebersihan konektor SC, tekukan kabel drop, port interface.
  - `status_kepatuhan_sop`: Klasifikasi kesesuaian otomatis (*Normal*, *Gangguan: LOS Merah*, *Warning: Redaman > -25 dBm*).

### 4. Guardrails Berlapis & Human-in-the-Loop (`docs/guardrails.md`)
- **Lapis 1 (Input)**: Validasi tipe MIME dan kompresi memori RAM buffer.
- **Lapis 2 (Prompt)**: Batasan system prompt dan larangan spekulasi.
- **Lapis 3 (Akses Tool)**: Tool dibatasi *read-only* (tidak memiliki hak DDL/DML hapus basis data atau eksekusi shell).
- **Lapis 4 (Output)**: Validasi tipe data Pydantic dan filter koordinat absolut di level kode Python (`-90 <= lat <= 90` dan `-180 <= lon <= 180`).
- **Lapis 5 (Manusia)**: Data wajib ditinjau manusia melalui antarmuka web sebelum disahkan/diekspor ke Excel.

### 5. Antarmuka Interaktif Streamlit (`app.py`)
- Popup modal dialog animasi spinner dan progress bar saat menganalisis multi-foto.
- Visualisasi peta interaktif (`st.map`) dengan parser koordinat cerdas yang mampu mendeteksi format lintang/bujur terbalik.
- Banner dinamis status kepatuhan SOP Telkom (info biru untuk normal, peringatan oranye untuk anomali).
- Fitur ekspor langsung ke dokumen **Microsoft Excel (.xlsx)** dengan styling tabel otomatis.

---

## Tech Stack

| Komponen | Teknologi | Keterangan |
|---|---|---|
| **Bahasa Pemrograman** | Python 3.11 – 3.14 | Runtime utama |
| **User Interface** | Streamlit | Antarmuka dashboard web reaktif |
| **RAG Framework** | LlamaIndex | Orkestrasi retrieval dan chunking |
| **Vector Database** | PostgreSQL + pgvector (Supabase) | Penyimpanan embedding dokumen SOP |
| **LLM Gateway** | OpenRouter API | Akses terpadu ke berbagai foundation model |
| **Foundation Models** | Google Gemma 2 / Gemma 4, Meta Llama 3.3 70B, Llama 3.2 Vision, Gemini 2.0 Flash | Ekstraksi teks & analisis foto multimodal |
| **Validasi Skema** | Pydantic v2 & Instructor | Penegakan structured output |
| **Image Processing** | Pillow (PIL) | Kompresi dan resizing foto lapangan |
| **Export Engine** | Pandas & OpenPyXL | Pembuatan laporan spreadsheet Excel |

---

## Struktur Direktori Proyek

```
AI/
├── .env.example                # Template kredensial API dan database
├── .gitignore                  # Filter keamanan berkas rahasia (.env, cache)
├── docker-compose.yml          # Konfigurasi container opsional
├── README.md                   # Dokumentasi utama proyek
├── requirements.txt            # Daftar pustaka dependensi Python
│
├── data/
│   └── sop_inspeksi_jaringan.txt   # Dokumen rujukan resmi SOP Jaringan Telkom
│
├── src/
│   ├── app.py                  # Antarmuka dashboard web utama (Streamlit)
│   ├── extractor.py            # Engine ekstraksi data RAG + Instructor Pydantic
│   ├── vision_module.py        # Modul Vision AI untuk analisis foto multi-unggah
│   ├── schema.py               # Skema class data Pydantic (standar SOP Telkom)
│   ├── tools.py                # Tool validasi geospasial dan pembaca SOP lokal
│   ├── db_init.py              # Inisialisasi ekstensi pgvector dan tabel database
│   ├── ingest.py               # Script chunking dan embedding SOP ke pgvector
│   └── reingest_sop.py         # Script pembersihan dan re-ingest dokumen SOP baru
│
├── docs/
│   ├── Modul/                  # Modul ajar mingguan resmi (00 s.d. 06)
│   ├── Lampiran/               # Template rubrik, bank soal, dan lembar tema
│   └── guardrails.md           # Dokumen kajian keamanan dan 5 lapis guardrails
│
└── pengumpulan/                # Berkas arsip pengumpulan tugas mingguan (<NIM>-m<XX>.zip)
    ├── 10231065-m01.zip s.d. 10231065-m13.zip
    └── 10231065-m<XX>/         # Folder sumber tiap minggu (catatan-proses.md, artefak, bukti/)
```

---

## Panduan Instalasi & Menjalankan Sistem

### 1. Prasyarat Sistem
- Python 3.11 atau versi lebih baru (mendukung Python 3.14 via `uv` / standard python).
- Akses internet untuk koneksi gateway OpenRouter dan Supabase.

### 2. Kloning Repositori & Instalasi Dependensi
```powershell
# Masuk ke direktori proyek
cd d:\Kampus\AI

# Instal seluruh dependensi
pip install -r requirements.txt
# Atau jika menggunakan uv:
# uv pip install -r requirements.txt
```

### 3. Konfigurasi Kredensial Lingkungan (`.env`)
Salin file `.env.example` menjadi `.env`, lalu masukkan kunci API Anda:
```env
OPENROUTER_API_KEY=sk-or-v1-xxxxxxxxxxxxxxxxxxxxxxxx
OPENROUTER_BASE_URL=https://openrouter.ai/api/v1
DATABASE_URL=postgresql://username:password@host:5432/postgres
```

### 4. Inisialisasi Basis Data Vektor (Opsional / Sekali Saja)
Untuk mengaktifkan ekstensi `pgvector` dan memasukkan dokumen SOP ke basis data cloud:
```powershell
python src/db_init.py
python src/ingest.py
```
*(Catatan: Jika koneksi basis data awan tidak aktif, sistem memiliki mekanisme fallback otomatis untuk membaca SOP lokal dari folder `data/` tanpa kendala).*

### 5. Menjalankan Aplikasi Web
Jalankan antarmuka Streamlit:
```powershell
streamlit run src/app.py
```
Aplikasi akan terbuka otomatis di browser Anda pada alamat: `http://localhost:8501`.

---

## Contoh Pengujian & Alur Kerja

1. **Input Foto**: Unggah 1 atau beberapa foto dokumentasi lapangan (misal foto tiang ODP atau modem ONT yang memiliki watermark tanggal dan koordinat).
2. **Proses Vision**: Klik tombol **"Proses Foto Massal dengan Vision AI"**. Sistem akan memunculkan modal dialog animasi, memproses gambar, dan mengisi kotak teks catatan secara otomatis.
3. **Ekstraksi Terstruktur**: Klik tombol **"Ekstrak Data Terstruktur"**.
   - Sistem menarik konteks SOP terkait dari database vektor.
   - LLM memvalidasi input terhadap kalender dan skema Pydantic.
4. **Hasil**:
   - Ringkasan metrik kategori perangkat, jumlah unit, dan tanggal muncul di atas.
   - Banner status kepatuhan SOP Telkom langsung memberi tahu apakah perangkat dalam kondisi normal atau membutuhkan penanganan gangguan.
   - Peta visualisasi titik lokasi GPS terbit secara akurat.
   - Cuplikan dokumen SOP rujukan dapat diperiksa pada bagian ekspander.
   - Klik **"Unduh Dokumen Excel (.xlsx)"** untuk mengunduh laporan berformat spreadsheet resmi.

---

## Lisensi & Integritas Akademik
Proyek ini dikembangkan untuk memenuhi capaian pembelajaran mata kuliah **Kapita Selekta: AI Engineering**, Program Studi Sistem Informasi, Institut Teknologi Kalimantan (ITK). Seluruh data dokumen yang digunakan bersifat data sintetis/publik dan bebas dari data pribadi riil (*PII-free*).
