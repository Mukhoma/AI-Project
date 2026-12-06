import io
import streamlit as st
import pandas as pd
from dotenv import load_dotenv

from extractor import extract_field_report_data
from vision_module import process_inspection_image
from tools import validasi_koordinat_dan_wilayah
from db_init import save_report_to_db, fetch_saved_reports


def _build_excel_bytes(df: pd.DataFrame, sheet_name: str = "Data Laporan", table_name: str = "TabelInspeksi") -> bytes:
    """Membuat berkas Excel (.xlsx) terformat tabel dari DataFrame."""
    from openpyxl.worksheet.table import Table, TableStyleInfo
    from openpyxl.utils import get_column_letter

    buffer = io.BytesIO()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        df.to_excel(writer, index=False, sheet_name=sheet_name)
        worksheet = writer.sheets[sheet_name]

        max_row = df.shape[0] + 1
        max_col = df.shape[1]
        tabel_ref = f"A1:{get_column_letter(max_col)}{max_row}"

        tab = Table(displayName=table_name, ref=tabel_ref)
        tab.tableStyleInfo = TableStyleInfo(
            name="TableStyleMedium9",
            showFirstColumn=False,
            showLastColumn=False,
            showRowStripes=True,
            showColumnStripes=False,
        )
        worksheet.add_table(tab)

        for idx in range(1, max_col + 1):
            worksheet.column_dimensions[get_column_letter(idx)].width = 25

    return buffer.getvalue()

load_dotenv()

st.set_page_config(
    page_title="RAG Inspeksi Lapangan",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Custom CSS
st.markdown("""
<style>
    .main .block-container {
        padding-top: 1.5rem;
    }
    .stTextArea textarea {
        font-size: 1.05rem !important;
        border-radius: 8px;
    }
    .stButton>button[data-baseweb="button"] {
        border-radius: 8px;
        font-weight: 600;
        transition: all 0.3s;
    }
    .stButton>button[kind="primary"] {
        background-color: #0F52BA;
        border-color: #0F52BA;
        color: white;
    }
    .stButton>button[kind="primary"]:hover {
        background-color: #083c8c;
        border-color: #083c8c;
        box-shadow: 0 4px 6px rgba(0,0,0,0.1);
    }
    div[data-testid="stVerticalBlockBorderWrapper"] {
        box-shadow: 0 2px 10px rgba(0, 0, 0, 0.04);
        border-radius: 12px;
        background-color: white;
    }
</style>
""", unsafe_allow_html=True)

# Sidebar UI
with st.sidebar:
    st.title("Tentang Aplikasi")
    st.info(
        "Aplikasi ekstraksi data cerdas berbasis **RAG** dipadukan dengan **Instructor** "
        "untuk otomatisasi pendataan inspeksi lapangan."
    )
    st.markdown("---")
    st.markdown(
        "**Komponen Sistem:**\n"
        "- LlamaIndex (RAG Framework)\n"
        "- OpenRouter (LLM Engine)\n"
        "- Vision AI (Multimodal Analysis)\n"
        "- pgvector (PostgreSQL)\n"
        "- Pydantic & Instructor (Schema Enforcement)\n"
        "- Guardrails Lapis 1–5 + Streamlit"
    )
    st.markdown("---")
    st.caption("Versi Multimodal Multi-Foto + Guardrails HITL")

# Main Header
st.title("Sistem Ekstraksi Laporan Inspeksi Lapangan")
st.markdown(
    "Konversi **catatan lapangan tidak terstruktur** dan **foto inspeksi** menjadi "
    "data terstruktur yang tervalidasi terhadap Standard Operating Procedures (SOP)."
)
st.divider()

# Inisialisasi session_state untuk teks yang dihasilkan Vision AI
if "vision_generated_text" not in st.session_state:
    st.session_state["vision_generated_text"] = ""
if "vision_success_msg" not in st.session_state:
    st.session_state["vision_success_msg"] = ""
if "vision_error_msg" not in st.session_state:
    st.session_state["vision_error_msg"] = ""

# Overlay melayang (Modal Dialog) untuk proses loading Vision AI
@st.dialog("Memproses Foto Inspeksi")
def process_photos_dialog(uploaded_files):
    # Menggunakan HTML untuk menengahkan konten teks di dalam popup
    st.markdown(
        """
        <style>
        .loader {
          border: 4px solid #f3f3f3;
          border-top: 4px solid #0F52BA;
          border-radius: 50%;
          width: 40px;
          height: 40px;
          animation: spin 1s linear infinite;
          margin: 0 auto 15px auto;
        }
        @keyframes spin {
          0% { transform: rotate(0deg); }
          100% { transform: rotate(360deg); }
        }
        </style>
        <div style='text-align: center; margin-bottom: 20px; padding-top: 10px;'>
            <div class="loader"></div>
            <h4 style='margin-bottom: 5px;'>Menganalisis Foto</h4>
            <span style='color: #666; font-size: 0.9em;'>Mengekstrak metadata dan narasi visual melalui Vision AI</span>
        </div>
        """, 
        unsafe_allow_html=True
    )
    
    all_descriptions = []
    error_list = []
    progress_bar = st.progress(0)
    
    for i, file in enumerate(uploaded_files):
        # Update progress bar
        progress_bar.progress((i) / len(uploaded_files), text=f"Memproses {i+1} dari {len(uploaded_files)}: {file.name}")
        
        image_bytes = file.getvalue()
        mime_type = file.type or "image/jpeg"
        
        try:
            description = process_inspection_image(image_bytes, mime_type)
            all_descriptions.append(description)
        except Exception as e:
            err_msg = f"{file.name}: {str(e)}"
            error_list.append(err_msg)
            all_descriptions.append(f"[Gagal memproses {file.name}: {str(e)}]")
    
    progress_bar.progress(1.0, text="Selesai")
    merged_text = " | ".join(all_descriptions)
    st.session_state["vision_generated_text"] = merged_text
    
    if error_list:
        st.session_state["vision_error_msg"] = "\n\n".join(error_list)
        st.session_state["vision_success_msg"] = ""
    else:
        st.session_state["vision_error_msg"] = ""
        st.session_state["vision_success_msg"] = f"{len(all_descriptions)} foto berhasil dianalisis."
    st.rerun()

# Menampilkan pop-up notifikasi (Toast) jika proses berhasil
if st.session_state["vision_success_msg"]:
    st.toast(st.session_state["vision_success_msg"])
    st.session_state["vision_success_msg"] = "" # Bersihkan setelah ditampilkan

if st.session_state["vision_error_msg"]:
    st.error(f"Gagal memproses foto:\n\n{st.session_state['vision_error_msg']}")
    st.session_state["vision_error_msg"] = "" # Bersihkan setelah ditampilkan

# ==========================================
# BAGIAN 1: INPUT
# ==========================================
st.subheader("1. Input Laporan")

input_col_photo, input_col_text = st.columns([4, 6], gap="large")

with input_col_photo:
    with st.container(border=True):
        st.markdown("#### Upload Multi-Foto Inspeksi")
        st.caption("Unggah satu atau beberapa foto lapangan (watermark/geotag) untuk dianalisis Vision AI.")
        
        uploaded_files = st.file_uploader(
            "Upload Multi-Foto Inspeksi (Multi-Select):",
            type=["jpg", "jpeg", "png"],
            accept_multiple_files=True,
            label_visibility="collapsed"
        )
        
        # Container khusus scroll untuk grid foto agar tombol Proses tetap "sticky" di bawah
        with st.container(height=260, border=False):
            if uploaded_files:
                st.markdown(f"**{len(uploaded_files)} foto dipilih:**")
                cols_per_row = min(len(uploaded_files), 3)
                grid_cols = st.columns(cols_per_row)
                
                for idx, file in enumerate(uploaded_files):
                    with grid_cols[idx % cols_per_row]:
                        st.image(file, caption=f"{file.name[:12]}...", use_container_width=True)
            else:
                st.info("Belum ada foto yang diunggah. Pratinjau akan muncul di sini.")
        
        st.write("")  # Spacing
        
        # Tombol ini sekarang dijamin posisinya tetap di bawah (sticky)
        if st.button("Proses Foto Massal dengan Vision AI", type="primary", use_container_width=True, disabled=not uploaded_files):
            process_photos_dialog(uploaded_files)

with input_col_text:
    with st.container(border=True):
        st.markdown("#### Teks Laporan")
        st.caption("Ketik manual, salin catatan, atau biarkan Vision AI mengisi otomatis dari foto.")
        
        # Disamakan tingginya dengan File Uploader + Grid Foto (sekitar 350px)
        messy_report = st.text_area(
            "Teks Catatan Lapangan:",
            value=st.session_state["vision_generated_text"],
            height=370,
            placeholder=(
                "Ketik atau tempel catatan lapangan di sini...\n\n"
                "Atau unggah foto di panel sebelah kiri dan klik 'Proses Foto Massal dengan Vision AI' "
                "untuk mengisi kolom ini secara otomatis."
            ),
            label_visibility="collapsed"
        )
    
        # Tombol Ekstraksi Data Terstruktur sejajar dengan tombol Proses Foto
        if st.button("Ekstrak Data Terstruktur", type="primary", use_container_width=True):
            if not messy_report.strip():
                st.warning("Harap masukkan teks laporan atau unggah foto terlebih dahulu.")
            else:
                with st.spinner("Menganalisis laporan dan mencocokkan dengan SOP..."):
                    try:
                        extracted_data, contexts = extract_field_report_data(messy_report)
                        st.session_state["extracted_data"] = extracted_data
                        st.session_state["contexts"] = contexts
                    except Exception as e:
                        st.error(f"Terjadi kesalahan: {str(e)}")

st.divider()

# ==========================================
# BAGIAN 2: OUTPUT
# ==========================================
st.subheader("2. Hasil Analisis Data")

if "extracted_data" in st.session_state:
    extracted_data = st.session_state["extracted_data"]
    contexts = st.session_state["contexts"]
    data_dict = extracted_data.model_dump()

    # Penolakan Tegas jika input di luar cakupan SOP Telkom
    if not data_dict.get("sumber_ditemukan", True):
        st.error(
            "**Laporan Ditolak / Di Luar Cakupan SOP:** Input tidak mengandung informasi inspeksi perangkat "
            "jaringan Telkom yang didukung dokumen SOP rujukan."
        )

    # Metrik Utama
    m1, m2, m3 = st.columns(3)
    m1.metric("Kategori Perangkat", str(data_dict.get("kategori_produk", "-")).title())
    m2.metric("Jumlah Unit", f"{data_dict.get('jumlah_stok', 0)} Unit")
    m3.metric("Tanggal Inspeksi", str(data_dict.get("tanggal_inspeksi", "-")))

    st.write("")

    # Validasi Sistem (CoT Reasoning) & Status Kepatuhan SOP
    reasoning = data_dict.get("penjelasan_kalkulasi_tanggal", "")
    if reasoning:
        st.success(f"**Logika Kalibrasi AI:** {reasoning}")

    bukti_kutipan = data_dict.get("kutipan_bukti_input")
    if bukti_kutipan:
        st.caption(f"**Kutipan Bukti Input:** \"{bukti_kutipan}\"")

    status_sop = data_dict.get("status_kepatuhan_sop")
    if status_sop:
        if any(w in str(status_sop).lower() for w in ["normal", "sesuai", "baik"]):
            st.info(f"**Status Kepatuhan SOP Telkom:** {status_sop}")
        else:
            st.warning(f"**Status Kepatuhan SOP Telkom:** {status_sop}")

    # Detail Hasil (50:50)
    res_col1, res_col2 = st.columns(2, gap="large")

    with res_col1:
        with st.container(border=True):
            st.markdown("#### Review & Koreksi Manusia (Human-in-the-Loop)")
            st.caption("Periksa dan sunting nilai tabel di bawah jika diperlukan sebelum ekspor atau simpan ke database.")

            editable_df = pd.DataFrame([
                {
                    "tanggal_inspeksi": str(data_dict.get("tanggal_inspeksi", "")),
                    "kategori_produk": str(data_dict.get("kategori_produk", "Lainnya")),
                    "jumlah_stok": int(data_dict.get("jumlah_stok", 0)),
                    "koordinat_lokasi": str(data_dict.get("koordinat_lokasi", "TIDAK DITEMUKAN")),
                    "indikator_lampu_atau_redaman": str(data_dict.get("indikator_lampu_atau_redaman") or ""),
                    "kondisi_fisik_kabel": str(data_dict.get("kondisi_fisik_kabel") or ""),
                    "status_kepatuhan_sop": str(data_dict.get("status_kepatuhan_sop") or ""),
                    "catatan_tambahan": str(data_dict.get("catatan_tambahan") or ""),
                }
            ])

            edited_df = st.data_editor(
                editable_df.T.rename(columns={0: "Nilai (Dapat Disunting)"}),
                use_container_width=True,
                key="hitl_data_editor",
            )

            # Gabungkan nilai hasil koreksi manusia dengan metadata non-tabel
            final_record = dict(data_dict)
            for field_name in editable_df.columns:
                final_record[field_name] = edited_df.loc[field_name, "Nilai (Dapat Disunting)"]

            # Generate file Excel dari data yang sudah ditinjau manusia
            excel_bytes = _build_excel_bytes(pd.DataFrame([final_record]))

            act_col1, act_col2 = st.columns(2)
            with act_col1:
                st.download_button(
                    label="Unduh Dokumen Excel (.xlsx)",
                    data=excel_bytes,
                    file_name="hasil_inspeksi.xlsx",
                    mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    type="secondary",
                    use_container_width=True
                )
            with act_col2:
                if st.button("Simpan ke Database (HITL Approved)", type="primary", use_container_width=True):
                    ok, msg = save_report_to_db(final_record)
                    if ok:
                        st.success(msg)
                    else:
                        st.error(msg)

        with st.container(border=True):
            st.markdown("#### Referensi SOP (RAG)")
            if contexts:
                kat_lower = str(final_record.get("kategori_produk", "")).lower()
                kat_terms = [t for t in kat_lower.replace("/", " ").split() if t and t != "lainnya"]

                def _ctx_priority(ctx_text: str) -> tuple[int, int]:
                    low = ctx_text.lower()
                    matches_kat = 0 if (kat_terms and any(t in low for t in kat_terms)) else 1
                    is_main_sop = 0 if "sop_inspeksi_jaringan.txt" in low else 1
                    return (matches_kat, is_main_sop)

                sorted_contexts = sorted(contexts, key=_ctx_priority)
                for i, ctx in enumerate(sorted_contexts):
                    lines = [ln.strip() for ln in ctx.splitlines() if ln.strip()]
                    src_label = lines[0].replace("[Sumber Dokumen:", "").rstrip("]").strip() if lines and lines[0].startswith("[Sumber Dokumen:") else "Dokumen SOP"
                    sec_line = next((ln.replace("===", "").strip() for ln in lines if "===" in ln), "")
                    title = f"Potongan #{i+1} — {src_label}" + (f" ({sec_line})" if sec_line else "")
                    with st.expander(title, expanded=(i == 0)):
                        st.write(ctx)
            else:
                st.info("Tidak ada aturan SOP spesifik yang ditarik untuk laporan ini.")

    with res_col2:
        with st.container(border=True):
            st.markdown("#### Peta Lokasi Inspeksi (Guardrail Lapis 4)")
            coord_str = str(final_record.get("koordinat_lokasi", ""))
            coord_res = validasi_koordinat_dan_wilayah(coord_str)

            if coord_res["valid"]:
                lat, lon = coord_res["lat"], coord_res["lon"]
                st.map(pd.DataFrame([{"lat": lat, "lon": lon}]), zoom=10, use_container_width=True)
                st.caption(f"Koordinat tervalidasi: {lat:.6f}, {lon:.6f}")
            elif coord_res["status"] == "error":
                st.error(coord_res["pesan"])
            else:
                st.info(coord_res["pesan"])

else:
    st.info("Masukkan teks laporan atau unggah foto di atas, lalu klik **Ekstrak Data Terstruktur** untuk melihat hasil analisis.")

st.divider()

# ==========================================
# BAGIAN 3: RIWAYAT LAPORAN TERSIMPAN (DB)
# ==========================================
hist_col_title, hist_col_btn = st.columns([7, 3])
with hist_col_title:
    st.subheader("3. Riwayat Laporan Tersimpan (Database)")
with hist_col_btn:
    st.button("Muat Ulang Riwayat", use_container_width=True)

ok_hist, history_rows, err_hist = fetch_saved_reports(limit=50)
if not ok_hist:
    st.warning(err_hist)
elif not history_rows:
    st.info("Belum ada laporan inspeksi yang disimpan ke database. Klik **Simpan ke Database (HITL Approved)** setelah mengekstrak laporan.")
else:
    df_history = pd.DataFrame(history_rows)
    if "created_at" in df_history.columns:
        df_history["created_at"] = df_history["created_at"].astype(str)
    if "tanggal_inspeksi" in df_history.columns:
        df_history["tanggal_inspeksi"] = df_history["tanggal_inspeksi"].astype(str)

    st.dataframe(df_history, use_container_width=True, hide_index=True)

    history_excel = _build_excel_bytes(df_history, sheet_name="Riwayat Inspeksi", table_name="TabelRiwayatInspeksi")
    st.download_button(
        label="Unduh Seluruh Riwayat (.xlsx)",
        data=history_excel,
        file_name="riwayat_inspeksi_database.xlsx",
        mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        type="secondary",
    )

