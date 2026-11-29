from pydantic import BaseModel, Field, field_validator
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
    Disesuaikan dengan SOP Inspeksi Jaringan Telkom serta persyaratan grounding dan guardrails.
    """
    sumber_ditemukan: bool = Field(
        default=True,
        description=(
            "Bernilai True jika input adalah laporan inspeksi jaringan valid yang didukung dokumen SOP; "
            "bernilai False jika input bukan laporan inspeksi atau pertanyaannya di luar cakupan dokumen SOP."
        )
    )
    penjelasan_kalkulasi_tanggal: str = Field(
        ...,
        description="Langkah-langkah logika penalaran dalam mencocokkan kata ganti waktu di teks dengan Referensi Kalender."
    )
    tanggal_inspeksi: date = Field(
        ...,
        description="Tanggal inspeksi lapangan dilakukan (format wajib YYYY-MM-DD)."
    )
    koordinat_lokasi: str = Field(
        ...,
        description="Koordinat lokasi inspeksi (format latitude, longitude atau 'TIDAK DITEMUKAN')."
    )
    kategori_produk: KategoriPerangkatType = Field(
        ...,
        description=(
            "Kategori perangkat jaringan sesuai SOP Telkom: 'Modem', 'Router', 'Access Point', "
            "'Switch', 'ODP/ODC', atau 'Lainnya' (gunakan 'Lainnya' jika tidak cocok atau sumber_ditemukan=False)."
        )
    )
    jumlah_stok: int = Field(
        default=1,
        description="Jumlah unit perangkat yang diinspeksi (angka bulat 0-10000). Jika bukan laporan inspeksi, isi 0; jika tidak disebut pada laporan sah, asumsikan 1."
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
        description="Status kesesuaian dengan SOP Telkom (contoh: 'Normal / Sesuai Standar', 'Warning: Redaman > -25 dBm', 'Gangguan: LOS Merah', atau 'TIDAK ADA DI SUMBER SOP')."
    )
    kutipan_bukti_input: Optional[str] = Field(
        None,
        description="Kutipan langsung singkat dari teks input mentah yang mendasari klasifikasi kategori dan temuan."
    )
    sumber_sop_dirujuk: list[str] = Field(
        default_factory=list,
        description="Daftar nama seksi atau dokumen SOP rujukan yang mendukung ekstraksi ini."
    )
    catatan_tambahan: Optional[str] = Field(
        None,
        description="Rangkuman catatan temuan lapangan, nomor seri perangkat, MAC address, atau rekomendasi perbaikan."
    )

    @field_validator("jumlah_stok")
    @classmethod
    def validate_jumlah_stok(cls, v: int) -> int:
        """Guardrail Lapis 4: menolak jumlah unit negatif atau lonjakan manipulatif ekstrem."""
        if v < 0:
            raise ValueError("Jumlah unit tidak boleh bernilai negatif.")
        if v > 10000:
            raise ValueError("Jumlah unit melebihi batas wajar inspeksi satu lokasi (maksimal 10.000).")
        return v
