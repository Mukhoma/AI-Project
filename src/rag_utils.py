"""
Utilitas Bersama RAG: Embedding Lokal Berbasis Domain Telekomunikasi + Koneksi pgvector.
Menghilangkan ketergantungan pada API embedding berbayar (bebas HTTP 402)
serta menyatukan konfigurasi PGVectorStore untuk ingest dan retrieval.
"""

import hashlib
import os
import re
from typing import Any, List
from urllib.parse import urlparse

import numpy as np
from dotenv import load_dotenv
from llama_index.core.base.embeddings.base import BaseEmbedding
from llama_index.vector_stores.postgres import PGVectorStore

EMBED_DIM = 384

# Ekspansi sinonim domain telekomunikasi & tata kelola TI agar retrieval vektor
# tetap mengenali padanan istilah teknis Indonesia–Inggris.
DOMAIN_CONCEPT_EXPANSIONS: dict[str, list[str]] = {
    "modem": ["modem", "ont", "onu", "gpon", "cpe", "huawei", "zte", "hg8245", "f609", "los", "pon"],
    "router": ["router", "cisco", "mikrotik", "routing", "core", "distribusi", "gateway", "ospf", "bgp"],
    "access_point": ["access", "point", "ap", "wifi", "wifi.id", "unifi", "hotspot", "rssi", "poe", "mimo", "wireless"],
    "switch": ["switch", "catalyst", "vlan", "stp", "spanning", "tree", "trunk", "uplink", "port"],
    "odp_fiber": ["odp", "odc", "splitter", "fiber", "optik", "redaman", "opm", "loss", "dbm", "pigtail", "splice", "tray", "ftth"],
    "seojk_risiko": ["seojk", "risiko", "audit", "integritas", "dual-control", "anomali", "kredensial"],
    "cobit_ops": ["cobit", "dss01", "pemantauan", "indikator", "cpu", "memori", "utilitas", "inventaris"],
    "itil_aset": ["itil", "itam", "aset", "insiden", "register", "dampak", "layanan"],
}


def _tokenize_with_expansion(text: str) -> list[str]:
    """Menokenisasi teks, menambahkan char 3-gram dan ekspansi konsep domain."""
    clean = re.sub(r"[^\w\.\-]+", " ", text.lower())
    words = [w for w in clean.split() if len(w) >= 2]
    tokens = list(words)

    # Bigram untuk frasa seperti "access point", "lampu los", "fiber optik"
    for i in range(len(words) - 1):
        tokens.append(f"{words[i]}_{words[i + 1]}")

    # Character 3-gram & 4-gram berbobot ringan untuk variasi morfologi Indonesia
    for w in words:
        if len(w) >= 4:
            for n in (3, 4):
                for j in range(len(w) - n + 1):
                    tokens.append(f"c{n}:{w[j:j + n]}")

    # Ekspansi konsep domain
    word_set = set(words)
    for concept, triggers in DOMAIN_CONCEPT_EXPANSIONS.items():
        if any(t in word_set for t in triggers):
            tokens.extend([f"concept:{concept}"] * 4)

    return tokens


class LocalTelkomEmbedding(BaseEmbedding):
    """
    Embedding lokal deterministik berdimensi 384 untuk LlamaIndex + pgvector.
    Berjalan murni di CPU dengan NumPy (Rp 0,-, tanpa API eksternal).
    """

    model_name: str = "local-telkom-domain-hash-384"

    def __init__(self, **kwargs: Any):
        super().__init__(embed_batch_size=32, **kwargs)

    @classmethod
    def class_name(cls) -> str:
        return "LocalTelkomEmbedding"

    def _embed_text(self, text: str) -> List[float]:
        vec = np.zeros(EMBED_DIM, dtype=np.float32)
        tokens = _tokenize_with_expansion(text)
        if not tokens:
            return vec.tolist()

        counts: dict[str, int] = {}
        for tok in tokens:
            counts[tok] = counts.get(tok, 0) + 1

        for tok, tf in counts.items():
            digest = hashlib.blake2b(tok.encode("utf-8"), digest_size=8).digest()
            idx = int.from_bytes(digest[:4], "little") % EMBED_DIM
            sign = 1.0 if (digest[4] & 1) == 0 else -1.0
            if tok.startswith("c3:") or tok.startswith("c4:"):
                base_weight = 0.15
            elif tok.startswith("concept:"):
                base_weight = 2.2
            else:
                base_weight = 1.4
            vec[idx] += sign * base_weight * (1.0 + float(np.log1p(tf)))

        norm = float(np.linalg.norm(vec))
        if norm > 0:
            vec = vec / norm
        return vec.tolist()

    def _get_query_embedding(self, query: str) -> List[float]:
        return self._embed_text(query)

    def _get_text_embedding(self, text: str) -> List[float]:
        return self._embed_text(text)

    async def _aget_query_embedding(self, query: str) -> List[float]:
        return self._embed_text(query)

    async def _aget_text_embedding(self, text: str) -> List[float]:
        return self._embed_text(text)


def get_embed_model() -> LocalTelkomEmbedding:
    """Mengembalikan instance model embedding lokal yang digunakan bersama oleh ingest dan retrieval."""
    return LocalTelkomEmbedding()


def get_pgvector_store() -> PGVectorStore:
    """Membangun PGVectorStore terhubung ke PostgreSQL/Supabase menggunakan DATABASE_URL."""
    load_dotenv()
    db_url_str = os.getenv("DATABASE_URL")
    if not db_url_str:
        raise ValueError("DATABASE_URL belum diatur di file .env")

    parsed_url = urlparse(db_url_str)
    return PGVectorStore.from_params(
        database=parsed_url.path[1:],
        host=parsed_url.hostname,
        password=parsed_url.password,
        port=parsed_url.port or 5432,
        user=parsed_url.username,
        table_name="document_chunks",
        embed_dim=EMBED_DIM,
    )
