from pydantic import BaseModel, Field
from datetime import date
from typing import Optional, Literal

# Tipe kategori perangkat resmi berdasarkan SOP Inspeksi Perangkat Jaringan Telkom
KategoriPerangkatType = Literal[
    "Modem", "Router", "Access Point", "Switch", "ODP/ODC", "Lainnya",
    "modem", "router", "access point", "switch", "odp/odc", "odp", "odc", "lainnya"
]

class LaporanInspeksiLapangan(BaseModel):
    """
    Schema Pydantic untuk ekstraksi data terstruktur dari Laporan Inspeksi Lapangan.
    Disesuaikan penuh dengan Standar Operasional Prosedur (SOP) Inspeksi Jaringan Telkom.
    """
    penjelasan_kalkulasi_tanggal: str = Field(
        ..., 
        description="Langkah-langkah logika penalaran Anda dalam mencocokkan kata ganti waktu di teks dengan Referensi Kalender untuk mendapatkan tanggal yang tepat."
    )
    tanggal_inspeksi: date = Field(
        ..., 
        description="Tanggal inspeksi lapangan dilakukan (format wajib YYYY-MM-DD)."
    )
    koordinat_lokasi: str = Field(
        ..., 
        description="Koordinat lokasi inspeksi (format latitude, longitude atau nama lokasi fisik)."
    )
    kategori_produk: KategoriPerangkatType = Field(
        ..., 
        description=(
            "Kategori perangkat jaringan yang diinspeksi sesuai SOP Telkom. "
            "Pilih salah satu dari: 'Modem' (ONT/ONU/wifi.id/CPE), 'Router' (distribusi/core/Cisco/MikroTik), "
            "'Access Point' (AP indoor/outdoor/wifi.id), 'Switch' (Layer 2/Layer 3/Catalyst), "
            "'ODP/ODC' (Optical Distribution Point/Cabinet/Splitter), atau 'Lainnya'."
        )
    )
    jumlah_stok: int = Field(
        default=1,
        description="Jumlah unit perangkat yang diinspeksi. Sesuai Aturan Umum SOP: jika tidak disebutkan, asumsikan 1."
    )
    indikator_lampu_atau_redaman: Optional[str] = Field(
        None,
        description="Status indikator lampu perangkat (Power, LOS, PON, LAN, WLAN) atau hasil ukur redaman optik OPM (dBm) jika ada."
    )
    kondisi_fisik_kabel: Optional[str] = Field(
        None,
        description="Kondisi fisik perangkat, kebersihan konektor SC/UPC/APC, tekukan kabel fiber, kabel PoE, atau status port interface."
    )
    status_kepatuhan_sop: Optional[str] = Field(
        None,
        description="Status kesesuaian dengan SOP Telkom (contoh: 'Normal / Sesuai Standar', 'Warning: Redaman > -25 dBm', 'Gangguan: LOS Merah', atau 'Peringatan: Port Rusak')."
    )
    catatan_tambahan: Optional[str] = Field(
        None, 
        description="Rangkuman catatan temuan lapangan, nomor seri perangkat, MAC address, atau rekomendasi perbaikan."
    )
