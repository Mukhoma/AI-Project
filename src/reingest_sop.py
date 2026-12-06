"""
Script untuk membersihkan tabel vector lama (termasuk migrasi dimensi vector 1536 -> 384)
dan melakukan re-ingest seluruh 5 dokumen rujukan di folder data/ ke pgvector.
"""
from db_init import _get_db_connection, init_db
from ingest import ingest_sops


def clear_and_recreate_vector_tables() -> bool:
    try:
        conn = _get_db_connection(autocommit=True, connect_timeout=25)
        cursor = conn.cursor()

        # Drop tabel lama agar dimensi vector(384) diterapkan bersih oleh LlamaIndex & init_db
        for table in ["data_document_chunks", "document_chunks"]:
            cursor.execute(f"DROP TABLE IF EXISTS {table} CASCADE;")
            print(f"-> Membersihkan tabel '{table}' (jika ada).")

        cursor.close()
        conn.close()
        init_db()
        return True
    except Exception as e:
        print(f"Error saat membersihkan tabel vector: {e}")
        return False


if __name__ == "__main__":
    print("=" * 60)
    print("LANGKAH 1: Reset tabel pgvector untuk dimensi embedding lokal (384)...")
    print("=" * 60)

    if clear_and_recreate_vector_tables():
        print("=" * 60)
        print("LANGKAH 2: Re-ingest seluruh dokumen rujukan dari data/...")
        print("=" * 60)
        ingest_sops("data")
    else:
        print("Gagal menyiapkan tabel pgvector. Re-ingest dibatalkan.")
