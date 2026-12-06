"""
Modul Tool Eksternal untuk Smart Extractor Lapangan.
Menyediakan validasi koordinat geospasial (Guardrails Lapis 4) dan pembacaan SOP terstruktur (read-only).
"""

import os
import re
from typing import Any, Dict

# Pemetaan judul seksi SOP terhadap kata kunci identifikasi perangkat (menggunakan word-boundary regex)
SOP_SECTION_KEYWORDS: dict[str, list[str]] = {
    "modem": [
        "modem", "ont", "onu", "gpon", "cpe", "huawei", "zte", "hg8245", "f609", "los", "pon"
    ],
    "router": [
        "router", "cisco", "mikrotik", "routing", "core", "distribusi", "gateway", "ospf", "bgp"
    ],
    "access point": [
        "access point", "ap", "wifi", "wifi.id", "unifi", "hotspot", "rssi", "poe", "mimo"
    ],
    "switch": [
        "switch", "catalyst", "managed switch", "unmanaged switch", "layer 2", "layer 3", "vlan", "stp", "spanning tree"
    ],
    "odp": [
        "odp", "odc", "splitter", "fiber", "optik", "redaman", "opm", "optical loss", "pigtail", "splice", "tray"
    ],
}

# Pemetaan 4 dokumen rujukan pendamping di folder data/ (melengkapi 5 dokumen lingkup K=12)
SUPPLEMENTAL_REF_KEYWORDS: dict[str, list[str]] = {
    "ref_02_seojk_manajemen_risiko_ti.txt": [
        "seojk", "manajemen risiko", "audit trail", "dual-control", "kredensial", "integritas data"
    ],
    "ref_03_cobit2019_dss01_operasional.txt": [
        "cobit", "dss01", "cpu", "memori", "utilitas", "utilisasi", "uplink", "suhu rak", "inventaris"
    ],
    "ref_04_panduan_pemeliharaan_fiber_optik.txt": [
        "fiber", "optik", "ftth", "opm", "redaman", "los", "sc/upc", "sc/apc", "konektor", "tekukan", "bend radius"
    ],
    "ref_05_itil4_insiden_dan_aset.txt": [
        "itil", "itam", "insiden", "register aset", "dampak layanan"
    ],
}


def _resolve_data_path(filename: str) -> str:
    """Mencari berkas di folder data/ relatif terhadap lokasi skrip atau root kerja."""
    candidates = [
        os.path.join(os.path.dirname(__file__), "..", "data", filename),
        os.path.join(os.path.dirname(__file__), "data", filename),
        os.path.join(os.getcwd(), "data", filename),
    ]
    for path in candidates:
        if os.path.exists(path):
            return os.path.abspath(path)
    return ""


def _contains_keyword(text_lower: str, keyword: str) -> bool:
    """Memeriksa kecocokan kata kunci dengan batas kata (word boundary) agar tidak salah cocok substring."""
    pattern = rf"(?<!\w){re.escape(keyword)}(?!\w)"
    return re.search(pattern, text_lower) is not None


def validasi_koordinat_dan_wilayah(koordinat_str: str) -> Dict[str, Any]:
    """
    Memvalidasi string koordinat GPS, mendeteksi urutan lintang/bujur terbalik,
    menerapkan penolakan Guardrail Lapis 4 untuk angka di luar rentang bumi
    (-90 <= lat <= 90, -180 <= lon <= 180).

    Kapan TIDAK boleh dipakai:
    Jangan dipakai jika teks tidak memuat angka desimal koordinat geografis.
    Batas akses: Pure computation / read-only di memori.
    """
    if not koordinat_str or koordinat_str.strip().upper() == "TIDAK DITEMUKAN":
        return {
            "status": "not_found",
            "pesan": "Koordinat desimal (lat, lon) tidak ditemukan dalam laporan ini.",
            "valid": False,
            "lat": None,
            "lon": None,
        }

    try:
        parts = re.findall(r"(-?\d+\.\d+)\s*°?\s*([SNEW]?)", koordinat_str, re.IGNORECASE)
        if len(parts) < 2:
            return {
                "status": "not_found",
                "pesan": "Koordinat desimal (lat, lon) tidak ditemukan dalam laporan ini.",
                "valid": False,
                "lat": None,
                "lon": None,
            }

        val1, dir1 = float(parts[0][0]), parts[0][1].upper()
        val2, dir2 = float(parts[1][0]), parts[1][1].upper()

        if dir1 == "S":
            val1 = -abs(val1)
        elif dir1 == "N":
            val1 = abs(val1)
        elif dir1 == "W":
            val1 = -abs(val1)
        elif dir1 == "E":
            val1 = abs(val1)

        if dir2 == "S":
            val2 = -abs(val2)
        elif dir2 == "N":
            val2 = abs(val2)
        elif dir2 == "W":
            val2 = -abs(val2)
        elif dir2 == "E":
            val2 = abs(val2)

        # Penentuan urutan Latitude vs Longitude
        if dir1 in ["N", "S"] or dir2 in ["E", "W"]:
            lat, lon = val1, val2
        elif dir1 in ["E", "W"] or dir2 in ["N", "S"]:
            lat, lon = val2, val1
        elif abs(val1) > 90 and abs(val2) <= 90:
            lon, lat = val1, val2
        elif abs(val2) > 90 and abs(val1) <= 90:
            lon, lat = val2, val1
        else:
            lat, lon = val1, val2

        # Guardrail Lapis 4: Tolak nilai di luar batas geografis bumi yang sah
        if not (-90.0 <= lat <= 90.0 and -180.0 <= lon <= 180.0):
            return {
                "status": "error",
                "pesan": (
                    f"Koordinat ditolak Guardrail Lapis 4: nilai di luar rentang geografis bumi yang valid "
                    f"(Lat={lat}, Lon={lon})."
                ),
                "valid": False,
                "lat": None,
                "lon": None,
            }

        return {
            "status": "success",
            "pesan": "Koordinat valid.",
            "valid": True,
            "lat": round(lat, 6),
            "lon": round(lon, 6),
        }
    except Exception as e:
        return {
            "status": "error",
            "pesan": f"Kegagalan parsing koordinat: {str(e)}",
            "valid": False,
            "lat": None,
            "lon": None,
        }


def cari_aturan_sop_lokal(messy_report: str) -> list[str]:
    """
    Mencari seksi relevan dari seluruh 5 dokumen rujukan di folder data/
    (sop_inspeksi_jaringan.txt serta ref_02 s.d. ref_05) menggunakan pencocokan
    batas kata (word-boundary) dan isolasi judul seksi.

    Mengembalikan daftar seksi bertag [Sumber Dokumen: <nama_file>]. Jika tidak ada
    perangkat atau istilah teknis jaringan/tata kelola yang cocok, mengembalikan [].
    """
    sop_file_path = _resolve_data_path("sop_inspeksi_jaringan.txt")
    if not sop_file_path:
        return []

    data_dir = os.path.dirname(sop_file_path)
    lower_report = messy_report.lower()

    with open(sop_file_path, "r", encoding="utf-8") as f:
        sop_content = f.read()

    sections = [s.strip() for s in sop_content.split("=== ") if s.strip()]
    general_section = None
    matched_device_sections: list[str] = []

    for sec in sections:
        sec_clean = f"[Sumber Dokumen: sop_inspeksi_jaringan.txt]\n=== {sec}"
        header_lower = sec.splitlines()[0].lower()

        if "aturan umum" in header_lower:
            general_section = sec_clean
            continue

        for section_key, keywords in SOP_SECTION_KEYWORDS.items():
            if section_key in header_lower and any(_contains_keyword(lower_report, kw) for kw in keywords):
                matched_device_sections.append(sec_clean)
                break

    # Cari kecocokan pada 4 dokumen rujukan pendamping (SEOJK, COBIT, Fiber Optik, ITIL 4)
    matched_ref_sections: list[str] = []
    for ref_filename, ref_keywords in SUPPLEMENTAL_REF_KEYWORDS.items():
        ref_path = os.path.join(data_dir, ref_filename)
        if not os.path.exists(ref_path):
            continue
        if any(_contains_keyword(lower_report, kw) for kw in ref_keywords):
            with open(ref_path, "r", encoding="utf-8") as rf:
                ref_raw = rf.read().strip()
            ref_parts = [p.strip() for p in ref_raw.split("=== ") if p.strip()]
            for part in ref_parts:
                # Lewati baris pembuka judul jika ada seksi isi setelahnya
                if len(ref_parts) > 1 and part == ref_parts[0]:
                    continue
                matched_ref_sections.append(f"[Sumber Dokumen: {ref_filename}]\n=== {part}")

    if matched_device_sections or matched_ref_sections:
        results: list[str] = []
        if general_section:
            results.append(general_section)
        results.extend(matched_device_sections)
        results.extend(matched_ref_sections)
        return results

    if any(_contains_keyword(lower_report, kw) for kw in ["inspeksi", "perangkat jaringan", "telkom"]):
        return [general_section] if general_section else []

    return []


def cari_aturan_sop(kategori: str) -> Dict[str, Any]:
    """
    Mengambil cuplikan dokumen SOP teknis untuk satu kategori perangkat jaringan tertentu.

    Kapan TIDAK boleh dipakai:
    DILARANG dipakai untuk query yang menyertakan koordinat geografis atau obrolan umum.
    Batas akses: Read-only terhadap file di dalam folder data/.
    """
    sop_file_path = _resolve_data_path("sop_inspeksi_jaringan.txt")
    if not sop_file_path:
        return {
            "status": "error",
            "pesan": "Berkas dokumen SOP (sop_inspeksi_jaringan.txt) tidak ditemukan.",
            "cuplikan": None,
        }

    try:
        with open(sop_file_path, "r", encoding="utf-8") as f:
            content = f.read()

        kat_lower = kategori.strip().lower()
        for sec in content.split("=== "):
            if not sec.strip():
                continue
            header_lower = sec.splitlines()[0].lower()
            if kat_lower and kat_lower in header_lower:
                return {
                    "status": "success",
                    "pesan": f"Aturan SOP ditemukan untuk kategori '{kategori}'.",
                    "cuplikan": "=== " + sec.strip(),
                }

        return {
            "status": "not_found",
            "pesan": f"Tidak ditemukan aturan SOP spesifik untuk kategori '{kategori}'.",
            "cuplikan": None,
        }
    except Exception as e:
        return {
            "status": "error",
            "pesan": f"Gagal membaca berkas dokumen SOP: {str(e)}",
            "cuplikan": None,
        }
