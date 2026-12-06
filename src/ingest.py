import os
import argparse
from llama_index.core import Document, VectorStoreIndex, StorageContext, Settings

from rag_utils import get_embed_model, get_pgvector_store


def load_section_documents(data_dir: str) -> list[Document]:
    """
    Membaca seluruh file rujukan (.txt) di folder data/ dan memecahnya berdasarkan
    seksi logis ('=== ... ===') agar setiap aturan dari ke-5 dokumen terindeks utuh.
    """
    docs: list[Document] = []
    if not os.path.isdir(data_dir):
        raise FileNotFoundError(f"Direktori '{data_dir}' tidak ditemukan.")

    for fname in sorted(os.listdir(data_dir)):
        if not fname.lower().endswith(".txt"):
            continue
        fpath = os.path.join(data_dir, fname)
        with open(fpath, "r", encoding="utf-8") as f:
            raw_text = f.read().strip()
        if not raw_text:
            continue

        parts = [p.strip() for p in raw_text.split("=== ") if p.strip()]
        # Jika ada header judul file di atas seksi pertama, gabungkan sebagai konteks pembuka
        file_title = parts[0] if parts and "===" not in parts[0] and len(parts) > 1 else fname

        for part in parts:
            if part == file_title and len(parts) > 1:
                continue
            section_text = f"[Sumber Dokumen: {fname}]\n=== {part}"
            section_header = part.splitlines()[0].replace("===", "").strip()
            docs.append(
                Document(
                    text=section_text,
                    metadata={
                        "source_file": fname,
                        "document_title": file_title,
                        "section": section_header,
                    },
                )
            )
    return docs


def ingest_sops(data_dir: str):
    """Melakukan embedding lokal dan penyimpanan ke PostgreSQL pgvector untuk semua dokumen di data/."""
    Settings.embed_model = get_embed_model()

    print("Menghubungkan ke PostgreSQL Vector Store (pgvector 384-dim)...")
    vector_store = get_pgvector_store()
    storage_context = StorageContext.from_defaults(vector_store=vector_store)

    print(f"Membaca seluruh dokumen rujukan dari direktori '{data_dir}'...")
    documents = load_section_documents(data_dir)
    unique_files = sorted({d.metadata.get("source_file", "") for d in documents})
    print(f"Berhasil memuat {len(documents)} seksi chunk dari {len(unique_files)} dokumen: {unique_files}")

    VectorStoreIndex.from_documents(
        documents,
        storage_context=storage_context,
        show_progress=True,
    )
    print("Ingestion selesai! Seluruh 5 dokumen rujukan berhasil disimpan ke tabel pgvector.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--data_dir", type=str, default="data")
    args = parser.parse_args()

    ingest_sops(args.data_dir)
