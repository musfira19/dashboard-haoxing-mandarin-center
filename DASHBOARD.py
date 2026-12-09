import os

import numpy as np
import pandas as pd
import plotly.express as px
import streamlit as st

from Cleaning import (
    assemble_and_clean, export_clean_zip, read_bundle, validate,
)

# ======================================================================
# Konfigurasi & gaya
# ======================================================================
st.set_page_config(
    page_title="Haoxing Mandarin Center Dashboard",
    page_icon="📊",
    layout="wide",
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, "data")
PALETTE = ["#7B1E2B", "#B5525C", "#D9A66B", "#A0522D", "#C9A227", "#8E6E53", "#4A4A4A"]
MAROON, CREAM, INK = "#7B1E2B", "#FBF6EC", "#3B1A1F"
px.defaults.color_discrete_sequence = PALETTE

# Tema maroon & cream (mengikuti brosur). Dipaksa lewat CSS agar tetap terterang
# walau browser/Windows memakai dark mode.
st.markdown(
    """
<style>
.stApp{background:#FBF6EC}
[data-testid="stSidebar"]{background:#F1E6D2}
.stApp, .stApp p, .stApp li, .stApp label, .stApp span,
.stApp h1, .stApp h2, .stApp h3, .stApp h4,
[data-testid="stMarkdownContainer"], [data-testid="stCaptionContainer"]{color:#3B1A1F}
[data-testid="stHeader"]{background:rgba(251,246,236,.85)}
.stApp .hero, .stApp .hero h1, .stApp .hero p{color:#FBF6EC !important}
.hero{padding:26px 30px;border-radius:18px;margin-bottom:18px;
  background:linear-gradient(135deg,#5A1020 0%,#7B1E2B 55%,#A33A44 100%);
  border-bottom:5px solid #D9A66B;}
.hero h1{margin:0;font-size:2rem;padding:0}
.hero p{margin:6px 0 0;opacity:.92;font-size:.95rem}
.kpi{border:1px solid rgba(123,30,43,.22);border-radius:14px;padding:14px 18px;
  background:#FFFFFF99;height:100%;box-shadow:0 1px 3px rgba(123,30,43,.08)}
.kpi .lbl{font-size:.78rem;opacity:.7;letter-spacing:.03em;text-transform:uppercase}
.kpi .val{font-size:1.8rem;font-weight:700;line-height:1.25;color:#7B1E2B}
.kpi .sub{font-size:.8rem;opacity:.75}
.find{border-left:4px solid #7B1E2B;border-radius:8px;padding:10px 14px;
  background:rgba(123,30,43,.07);margin-bottom:10px;font-size:.92rem}
.find .q{font-size:.72rem;opacity:.7;letter-spacing:.04em;text-transform:uppercase}
.rec{border:1px solid rgba(123,30,43,.22);border-radius:14px;padding:14px 18px;
  background:#F1E6D2;height:100%;font-size:.92rem}

/* ---- Komponen gelap: latar & teks eksplisit agar selalu terbaca ---- */
.stApp .hero *{color:#FBF6EC !important}
[data-testid="stAlert"]{background:#5A1020 !important;border:1px solid #7B1E2B}
[data-testid="stAlert"] *{color:#FBF6EC !important}
[data-testid="stCode"], [data-testid="stCode"] pre{background:#2B1115 !important}
[data-testid="stCode"] *{color:#FBF6EC !important}
[data-testid="stFileUploader"] section,
[data-testid="stFileUploaderDropzone"]{background:#5A1020 !important}
[data-testid="stFileUploader"] section *,
[data-testid="stFileUploaderDropzone"] *,
[data-testid="stFileUploaderFile"] *{color:#FBF6EC !important}
[data-testid="stFileUploaderFile"]{background:#5A1020 !important;border-radius:8px}
[data-testid="stFileUploader"] [data-testid="stWidgetLabel"] *{color:#3B1A1F !important}
[data-testid="stBaseButton-secondary"], [data-testid="stDownloadButton"] button{
  background:#7B1E2B !important;border:1px solid #D9A66B !important}
[data-testid="stBaseButton-secondary"] *, [data-testid="stDownloadButton"] button *{
  color:#FBF6EC !important}
[data-baseweb="select"] > div{background:#FFFFFF !important}
[data-baseweb="select"] *, [data-baseweb="popover"] *{color:#3B1A1F !important}
[data-baseweb="popover"] ul, [data-baseweb="menu"]{background:#FFFFFF !important}
.modebar-container, .modebar{display:none !important}
</style>
""",
    unsafe_allow_html=True,
)


# Warna bawaan Plotly Express -> diganti ke palet Haoxing
_PX_DEFAULT = ["#636efa", "#ef553b", "#00cc96", "#ab63fa", "#ffa15a",
               "#19d3f3", "#ff6692", "#b6e880", "#ff97ff", "#fecb52"]
_PX_MAP = {c: PALETTE[i % len(PALETTE)] for i, c in enumerate(_PX_DEFAULT)}


def recolor(fig):
    """Pastikan tidak ada warna bawaan Plotly (biru dll.) yang lolos ke grafik."""
    def swap(c):
        return _PX_MAP.get(c.lower(), c) if isinstance(c, str) else c

    for tr in fig.data:
        for part in ("marker", "line"):
            try:
                obj = getattr(tr, part)
                obj.color = swap(obj.color)
            except Exception:
                pass
        try:
            tr.marker.colors = [swap(c) for c in tr.marker.colors]
        except Exception:
            pass
        try:
            tr.fillcolor = swap(tr.fillcolor)
        except Exception:
            pass
    return fig


def style(fig, h=340, titles=True):
    fig.update_layout(
        height=h, margin=dict(l=10, r=10, t=50, b=10),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
        colorway=PALETTE, title_font_size=15,
        font=dict(color=INK),
        legend=dict(orientation="h", y=-0.2),
        bargap=0.35,
    )
    axis = dict(gridcolor="rgba(123,30,43,.12)", linecolor="rgba(123,30,43,.3)",
                automargin=True, title_standoff=14)
    fig.update_xaxes(**axis)
    fig.update_yaxes(**axis)
    if not titles:
        fig.update_layout(xaxis_title=None, yaxis_title=None)
    return recolor(fig)


def donut(df, names, values, title, h=340, min_share=2.0):
    """Donat dengan potongan kecil digabung menjadi 'Lainnya' agar label tidak bertumpuk."""
    d = df[[names, values]].copy()
    share = d[values] / d[values].sum() * 100
    kecil = share < min_share
    if kecil.sum() > 1:
        d = pd.concat([d[~kecil],
                       pd.DataFrame({names: ["Lainnya"], values: [d.loc[kecil, values].sum()]})],
                      ignore_index=True)
    fig = px.pie(d, names=names, values=values, hole=0.55, title=title)
    fig.update_traces(textposition="inside", textinfo="percent",
                      marker=dict(line=dict(color=CREAM, width=2)))
    fig = style(fig, h)
    if len(d) <= 4:
        legend = dict(orientation="h", x=0.5, xanchor="center", y=-0.05, font=dict(size=12))
    else:
        legend = dict(orientation="v", x=1.02, y=0.5, font=dict(size=11))
    fig.update_layout(uniformtext_minsize=11, uniformtext_mode="hide", legend=legend)
    return fig


def kpi(label, value, sub=""):
    return (f'<div class="kpi"><div class="lbl">{label}</div>'
            f'<div class="val">{value}</div><div class="sub">{sub}</div></div>')


def pct_table(series, label):
    t = series.dropna().astype(str).str.replace("_", " ").value_counts().reset_index()
    t.columns = [label, "Jumlah"]
    t["Persentase (%)"] = (t["Jumlah"] / t["Jumlah"].sum() * 100).round(2)
    return t


def top_of(series):
    t = series.dropna().astype(str).str.replace("_", " ").value_counts()
    if t.empty:
        return None
    return t.index[0], int(t.iloc[0]), t.iloc[0] / t.sum() * 100


# ======================================================================
# Sumber data & pembersihan otomatis
# ======================================================================
@st.cache_data(show_spinner="Membaca & membersihkan data...")
def process(items: tuple):
    entries = read_bundle(list(items))
    tables, report = assemble_and_clean(entries)
    return tables, report, export_clean_zip(tables)


def folder_items():
    items = []
    if os.path.isdir(DATA_DIR):
        for root, _, files in os.walk(DATA_DIR):
            for f in files:
                if f.lower().endswith((".csv", ".zip", ".xlsx", ".xls")):
                    full = os.path.join(root, f)
                    with open(full, "rb") as fh:
                        items.append((os.path.relpath(full, DATA_DIR), fh.read()))
    return items


st.sidebar.title("Navigasi Dashboard")
menu = st.sidebar.radio(
    "Pilih Halaman",
    ["Dashboard Utama", "Pendaftaran Siswa", "Analisis Pembatalan",
     "Evaluasi Akademik", "Administrasi Pembayaran"],
)

st.sidebar.divider()
st.sidebar.subheader("Perbarui Data")
uploads = st.sidebar.file_uploader(
    "Unggah data (ZIP, Excel, atau CSV)",
    type=["zip", "xlsx", "xls", "csv"], accept_multiple_files=True,
)
with st.sidebar.expander("Format file yang diterima"):
    st.markdown(
        "- **ZIP** berisi CSV (mentah atau bersih)\n"
        "- **Excel (.xlsx)** dengan satu sheet per tabel; nama sheet = nama tabel "
        "(mis. `registrations`, `assessments`)\n"
        "- **CSV** satu per tabel\n\n"
        "Data mentah otomatis dibersihkan. Tabel wajib: `registrations`, "
        "`status_history`, `refunds`, `assessments`, `registration_payment_summary`."
    )

if uploads:
    items = tuple((u.name, u.getvalue()) for u in uploads)
    sumber = f"Unggahan ({len(uploads)} file)"
else:
    items = tuple(folder_items())
    sumber = "Folder data" if items else "Belum ada data"
st.sidebar.caption(f"Sumber aktif: **{sumber}**")

tables, report, clean_zip = {}, pd.DataFrame(), b""
if items:
    try:
        tables, report, clean_zip = process(items)
    except Exception as e:
        st.error(f"Data tidak dapat diproses: {e}")
        st.stop()
    st.sidebar.download_button(
        "⬇️ Unduh data bersih (ZIP)", clean_zip, "haoxing_data_bersih.zip",
        mime="application/zip",
    )

# ======================================================================
# Header
# ======================================================================
problems = validate(tables) if tables else ["Belum ada data yang dimuat."]
periode = ""
if "registrations" in tables and "tanggal_daftar" in tables["registrations"]:
    d = pd.to_datetime(tables["registrations"]["tanggal_daftar"], errors="coerce").dropna()
    if len(d):
        periode = f" · Periode pendaftaran {d.min():%m/%Y} – {d.max():%m/%Y}"

st.markdown(
    f'<div class="hero"><h1>Haoxing Mandarin Center</h1>'
    f'<p>Dashboard analisis data akademik dan administrasi{periode} · '
    f'Dataset dummy untuk capstone project</p></div>',
    unsafe_allow_html=True,
)

if problems:
    st.error("Data belum siap ditampilkan:")
    for p in problems:
        st.write("• " + p)
    st.write("Unggah data lewat sidebar, atau letakkan file di folder:")
    st.code(DATA_DIR)
    if not report.empty:
        st.write("Tabel yang terbaca:")
        st.dataframe(report, hide_index=True)
    st.stop()

reg = tables["registrations"]
hist = tables["status_history"]
refund = tables["refunds"]
assess = tables["assessments"].copy()
paysum = tables["registration_payment_summary"]

assess["kesesuaian_level"] = np.where(
    assess["level_diminta"] == assess["level_final_laoshi"], "Sesuai", "Tidak Sesuai")
batal_mask = reg["status"].astype(str).str.lower().str.contains("batal")
n_batal = int(batal_mask.sum())
lunas_mask = paysum["status_pembayaran"].astype(str).str.lower().eq("lunas")

# ======================================================================
# Halaman
# ======================================================================
if menu == "Dashboard Utama":
    # ---- KPI ----
    kpis = [kpi("Total Registrasi", f"{len(reg):,}", "seluruh periode")]
    if "student_id" in reg.columns:
        kpis.append(kpi("Siswa Unik", f"{reg['student_id'].nunique():,}", "berdasarkan student_id"))
    kpis += [
        kpi("Tingkat Pembatalan", f"{n_batal / len(reg) * 100:.1f}%", f"{n_batal:,} registrasi batal"),
        kpi("Pengajuan Refund", f"{len(refund):,}", "permintaan pengembalian dana"),
        kpi("Pembayaran Lunas", f"{lunas_mask.mean() * 100:.1f}%", f"{int((~lunas_mask).sum()):,} belum lunas"),
        kpi("Rata-rata Skor", f"{assess['skor_total'].mean():.1f}", "skor total penilaian"),
        kpi("Level Sesuai", f"{(assess['kesesuaian_level'] == 'Sesuai').mean() * 100:.1f}%",
            "level diminta = level final laoshi"),
    ]
    if "reviews" in tables and "label_sentimen" in tables["reviews"].columns:
        pos = tables["reviews"]["label_sentimen"].astype(str).str.lower().str.contains("positif").mean()
        kpis.append(kpi("Ulasan Positif", f"{pos * 100:.1f}%", f"{len(tables['reviews']):,} ulasan"))

    for i in range(0, len(kpis), 4):
        cols = st.columns(4)
        for col, k in zip(cols, kpis[i:i + 4]):
            col.markdown(k, unsafe_allow_html=True)
        st.write("")

    # ---- Tren & status ----
    c1, c2 = st.columns([2, 1])
    with c1:
        if "tanggal_daftar" in reg.columns and reg["tanggal_daftar"].notna().any():
            m = reg.dropna(subset=["tanggal_daftar"]).copy()
            m["Bulan"] = pd.to_datetime(m["tanggal_daftar"]).dt.to_period("M").dt.to_timestamp()
            monthly = m.groupby("Bulan").size().reset_index(name="Jumlah")
            fig = px.area(monthly, x="Bulan", y="Jumlah", markers=True,
                          title="Tren Pendaftaran per Bulan")
            fig.update_traces(line_color=MAROON, fillcolor="rgba(123,30,43,.22)")
            st.plotly_chart(style(fig, titles=False), key="trend", theme=None)
    with c2:
        fig = donut(pct_table(reg["status"], "Status"), "Status", "Jumlah", "Status Registrasi")
        st.plotly_chart(style(fig), key="status_donut", theme=None)

    # ---- Komposisi ----
    c1, c2, c3 = st.columns(3)
    with c1:
        if "jenis_siswa" in reg.columns:
            fig = donut(pct_table(reg["jenis_siswa"], "Jenis"), "Jenis", "Jumlah", "Jenis Siswa", 300)
            st.plotly_chart(style(fig, 300), key="jenis", theme=None)
    with c2:
        if "mode_belajar" in reg.columns:
            fig = px.bar(pct_table(reg["mode_belajar"], "Mode"), x="Mode", y="Jumlah",
                         text="Jumlah", title="Mode Belajar")
            st.plotly_chart(style(fig, 300, titles=False), key="mode", theme=None)
    with c3:
        alasan = pct_table(hist["alasan_kategori"], "Alasan").head(5).sort_values("Jumlah")
        fig = px.bar(alasan, x="Jumlah", y="Alasan", orientation="h", text="Jumlah",
                     title="5 Alasan Pembatalan Teratas")
        st.plotly_chart(style(fig, 300, titles=False), key="alasan_top", theme=None)

    # ---- Sorotan temuan (dihitung otomatis dari data) ----
    st.markdown("### Sorotan Temuan")
    finds = []
    t = top_of(reg["status"])
    finds.append(("Status pendaftaran", f"{n_batal / len(reg) * 100:.1f}% registrasi batal",
                  f"{n_batal:,} dari {len(reg):,} registrasi berstatus batal. Status terbanyak: "
                  f"<b>{t[0]}</b> ({t[2]:.1f}%)." if t else ""))
    a, r = top_of(hist["alasan_kategori"]), top_of(refund["alasan"])
    if a and r:
        finds.append(("Alasan batal & refund", f"Terbanyak: {a[0]}",
                      f"Alasan batal teratas <b>{a[0]}</b> ({a[2]:.1f}%). Alasan refund teratas "
                      f"<b>{r[0]}</b> ({r[2]:.1f}%)."))
    tp = top_of(hist["tahap_batal"])
    if tp:
        finds.append(("Tahap pembatalan", f"{tp[0]}: {tp[2]:.1f}%",
                      f"{tp[1]:,} kasus terjadi pada tahap <b>{tp[0]}</b>, tahap paling rawan."))
    tdk = (assess["kesesuaian_level"] == "Tidak Sesuai").mean() * 100
    finds.append(("Pertanyaan 4 · Skor & kesesuaian level", f"{tdk:.1f}% level disesuaikan",
                  "Penilaian yang levelnya diubah laoshi. Lihat halaman Evaluasi Akademik untuk "
                  "perbandingan skor per jenis penilaian."))
    finds.append(("Status pembayaran", f"{(~lunas_mask).mean() * 100:.1f}% belum lunas",
                  f"{int((~lunas_mask).sum()):,} registrasi belum lunas. Rincian per status pendaftaran "
                  "ada di halaman Administrasi Pembayaran."))
    for i in range(0, len(finds), 3):
        cols = st.columns(3)
        for col, (q, title, text) in zip(cols, finds[i:i + 3]):
            col.markdown(f'<div class="find"><div class="q">{q}</div><b>{title}</b><br>{text}</div>',
                         unsafe_allow_html=True)

    # ---- Rekomendasi ----
    st.markdown("### Rekomendasi")
    r1, r2, r3 = st.columns(3)
    r1.markdown('<div class="rec"><b>1. Perkuat penempatan awal</b><br>Ketidaksesuaian level adalah '
                'pemicu utama refund. Perkuat pretest wawancara sebelum pelunasan.</div>',
                unsafe_allow_html=True)
    r2.markdown('<div class="rec"><b>2. Atasi pembatalan pra-kelas</b><br>Sediakan skema cicilan/DP '
                'fleksibel dan publikasikan jadwal lebih awal.</div>', unsafe_allow_html=True)
    r3.markdown('<div class="rec"><b>3. Tertibkan pembayaran</b><br>Lakukan penagihan berkala dan '
                'tetapkan batas waktu pembayaran otomatis pada status calon/terdaftar.</div>',
                unsafe_allow_html=True)

    with st.expander("Laporan kualitas data (hasil pembersihan otomatis)"):
        st.dataframe(report, hide_index=True)

elif menu == "Pendaftaran Siswa":
    st.header("Gambaran Status Pendaftaran")
    status = pct_table(reg["status"], "Status")
    c1, c2 = st.columns([2, 1])
    with c1:
        fig = px.bar(status, x="Status", y="Jumlah", text="Jumlah",
                     title="Distribusi Status Registrasi Siswa")
        fig.update_traces(textposition="outside")
        st.plotly_chart(style(fig), key="p1", theme=None)
    with c2:
        st.dataframe(status, hide_index=True)
    st.info("Registrasi berstatus batal menunjukkan pendaftaran yang tidak berlanjut hingga selesai. "
            "Lihat halaman Analisis Pembatalan untuk penyebabnya.")

elif menu == "Analisis Pembatalan":
    st.header("Faktor Penyebab Pembatalan / Berhenti")
    alasan = pct_table(hist["alasan_kategori"], "Alasan")
    alasan_rf = pct_table(refund["alasan"], "Alasan Refund")
    c1, c2 = st.columns(2)
    with c1:
        fig = px.bar(alasan.sort_values("Jumlah"), x="Jumlah", y="Alasan", orientation="h",
                     text="Jumlah", title="Alasan Pembatalan Registrasi")
        st.plotly_chart(style(fig), key="a1", theme=None)
    with c2:
        fig = px.bar(alasan_rf.sort_values("Jumlah"), x="Jumlah", y="Alasan Refund",
                     orientation="h", text="Jumlah", title="Alasan Pengajuan Refund")
        st.plotly_chart(style(fig), key="a2", theme=None)
    st.info("Bandingkan alasan batal dengan alasan refund: faktor finansial memicu pembatalan, "
            "sedangkan ketidaksesuaian level dan jadwal paling sering membuat siswa meminta refund.")

    st.divider()
    st.header("Tahap Pembatalan")
    h = hist.dropna(subset=["tahap_batal"]).copy()
    for c_ in ("tahap_batal", "alasan_kategori"):
        h[c_] = h[c_].str.replace("_", " ")
    tahap = pct_table(h["tahap_batal"], "Tahap")
    c1, c2 = st.columns(2)
    with c1:
        fig = px.bar(tahap, x="Tahap", y="Jumlah", text="Jumlah",
                     title="Distribusi Tahap Pembatalan / Berhenti")
        st.plotly_chart(style(fig), key="a3", theme=None)
    with c2:
        ct = pd.crosstab(h["tahap_batal"], h["alasan_kategori"]).reset_index() \
               .melt(id_vars="tahap_batal", var_name="Alasan", value_name="Jumlah")
        fig = px.bar(ct, x="tahap_batal", y="Jumlah", color="Alasan", barmode="stack",
                     title="Tahap Pembatalan menurut Alasan", labels={"tahap_batal": "Tahap"})
        st.plotly_chart(style(fig), key="a4", theme=None)
    st.dataframe(tahap, hide_index=True)

elif menu == "Evaluasi Akademik":
    st.header("Hubungan Penilaian Akademik dengan Kesesuaian Level")
    jenis = ["Semua"] + sorted(assess["jenis_penilaian"].dropna().unique().tolist())
    pilih = st.selectbox("Filter jenis penilaian", jenis)
    a = assess if pilih == "Semua" else assess[assess["jenis_penilaian"] == pilih]
    a = a.dropna(subset=["skor_total"])
    c1, c2 = st.columns([2, 1])
    with c1:
        fig = px.box(a, x="jenis_penilaian", y="skor_total", color="kesesuaian_level",
                     title="Distribusi Skor Total menurut Jenis Penilaian dan Kesesuaian Level",
                     labels={"jenis_penilaian": "Jenis Penilaian", "skor_total": "Skor Total"})
        st.plotly_chart(style(fig, 400), key="e1", theme=None)
    with c2:
        ringkas = (a.groupby(["jenis_penilaian", "kesesuaian_level"])["skor_total"]
                     .agg(Jumlah="count", Rata_rata="mean", Median="median")
                     .round(2).reset_index())
        st.dataframe(ringkas, hide_index=True)

elif menu == "Administrasi Pembayaran":
    st.header("Administrasi Pembayaran berdasarkan Status Pendaftaran")
    rp = reg.merge(paysum, on="registration_id", how="left")
    ct = pd.crosstab(rp["status"], rp["status_pembayaran"])
    ct_long = ct.reset_index().melt(id_vars="status", var_name="Status Pembayaran",
                                    value_name="Jumlah")
    c1, c2 = st.columns([2, 1])
    with c1:
        fig = px.bar(ct_long, x="status", y="Jumlah", color="Status Pembayaran",
                     barmode="stack", text="Jumlah",
                     title="Status Pembayaran berdasarkan Status Pendaftaran",
                     labels={"status": "Status Pendaftaran"})
        st.plotly_chart(style(fig, 400), key="b1", theme=None)
    with c2:
        pct = (pd.crosstab(rp["status"], rp["status_pembayaran"], normalize="index") * 100).round(2)
        st.markdown("**Persentase per status pendaftaran (%)**")
        st.dataframe(pct)