import os
import json
import psycopg2
from dotenv import load_dotenv
from rag_utils import EMBED_DIM


def _get_db_connection(autocommit: bool = False, connect_timeout: int = 25):
    """Membuka koneksi PostgreSQL menggunakan DATABASE_URL dari .env."""
    load_dotenv()
    db_url = os.getenv("DATABASE_URL")
    if not db_url:
        raise ValueError("DATABASE_URL belum diatur di file .env.")
    conn = psycopg2.connect(db_url, connect_timeout=connect_timeout)
    conn.autocommit = autocommit
    return conn


def _ensure_reports_table_schema(cursor) -> None:
    """Memastikan tabel laporan_inspeksi dan seluruh kolom terbarunya tersedia."""
    create_reports_table = """
    CREATE TABLE IF NOT EXISTS laporan_inspeksi (
        id SERIAL PRIMARY KEY,
        tanggal_inspeksi DATE NOT NULL,
        koordinat_lokasi VARCHAR(255) NOT NULL,
        kategori_produk VARCHAR(100) NOT NULL,
        jumlah_stok INTEGER NOT NULL,
        penjelasan_kalkulasi_tanggal TEXT,
        indikator_lampu_atau_redaman TEXT,
        kondisi_fisik_kabel TEXT,
        status_kepatuhan_sop VARCHAR(255),
        sumber_ditemukan BOOLEAN DEFAULT TRUE,
        sumber_sop_dirujuk JSONB,
        kutipan_bukti_input TEXT,
        catatan_tambahan TEXT,
        created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP
    );
    """
    cursor.execute(create_reports_table)

    migration_columns = [
        "ADD COLUMN IF NOT EXISTS penjelasan_kalkulasi_tanggal TEXT",
        "ADD COLUMN IF NOT EXISTS indikator_lampu_atau_redaman TEXT",
        "ADD COLUMN IF NOT EXISTS kondisi_fisik_kabel TEXT",
        "ADD COLUMN IF NOT EXISTS status_kepatuhan_sop VARCHAR(255)",
        "ADD COLUMN IF NOT EXISTS sumber_ditemukan BOOLEAN DEFAULT TRUE",
        "ADD COLUMN IF NOT EXISTS sumber_sop_dirujuk JSONB",
        "ADD COLUMN IF NOT EXISTS kutipan_bukti_input TEXT",
    ]
    for alter_clause in migration_columns:
        cursor.execute(f"ALTER TABLE laporan_inspeksi {alter_clause};")


def init_db():
    """Menginisialisasi ekstensi pgvector serta membuat/memperbarui tabel laporan_inspeksi dan document_chunks."""
    try:
        conn = _get_db_connection(autocommit=True)
        cursor = conn.cursor()

        print("Connecting to cloud database and initializing schemas...")

        cursor.execute("CREATE EXTENSION IF NOT EXISTS vector;")
        print("-> Verified/Enabled pgvector extension.")

        _ensure_reports_table_schema(cursor)
        print("-> Verified/Updated 'laporan_inspeksi' table for structured extracted data.")

        create_chunks_table = f"""
        CREATE TABLE IF NOT EXISTS document_chunks (
            id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
            document_id VARCHAR(255),
            text TEXT NOT NULL,
            metadata JSONB,
            embedding vector({EMBED_DIM})
        );
        """
        cursor.execute(create_chunks_table)
        print("-> Created 'document_chunks' table with pgvector support.")

        cursor.close()
        conn.close()
        print("Database initialization complete.")

    except Exception as e:
        print(f"An error occurred during database initialization: {e}")


def save_report_to_db(report_data: dict) -> tuple[bool, str]:
    """
    Menyimpan satu laporan terstruktur yang sudah disetujui manusia (HITL)
    ke tabel laporan_inspeksi di PostgreSQL, termasuk migrasi kolom otomatis bila belum ada.
    """
    try:
        conn = _get_db_connection(autocommit=False, connect_timeout=8)
        cursor = conn.cursor()

        _ensure_reports_table_schema(cursor)

        insert_sql = """
        INSERT INTO laporan_inspeksi (
            tanggal_inspeksi,
            koordinat_lokasi,
            kategori_produk,
            jumlah_stok,
            penjelasan_kalkulasi_tanggal,
            indikator_lampu_atau_redaman,
            kondisi_fisik_kabel,
            status_kepatuhan_sop,
            sumber_ditemukan,
            sumber_sop_dirujuk,
            kutipan_bukti_input,
            catatan_tambahan
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
        RETURNING id;
        """

        sumber_list = report_data.get("sumber_sop_dirujuk") or []
        if isinstance(sumber_list, str):
            sumber_list = [s.strip() for s in sumber_list.split(",") if s.strip()]

        cursor.execute(
            insert_sql,
            (
                str(report_data.get("tanggal_inspeksi")),
                str(report_data.get("koordinat_lokasi", "TIDAK DITEMUKAN")),
                str(report_data.get("kategori_produk", "Lainnya")),
                int(report_data.get("jumlah_stok", 1)),
                report_data.get("penjelasan_kalkulasi_tanggal"),
                report_data.get("indikator_lampu_atau_redaman"),
                report_data.get("kondisi_fisik_kabel"),
                report_data.get("status_kepatuhan_sop"),
                bool(report_data.get("sumber_ditemukan", True)),
                json.dumps(sumber_list, ensure_ascii=False),
                report_data.get("kutipan_bukti_input"),
                report_data.get("catatan_tambahan"),
            ),
        )
        new_id = cursor.fetchone()[0]
        conn.commit()
        cursor.close()
        conn.close()
        return True, f"Laporan berhasil disimpan ke PostgreSQL (ID #{new_id})."
    except Exception as e:
        return False, f"Gagal menyimpan ke PostgreSQL: {str(e)}"


def fetch_saved_reports(limit: int = 50) -> tuple[bool, list[dict], str]:
    """
    Mengambil daftar riwayat laporan inspeksi yang tersimpan pada tabel laporan_inspeksi.
    """
    try:
        conn = _get_db_connection(autocommit=True, connect_timeout=8)
        cursor = conn.cursor()

        _ensure_reports_table_schema(cursor)

        cursor.execute(
            """
            SELECT
                id,
                tanggal_inspeksi,
                kategori_produk,
                jumlah_stok,
                koordinat_lokasi,
                indikator_lampu_atau_redaman,
                kondisi_fisik_kabel,
                status_kepatuhan_sop,
                catatan_tambahan,
                created_at
            FROM laporan_inspeksi
            ORDER BY created_at DESC, id DESC
            LIMIT %s;
            """,
            (limit,),
        )
        col_names = [desc[0] for desc in cursor.description]
        rows = [dict(zip(col_names, row)) for row in cursor.fetchall()]
        cursor.close()
        conn.close()
        return True, rows, ""
    except Exception as e:
        return False, [], f"Tidak dapat memuat riwayat dari PostgreSQL: {str(e)}"


if __name__ == "__main__":
    init_db()
