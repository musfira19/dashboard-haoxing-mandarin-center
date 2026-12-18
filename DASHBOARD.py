import os

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st

try:
    from cleaning import assemble_and_clean, export_clean_zip, read_bundle, validate
except ModuleNotFoundError:
    # Di Linux (mis. Streamlit Cloud) nama file peka huruf besar/kecil: "Cleaning.py" != "cleaning.py"
    import glob
    import importlib.util

    _here = os.path.dirname(os.path.abspath(__file__))
    _path = next(p for p in glob.glob(os.path.join(_here, "*.py"))
                 if os.path.basename(p).lower() == "cleaning.py")
    _spec = importlib.util.spec_from_file_location("cleaning", _path)
    _mod = importlib.util.module_from_spec(_spec)
    _spec.loader.exec_module(_mod)
    assemble_and_clean, export_clean_zip = _mod.assemble_and_clean, _mod.export_clean_zip
    read_bundle, validate = _mod.read_bundle, _mod.validate

# ======================================================================
# Konfigurasi & gaya
# ======================================================================
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Logo UMKM (opsional): taruh file bernama logo.png / logo.jpg / logo.jpeg / logo.webp
# di folder yang sama dengan app. Jika tidak ada, dipakai ikon emoji bawaan.
LOGO_PATH = next((p for p in (os.path.join(BASE_DIR, n)
                              for n in ("logo.png", "logo.jpg", "logo.jpeg", "logo.webp"))
                  if os.path.exists(p)), None)

def _square_icon(path):
    """Ikon tab browser harus kotak: logo persegi panjang diletakkan di tengah kanvas transparan."""
    try:
        from PIL import Image
        img = Image.open(path).convert("RGBA")
        w, h = img.size
        if abs(w - h) <= 0.05 * max(w, h):
            img.thumbnail((256, 256))
            return img
        side = max(w, h)
        canvas = Image.new("RGBA", (side, side), (255, 255, 255, 0))
        canvas.paste(img, ((side - w) // 2, (side - h) // 2), img)
        canvas.thumbnail((256, 256))
        return canvas
    except Exception:
        return None


ICON_FILE = os.path.join(BASE_DIR, "icon.png")      # opsional: ikon kotak khusus untuk tab browser
if os.path.exists(ICON_FILE):
    try:
        from PIL import Image as _Image
        ICON = _Image.open(ICON_FILE)
    except Exception:
        ICON = _square_icon(LOGO_PATH) if LOGO_PATH else None
else:
    ICON = _square_icon(LOGO_PATH) if LOGO_PATH else None

st.set_page_config(
    page_title="Haoxing Mandarin Center Dashboard",
    page_icon=ICON if ICON is not None else (LOGO_PATH or "📊"),
    layout="wide",
)

# Logo sebagai data-URI (dipakai di sidebar dan banner). Dipangkas tepi transparannya dan
# dikecilkan (maks. 720 px) agar halaman tetap ringan.
def _logo_uri(path):
    import base64
    import io as _io
    try:
        from PIL import Image
        img = Image.open(path).convert("RGBA")
        box = img.split()[-1].getbbox()
        if box:
            img = img.crop(box)
        img.thumbnail((720, 720))
        buf = _io.BytesIO()
        img.save(buf, format="PNG", optimize=True)
        return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()
    except Exception:
        ext = os.path.splitext(path)[1].lower().strip(".")
        mime = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "webp": "webp"}.get(ext, "png")
        with open(path, "rb") as f:
            return f"data:image/{mime};base64," + base64.b64encode(f.read()).decode()


# Tampilan di sidebar & banner:  "ikon"  = hanya bintang (icon.png)
#                                "penuh" = logo lengkap (logo.png)
LOGO_MODE = "ikon"
LOGO_DI_BANNER = False     # True = tampilkan logo juga di bar merah atas
_src = ICON_FILE if (LOGO_MODE == "ikon" and os.path.exists(ICON_FILE)) else LOGO_PATH
LOGO_URI = _logo_uri(_src) if _src else ""
LOGO_CLASS = "side-logo icon" if _src == ICON_FILE else "side-logo"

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
.side-logo{background:#fff;border-radius:14px;padding:10px 12px;margin:0 0 16px 0;text-align:center;box-shadow:0 1px 3px rgba(123,30,43,.18)}
.side-logo img{max-width:100%;max-height:96px;object-fit:contain}
.side-logo.icon img{max-height:56px}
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
    t = pretty_col(series.dropna()).value_counts().reset_index()
    t.columns = [label, "Jumlah"]
    t["Persentase (%)"] = (t["Jumlah"] / t["Jumlah"].sum() * 100).round(2)
    return t


def top_of(series):
    t = pretty_col(series.dropna()).value_counts()
    if t.empty:
        return None
    return t.index[0], int(t.iloc[0]), t.iloc[0] / t.sum() * 100


# ======================================================================
# Helper angka, format, dan tabel kosong (fallback 0)
# ======================================================================
BULAN = ["Jan", "Feb", "Mar", "Apr", "Mei", "Jun", "Jul", "Agu", "Sep", "Okt", "Nov", "Des"]


def rupiah(x):
    return "Rp " + f"{int(round(float(x))):,}".replace(",", ".")


def rp_ringkas(x):
    x = float(x)
    a = abs(x)
    if a >= 1e9:
        s = f"{a / 1e9:.2f}".replace(".", ",") + " M"
    elif a >= 1e6:
        s = f"{a / 1e6:.1f}".replace(".", ",") + " jt"
    else:
        s = f"{a:,.0f}".replace(",", ".")
    return ("-" if x < 0 else "") + "Rp " + s


def safe_pct(n, d):
    """Persentase aman: 0 jika pembagi 0."""
    return float(n) / float(d) * 100 if d else 0.0


def fmean(series):
    v = pd.to_numeric(series, errors="coerce").dropna()
    return float(v.mean()) if len(v) else 0.0


def rate(mask):
    return float(mask.mean() * 100) if len(mask) else 0.0


def pretty_col(s):
    return s.astype("object").map(lambda x: x.replace("_", " ") if isinstance(x, str) else x)


def plot(df, make_fig, key, h=340, titles=True, empty="Belum ada data, ditampilkan 0."):
    """Gambar grafik hanya jika ada data; jika kosong tampilkan catatan (tidak error)."""
    if df is None or len(df) == 0:
        st.info(empty)
        return
    st.plotly_chart(style(make_fig(), h, titles), key=key, theme=None)


# Kolom yang dipakai dashboard. Tabel/kolom yang belum ada dianggap kosong (angka = 0).
EMPTY_COLS = {
    "registrations": ["registration_id", "student_id", "status", "tanggal_daftar", "jenis_siswa", "mode_belajar"],
    "status_history": ["alasan_kategori", "tahap_batal"],
    "refunds": ["alasan"],
    "assessments": ["jenis_penilaian", "level_diminta", "level_final_laoshi", "skor_total"],
    "registration_payment_summary": ["registration_id", "status_pembayaran"],
    "ledger": ["tanggal", "tipe", "kategori", "deskripsi", "nominal_idr", "payment_id"],
    "payments": ["payment_id", "tanggal_bayar", "jumlah_idr", "metode", "jenis"],
    "reviews": ["label_sentimen"],
}
NUM_COLS = {"assessments": ["skor_total"], "ledger": ["nominal_idr"], "payments": ["jumlah_idr"]}
DATE_COLS = {"registrations": ["tanggal_daftar"], "ledger": ["tanggal"], "payments": ["tanggal_bayar"]}
NOTES = []


def note(msg):
    if msg not in NOTES:
        NOTES.append(msg)


def table(tables, name, optional=False):
    """Ambil tabel; jika belum ada / kosong / kolom kurang -> kerangka kosong + catatan."""
    cols = EMPTY_COLS[name]
    df = tables.get(name)
    if df is None:
        if not optional:
            note(f"Tabel `{name}` belum ada, jadi semua angka dari tabel ini ditampilkan 0.")
        return pd.DataFrame({c: pd.Series(dtype="object") for c in cols})
    df = df.copy()
    if df.empty:
        note(f"Tabel `{name}` masih kosong (belum ada data), jadi angkanya ditampilkan 0.")
    for c in cols:
        if c not in df.columns:
            df[c] = pd.Series([None] * len(df), index=df.index, dtype="object")
            if len(df):
                note(f"Kolom `{c}` tidak ada di tabel `{name}`, dianggap kosong.")
    for c in NUM_COLS.get(name, []):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    for c in DATE_COLS.get(name, []):
        df[c] = pd.to_datetime(df[c], errors="coerce")
    return df


def month_label(ts):
    return f"{BULAN[ts.month - 1]} {ts.year}"


def build_monthly(ledger):
    """Ringkasan bulanan dari jurnal keuangan. Bulan tanpa transaksi diisi 0."""
    cols = ["Bulan", "Label", "Pemasukan", "Pengeluaran", "Laba Bersih", "Margin (%)"]
    l = ledger.dropna(subset=["tanggal"]).copy()
    if l.empty:
        return pd.DataFrame(columns=cols)
    l["nominal_idr"] = l["nominal_idr"].astype(float).fillna(0.0)
    l["tipe"] = l["tipe"].fillna("").astype(str).str.lower()
    l["bulan"] = l["tanggal"].dt.to_period("M")
    piv = l.pivot_table(index="bulan", columns="tipe", values="nominal_idr", aggfunc="sum", fill_value=0)
    for c in ("masuk", "keluar"):
        if c not in piv.columns:
            piv[c] = 0.0
    piv = piv.reindex(pd.period_range(piv.index.min(), piv.index.max(), freq="M"), fill_value=0)
    out = pd.DataFrame({
        "Bulan": piv.index.to_timestamp(),
        "Pemasukan": piv["masuk"].astype(float).values,
        "Pengeluaran": piv["keluar"].astype(float).values,
    })
    out["Label"] = out["Bulan"].map(month_label)
    out["Laba Bersih"] = out["Pemasukan"] - out["Pengeluaran"]
    out["Margin (%)"] = np.where(out["Pemasukan"] > 0,
                                 out["Laba Bersih"] / out["Pemasukan"].where(out["Pemasukan"] > 0, 1) * 100, 0.0).round(1)
    return out[cols]


# ======================================================================
# Sumber data & pembersihan otomatis
# ======================================================================
@st.cache_data(show_spinner="Membaca & membersihkan data...")
def process(items: tuple):
    entries = read_bundle(list(items))
    tables, report = assemble_and_clean(entries)
    return tables, report, export_clean_zip(tables)


def folder_items():
    """Baca data dari folder `data/`; jika tidak ada, dari folder yang sama dengan app (root repo)."""
    items = []
    for base, deep in ((DATA_DIR, True), (BASE_DIR, False)):
        if not os.path.isdir(base):
            continue
        for root, _, files in os.walk(base):
            for f in files:
                if f.lower().endswith((".csv", ".zip", ".xlsx", ".xls")):
                    full = os.path.join(root, f)
                    with open(full, "rb") as fh:
                        items.append((os.path.relpath(full, base), fh.read()))
            if not deep:
                break
        if items:
            break
    return items


if LOGO_URI:
    st.sidebar.markdown(f'<div class="{LOGO_CLASS}"><img src="{LOGO_URI}" alt="logo"></div>',
                        unsafe_allow_html=True)
# False = dashboard kosong sampai pengguna mengunggah data.
# True  = otomatis memuat file data yang ada di repositori (mode demo).
GUNAKAN_DATA_BAWAAN = False

st.sidebar.title("Navigasi Dashboard")
menu = st.sidebar.radio(
    "Pilih Halaman",
    ["Dashboard Utama", "Pendaftaran Siswa", "Analisis Pembatalan",
     "Evaluasi Akademik", "Administrasi Pembayaran", "Keuangan Bulanan"],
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
        "(mis. `registrations`, `assessments`, `ledger`)\n"
        "- **CSV** satu per tabel; nama file boleh bebas selama memuat nama tabelnya "
        "(mis. `laporan-ledger-all.csv` dikenali sebagai `ledger`)\n"
        "- Nama kolom berbahasa Inggris dari web sistem (mis. `tx_date`, `amount_idr`) "
        "otomatis diseragamkan\n\n"
        "Data mentah otomatis dibersihkan. Tabel yang dipakai: `registrations`, "
        "`status_history`, `refunds`, `assessments`, `registration_payment_summary`, "
        "`ledger` (keuangan), `payments`, `reviews`. "
        "**Tabel yang belum ada atau kosong dianggap 0**, dashboard tetap jalan."
    )

if uploads:
    items = tuple((u.name, u.getvalue()) for u in uploads)
    sumber = f"Unggahan ({len(uploads)} file)"
elif GUNAKAN_DATA_BAWAAN:
    items = tuple(folder_items())
    sumber = "Folder data" if items else "Belum ada data"
else:
    items = ()
    sumber = "Belum ada data"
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
periode = ""
_reg_raw = tables.get("registrations")
if _reg_raw is not None and "tanggal_daftar" in _reg_raw.columns:
    d = pd.to_datetime(_reg_raw["tanggal_daftar"], errors="coerce").dropna()
    if len(d):
        periode = f" · Periode pendaftaran {d.min():%m/%Y} – {d.max():%m/%Y}"

logo_html = ""
if LOGO_URI and LOGO_DI_BANNER:
    logo_html = (f'<img src="{LOGO_URI}" alt="logo" '
                 f'style="height:{56 if LOGO_CLASS.endswith("icon") else 68}px;max-width:45%;object-fit:contain;'
                 'border-radius:12px;background:#fff;padding:6px;">')

st.markdown(
    f'<div class="hero" style="display:flex;align-items:center;gap:18px;">{logo_html}'
    f'<div><h1>Haoxing Mandarin Center</h1>'
    f'<p>Dashboard analisis data akademik, administrasi, dan keuangan{periode} · '
    f'Dataset dummy untuk capstone project</p></div></div>',
    unsafe_allow_html=True,
)

if not tables:
    st.info("Belum ada data. Unggah data lewat panel **Perbarui Data** di sidebar "
            "(ZIP, Excel, atau CSV) untuk menampilkan analisis.")
    if GUNAKAN_DATA_BAWAAN:
        st.caption("Folder data yang dicari:")
        st.code(DATA_DIR)
    if not report.empty:
        st.dataframe(report, hide_index=True)
    st.stop()

# Muat tabel; yang belum ada / kosong dianggap 0 (dicatat di NOTES)
reg = table(tables, "registrations")
hist = table(tables, "status_history")
refund = table(tables, "refunds")
assess = table(tables, "assessments")
paysum = table(tables, "registration_payment_summary")
ledger = table(tables, "ledger")
payments = table(tables, "payments", optional=True)
reviews = table(tables, "reviews", optional=True)

assess["kesesuaian_level"] = np.where(
    assess["level_diminta"] == assess["level_final_laoshi"], "Sesuai", "Tidak Sesuai")
n_reg = len(reg)
batal_mask = reg["status"].fillna("").astype(str).str.lower().str.contains("batal")
n_batal = int(batal_mask.sum())
lunas_mask = paysum["status_pembayaran"].fillna("").astype(str).str.lower().eq("lunas")

monthly_all = build_monthly(ledger)
tot_masuk = float(monthly_all["Pemasukan"].sum()) if len(monthly_all) else 0.0
tot_keluar = float(monthly_all["Pengeluaran"].sum()) if len(monthly_all) else 0.0
tot_laba = tot_masuk - tot_keluar

for _r in report.itertuples():
    if "tidak dikenali dashboard" in str(_r.Catatan):
        note(f"File/tabel `{_r.Tabel}` tidak dikenali sebagai tabel dashboard, jadi diabaikan.")

if NOTES:
    with st.expander(f"ℹ️ Catatan data ({len(NOTES)})"):
        for n in NOTES:
            st.write("• " + n)

# ======================================================================
# Halaman
# ======================================================================
if menu == "Dashboard Utama":
    kpis = [kpi("Total Registrasi", f"{n_reg:,}", "seluruh periode")]
    kpis.append(kpi("Siswa Unik", f"{reg['student_id'].nunique():,}", "berdasarkan student_id"))
    kpis += [
        kpi("Tingkat Pembatalan", f"{safe_pct(n_batal, n_reg):.1f}%", f"{n_batal:,} registrasi batal"),
        kpi("Pengajuan Refund", f"{len(refund):,}",
            "belum ada pengajuan" if len(refund) == 0 else "permintaan pengembalian dana"),
        kpi("Pembayaran Lunas", f"{rate(lunas_mask):.1f}%", f"{int((~lunas_mask).sum()):,} belum lunas"),
        kpi("Rata-rata Skor", f"{fmean(assess['skor_total']):.1f}",
            "skor total penilaian" if len(assess) else "belum ada penilaian"),
        kpi("Level Sesuai", f"{rate(assess['kesesuaian_level'] == 'Sesuai'):.1f}%",
            "level diminta = level final laoshi"),
    ]
    if len(reviews):
        pos = reviews["label_sentimen"].fillna("").astype(str).str.lower().str.contains("positif")
        kpis.append(kpi("Ulasan Positif", f"{rate(pos):.1f}%", f"{len(reviews):,} ulasan"))
    kpis += [
        kpi("Total Pemasukan", rp_ringkas(tot_masuk), "dari jurnal keuangan"),
        kpi("Laba Bersih", rp_ringkas(tot_laba),
            f"margin {safe_pct(tot_laba, tot_masuk):.1f}% · pengeluaran {rp_ringkas(tot_keluar)}"),
    ]
    for i in range(0, len(kpis), 4):
        cols = st.columns(4)
        for col, k in zip(cols, kpis[i:i + 4]):
            col.markdown(k, unsafe_allow_html=True)
        st.write("")

    # ---- Tren & status ----
    c1, c2 = st.columns([2, 1])
    with c1:
        m = reg.dropna(subset=["tanggal_daftar"]).copy()
        if len(m):
            m["Bulan"] = m["tanggal_daftar"].dt.to_period("M").dt.to_timestamp()
            monthly = m.groupby("Bulan").size().reset_index(name="Jumlah")

            def _trend():
                fig = px.area(monthly, x="Bulan", y="Jumlah", markers=True,
                              title="Tren Pendaftaran per Bulan")
                fig.update_traces(line_color=MAROON, fillcolor="rgba(123,30,43,.22)")
                return fig
            plot(monthly, _trend, "trend", titles=False)
        else:
            st.info("Tren pendaftaran: belum ada data pendaftaran (0).")
    with c2:
        st_tab = pct_table(reg["status"], "Status")
        plot(st_tab, lambda: donut(st_tab, "Status", "Jumlah", "Status Registrasi"), "status_donut",
             empty="Status registrasi: belum ada data (0).")

    # ---- Komposisi ----
    c1, c2, c3 = st.columns(3)
    with c1:
        jt = pct_table(reg["jenis_siswa"], "Jenis")
        plot(jt, lambda: donut(jt, "Jenis", "Jumlah", "Jenis Siswa", 300), "jenis", 300,
             empty="Jenis siswa: belum ada data (0).")
    with c2:
        mt = pct_table(reg["mode_belajar"], "Mode")
        plot(mt, lambda: px.bar(mt, x="Mode", y="Jumlah", text="Jumlah", title="Mode Belajar"),
             "mode", 300, titles=False, empty="Mode belajar: belum ada data (0).")
    with c3:
        al = pct_table(hist["alasan_kategori"], "Alasan").head(5).sort_values("Jumlah")
        plot(al, lambda: px.bar(al, x="Jumlah", y="Alasan", orientation="h", text="Jumlah",
                                title="5 Alasan Pembatalan Teratas"),
             "alasan_top", 300, titles=False, empty="Alasan pembatalan: belum ada data (0).")

    # ---- Sorotan temuan ----
    st.markdown("### Sorotan Temuan")
    finds = []
    t = top_of(reg["status"])
    finds.append(("Status pendaftaran", f"{safe_pct(n_batal, n_reg):.1f}% registrasi batal",
                  f"{n_batal:,} dari {n_reg:,} registrasi berstatus batal."
                  + (f" Status terbanyak: <b>{t[0]}</b> ({t[2]:.1f}%)." if t else " Belum ada data pendaftaran.")))
    a, r = top_of(hist["alasan_kategori"]), top_of(refund["alasan"])
    finds.append(("Alasan batal & refund", f"Terbanyak: {a[0]}" if a else "Belum ada pembatalan",
                  (f"Alasan batal teratas <b>{a[0]}</b> ({a[2]:.1f}%). " if a else "Belum ada alasan pembatalan (0). ")
                  + (f"Alasan refund teratas <b>{r[0]}</b> ({r[2]:.1f}%)." if r else "Belum ada pengajuan refund (0).")))
    tp = top_of(hist["tahap_batal"])
    finds.append(("Tahap pembatalan", f"{tp[0]}: {tp[2]:.1f}%" if tp else "Belum ada data",
                  f"{tp[1]:,} kasus terjadi pada tahap <b>{tp[0]}</b>, tahap paling rawan." if tp
                  else "Belum ada pembatalan yang tercatat (0 kasus)."))
    tdk = rate(assess["kesesuaian_level"] == "Tidak Sesuai")
    finds.append(("Skor & kesesuaian level", f"{tdk:.1f}% level disesuaikan",
                  "Penilaian yang levelnya diubah laoshi. Lihat halaman Evaluasi Akademik untuk "
                  "perbandingan skor per jenis penilaian." if len(assess) else "Belum ada data penilaian (0)."))
    finds.append(("Status pembayaran", f"{rate(~lunas_mask):.1f}% belum lunas",
                  f"{int((~lunas_mask).sum()):,} registrasi belum lunas. Rincian per status pendaftaran "
                  "ada di halaman Administrasi Pembayaran."))
    finds.append(("Keuangan · Laba bersih", f"{rp_ringkas(tot_laba)}",
                  f"Pemasukan {rp_ringkas(tot_masuk)} dan pengeluaran {rp_ringkas(tot_keluar)} "
                  f"(margin {safe_pct(tot_laba, tot_masuk):.1f}%). Rincian di halaman Keuangan Bulanan."
                  if len(monthly_all) else "Belum ada transaksi keuangan tercatat (Rp 0)."))
    for i in range(0, len(finds), 3):
        cols = st.columns(3)
        for col, (q, title, text) in zip(cols, finds[i:i + 3]):
            col.markdown(f'<div class="find"><div class="q">{q}</div><b>{title}</b><br>{text}</div>',
                         unsafe_allow_html=True)

    st.markdown("### Rekomendasi")
    r1, r2, r3 = st.columns(3)
    r1.markdown('<div class="rec"><b>Perkuat penempatan awal</b><br>Ketidaksesuaian level adalah '
                'pemicu utama refund. Perkuat pretest wawancara sebelum pelunasan.</div>',
                unsafe_allow_html=True)
    r2.markdown('<div class="rec"><b>Atasi pembatalan pra-kelas</b><br>Sediakan skema cicilan/DP '
                'fleksibel dan publikasikan jadwal lebih awal.</div>', unsafe_allow_html=True)
    r3.markdown('<div class="rec"><b>Tertibkan pembayaran</b><br>Lakukan penagihan berkala dan '
                'tetapkan batas waktu pembayaran otomatis pada status calon/terdaftar.</div>',
                unsafe_allow_html=True)

    with st.expander("Laporan kualitas data (hasil pembersihan otomatis)"):
        st.dataframe(report, hide_index=True)

elif menu == "Pendaftaran Siswa":
    st.header("Gambaran Status Pendaftaran")
    status = pct_table(reg["status"], "Status")

    def _status_bar():
        fig = px.bar(status, x="Status", y="Jumlah", text="Jumlah",
                     title="Distribusi Status Registrasi Siswa")
        fig.update_traces(textposition="outside")
        return fig
    c1, c2 = st.columns([2, 1])
    with c1:
        plot(status, _status_bar, "p1", empty="Belum ada data pendaftaran (0 registrasi).")
    with c2:
        if len(status):
            st.dataframe(status, hide_index=True)
    st.info("Registrasi berstatus batal menunjukkan pendaftaran yang tidak berlanjut hingga selesai. "
            "Lihat halaman Analisis Pembatalan untuk penyebabnya.")

elif menu == "Analisis Pembatalan":
    st.header("Faktor Penyebab Pembatalan / Berhenti")
    alasan = pct_table(hist["alasan_kategori"], "Alasan")
    alasan_rf = pct_table(refund["alasan"], "Alasan Refund")
    c1, c2 = st.columns(2)
    with c1:
        a_s = alasan.sort_values("Jumlah")
        plot(a_s, lambda: px.bar(a_s, x="Jumlah", y="Alasan", orientation="h", text="Jumlah",
                                 title="Alasan Pembatalan Registrasi"),
             "a1", empty="Belum ada pembatalan tercatat (0 kasus).")
    with c2:
        r_s = alasan_rf.sort_values("Jumlah")
        plot(r_s, lambda: px.bar(r_s, x="Jumlah", y="Alasan Refund", orientation="h", text="Jumlah",
                                 title="Alasan Pengajuan Refund"),
             "a2", empty="Belum ada pengajuan refund (0).")
    st.info("Bandingkan alasan batal dengan alasan refund: faktor finansial memicu pembatalan, "
            "sedangkan ketidaksesuaian level dan jadwal paling sering membuat siswa meminta refund.")

    st.divider()
    st.header("Tahap Pembatalan")
    h = hist.dropna(subset=["tahap_batal"]).copy()
    for c_ in ("tahap_batal", "alasan_kategori"):
        h[c_] = pretty_col(h[c_])
    tahap = pct_table(h["tahap_batal"], "Tahap")
    c1, c2 = st.columns(2)
    with c1:
        plot(tahap, lambda: px.bar(tahap, x="Tahap", y="Jumlah", text="Jumlah",
                                   title="Distribusi Tahap Pembatalan / Berhenti"),
             "a3", empty="Belum ada pembatalan tercatat (0 kasus).")
    with c2:
        ct = pd.DataFrame()
        if len(h):
            ct = pd.crosstab(h["tahap_batal"], h["alasan_kategori"]).reset_index() \
                   .melt(id_vars="tahap_batal", var_name="Alasan", value_name="Jumlah")
        plot(ct, lambda: px.bar(ct, x="tahap_batal", y="Jumlah", color="Alasan", barmode="stack",
                                title="Tahap Pembatalan menurut Alasan", labels={"tahap_batal": "Tahap"}),
             "a4", empty="Belum ada pembatalan tercatat (0 kasus).")
    if len(tahap):
        st.dataframe(tahap, hide_index=True)

elif menu == "Evaluasi Akademik":
    st.header("Hubungan Penilaian Akademik dengan Kesesuaian Level")
    jenis = ["Semua"] + sorted(assess["jenis_penilaian"].dropna().astype(str).unique().tolist())
    pilih = st.selectbox("Filter jenis penilaian", jenis)
    a = assess if pilih == "Semua" else assess[assess["jenis_penilaian"] == pilih]
    a = a.dropna(subset=["skor_total"])
    c1, c2 = st.columns([2, 1])
    with c1:
        plot(a, lambda: px.box(a, x="jenis_penilaian", y="skor_total", color="kesesuaian_level",
                               title="Distribusi Skor Total menurut Jenis Penilaian dan Kesesuaian Level",
                               labels={"jenis_penilaian": "Jenis Penilaian", "skor_total": "Skor Total"}),
             "e1", 400, empty="Belum ada data penilaian bernilai (skor 0 / kosong).")
    with c2:
        if len(a):
            ringkas = (a.groupby(["jenis_penilaian", "kesesuaian_level"])["skor_total"]
                         .agg(Jumlah="count", Rata_rata="mean", Median="median")
                         .round(2).reset_index())
            st.dataframe(ringkas, hide_index=True)

elif menu == "Administrasi Pembayaran":
    st.header("Administrasi Pembayaran berdasarkan Status Pendaftaran")
    rp = reg.merge(paysum[["registration_id", "status_pembayaran"]], on="registration_id", how="left")
    ct = pd.crosstab(rp["status"], rp["status_pembayaran"])
    ct_long = pd.DataFrame()
    if ct.size:
        ct_long = ct.reset_index().melt(id_vars="status", var_name="Status Pembayaran", value_name="Jumlah")
    c1, c2 = st.columns([2, 1])
    with c1:
        plot(ct_long, lambda: px.bar(ct_long, x="status", y="Jumlah", color="Status Pembayaran",
                                     barmode="stack", text="Jumlah",
                                     title="Status Pembayaran berdasarkan Status Pendaftaran",
                                     labels={"status": "Status Pendaftaran"}),
             "b1", 400, empty="Belum ada data pembayaran (0).")
    with c2:
        if ct.size:
            pct = (pd.crosstab(rp["status"], rp["status_pembayaran"], normalize="index") * 100).round(2)
            st.markdown("**Persentase per status pendaftaran (%)**")
            st.dataframe(pct)

elif menu == "Keuangan Bulanan":
    st.header("Keuangan Bulanan: Pemasukan & Pengeluaran")
    if monthly_all.empty:
        st.info("Belum ada transaksi di jurnal keuangan (`ledger`). Semua angka keuangan ditampilkan Rp 0. "
                "Unggah tabel `ledger` (kolom: tanggal, tipe masuk/keluar, kategori, nominal_idr) untuk mengisinya.")
        monthly = monthly_all
        led = ledger
    else:
        labels = monthly_all["Label"].tolist()
        if len(labels) >= 2:
            lo, hi = st.select_slider("Rentang bulan", options=labels, value=(labels[0], labels[-1]))
        else:
            lo = hi = labels[0]
        i0, i1 = labels.index(lo), labels.index(hi)
        monthly = monthly_all.iloc[i0:i1 + 1].copy()
        start = monthly["Bulan"].iloc[0]
        end = monthly["Bulan"].iloc[-1] + pd.offsets.MonthEnd(0) + pd.Timedelta(hours=23, minutes=59)
        led = ledger[(ledger["tanggal"] >= start) & (ledger["tanggal"] <= end)].copy()

    pem = float(monthly["Pemasukan"].sum()) if len(monthly) else 0.0
    peng = float(monthly["Pengeluaran"].sum()) if len(monthly) else 0.0
    laba = pem - peng
    n_bln = len(monthly)
    kk = [
        kpi("Total Pemasukan", rp_ringkas(pem), f"rata-rata {rp_ringkas(pem / n_bln if n_bln else 0)} / bulan"),
        kpi("Total Pengeluaran", rp_ringkas(peng), f"rata-rata {rp_ringkas(peng / n_bln if n_bln else 0)} / bulan"),
        kpi("Laba Bersih", rp_ringkas(laba), "pemasukan − pengeluaran"),
        kpi("Margin Laba", f"{safe_pct(laba, pem):.1f}%", f"{len(led):,} transaksi · {n_bln} bulan"),
    ]
    cols = st.columns(4)
    for col, k in zip(cols, kk):
        col.markdown(k, unsafe_allow_html=True)
    st.write("")

    def _combo():
        fig = go.Figure()
        fig.add_bar(x=monthly["Label"], y=monthly["Pemasukan"] / 1e6, name="Pemasukan", marker_color=MAROON)
        fig.add_bar(x=monthly["Label"], y=monthly["Pengeluaran"] / 1e6, name="Pengeluaran", marker_color="#D9A66B")
        fig.add_scatter(x=monthly["Label"], y=monthly["Laba Bersih"] / 1e6, name="Laba Bersih",
                        mode="lines+markers", line=dict(color=INK, width=3))
        fig.update_layout(barmode="group", title="Pemasukan, Pengeluaran, dan Laba Bersih per Bulan",
                          yaxis_title="Rp juta")
        return fig
    plot(monthly, _combo, "k1", 380, empty="Belum ada transaksi keuangan (Rp 0).")

    c1, c2 = st.columns(2)
    keluar = led[led["tipe"].fillna("").astype(str).str.lower() == "keluar"].copy()
    keluar["kategori"] = pretty_col(keluar["kategori"].fillna("tanpa kategori")).astype(str).str.title()
    kat = keluar.groupby("kategori")["nominal_idr"].sum().reset_index() if len(keluar) else pd.DataFrame()
    with c1:
        if len(kat):
            kat.columns = ["Kategori", "Nominal"]
            kat["Persen"] = (kat["Nominal"] / kat["Nominal"].sum() * 100).round(1)
            kat = kat.sort_values("Nominal")
        plot(kat, lambda: px.bar(kat, x="Nominal", y="Kategori", orientation="h", text="Persen",
                                 title="Pengeluaran menurut Kategori").update_traces(texttemplate="%{text}%"),
             "k2", 330, titles=False, empty="Belum ada pengeluaran tercatat (Rp 0).")
    with c2:
        pay_f = payments
        if len(payments) and len(monthly):
            pay_f = payments[(payments["tanggal_bayar"] >= start) & (payments["tanggal_bayar"] <= end)]
        mt = pay_f.groupby(pretty_col(pay_f["metode"].fillna("tidak diketahui")))["jumlah_idr"].sum().reset_index() \
            if len(pay_f) else pd.DataFrame()
        if len(mt):
            mt.columns = ["Metode", "Nominal"]
        plot(mt, lambda: donut(mt, "Metode", "Nominal", "Pemasukan menurut Metode Bayar", 330, 0),
             "k3", 330, empty="Belum ada data metode pembayaran (Rp 0).")

    if len(keluar):
        keluar["Bulan"] = keluar["tanggal"].map(month_label)
        stack = keluar.groupby(["Bulan", "kategori"])["nominal_idr"].sum().reset_index()
        stack["Nominal (Rp juta)"] = stack["nominal_idr"] / 1e6
        plot(stack, lambda: px.bar(stack, x="Bulan", y="Nominal (Rp juta)", color="kategori", barmode="stack",
                                   title="Komposisi Pengeluaran per Bulan",
                                   category_orders={"Bulan": monthly["Label"].tolist()},
                                   labels={"kategori": "Kategori"}),
             "k4", 360, titles=False)

    st.subheader("Laporan Bulanan")
    if len(monthly):
        tampil = monthly[["Label", "Pemasukan", "Pengeluaran", "Laba Bersih", "Margin (%)"]].copy()
        total = pd.DataFrame([{"Label": "TOTAL", "Pemasukan": pem, "Pengeluaran": peng,
                               "Laba Bersih": laba, "Margin (%)": round(safe_pct(laba, pem), 1)}])
        csv = pd.concat([tampil, total]).rename(columns={"Label": "Bulan"})
        show = csv.copy()
        for c_ in ("Pemasukan", "Pengeluaran", "Laba Bersih"):
            show[c_] = show[c_].map(rupiah)
        show["Margin (%)"] = show["Margin (%)"].map(lambda v: f"{v:.1f}%".replace(".", ","))
        st.dataframe(show, hide_index=True)
        st.download_button("⬇️ Unduh laporan bulanan (CSV)", csv.to_csv(index=False).encode("utf-8"),
                           "laporan_keuangan_bulanan.csv", mime="text/csv")

        last_tx = ledger["tanggal"].max()
        if pd.notna(last_tx) and last_tx.day < last_tx.days_in_month and monthly["Bulan"].iloc[-1] == last_tx.to_period("M").to_timestamp():
            st.caption(f"Catatan: data {month_label(last_tx)} baru tercatat sampai tanggal {last_tx.day}, "
                       "jadi pemasukan, pengeluaran, dan margin bulan itu belum lengkap.")
        best = monthly.loc[monthly["Laba Bersih"].idxmax()]
        txt = f"Laba bersih tertinggi pada **{best['Label']}** ({rupiah(best['Laba Bersih'])})."
        if len(kat):
            top_k = kat.sort_values("Nominal", ascending=False).iloc[0]
            txt += f" Pengeluaran terbesar: **{top_k['Kategori']}** ({top_k['Persen']:.1f}% dari total pengeluaran)."
        st.info(txt)
        rugi = monthly[monthly["Laba Bersih"] < 0]
        if len(rugi):
            st.warning("Bulan dengan pengeluaran lebih besar dari pemasukan: " + ", ".join(rugi["Label"]) + ".")

    with st.expander("Rincian transaksi"):
        if len(led):
            det = led.sort_values("tanggal", ascending=False).head(500).copy()
            det["tanggal"] = det["tanggal"].dt.strftime("%d/%m/%Y")
            det["nominal_idr"] = det["nominal_idr"].map(lambda v: rupiah(v) if pd.notna(v) else "")
            st.dataframe(det[["tanggal", "tipe", "kategori", "deskripsi", "nominal_idr"]], hide_index=True)
            st.caption("Menampilkan maksimal 500 transaksi terbaru.")
        else:
            st.write("Belum ada transaksi pada rentang ini.")

    if len(payments) and len(ledger):
        tercatat = set(ledger["payment_id"].dropna().astype(str))
        belum = payments[~payments["payment_id"].astype(str).isin(tercatat)]
        if len(belum):
            st.warning(f"{len(belum):,} pembayaran siswa senilai {rupiah(belum['jumlah_idr'].sum())} ada di tabel "
                       "pembayaran tetapi belum tercatat di jurnal keuangan, sehingga belum masuk hitungan pemasukan di atas.")
    st.caption("Catatan: nominal refund tidak tersedia di data, jadi pengembalian dana belum dihitung sebagai pengeluaran.")