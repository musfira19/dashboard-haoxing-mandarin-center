"""Pembersihan data Haoxing Mandarin Center.

Aturan disusun dari profil data mentah (raw.zip) dan langkah di notebook capstone.
Modul ini tidak bergantung pada Streamlit supaya mudah diuji.

Yang dilakukan:
  * assessments  : pembersihan penuh (skor, level, tanggal, duplikat, skor_total, flag)
  * semua tabel  : spasi/kosong, tanggal campur, format Rupiah, boolean, rentang angka,
                   penyeragaman label (huruf besar/kecil, sinonim, salah ketik), ID ganda
  * antar tabel  : registrasi tanpa ringkasan pembayaran dikeluarkan (lihat DROP_REG_TANPA_RINGKASAN)
"""
import difflib
import io
import os
import re
import zipfile
from collections import Counter
from datetime import datetime

import numpy as np
import pandas as pd

# ----------------------------------------------------------------------
# PENGATURAN (silakan ubah sesuai kebutuhan)
# ----------------------------------------------------------------------
# True  : registrasi yang tidak punya baris di registration_payment_summary dikeluarkan
#         (beserta riwayat/penilaian/pembayarannya). Ini yang menghasilkan 1.467 registrasi
#         seperti di notebook. Ubah ke False untuk menyimpan semuanya.
DROP_REG_TANPA_RINGKASAN = True
# ...tetapi hanya bila ringkasan pembayaran mencakup minimal sekian bagian dari registrasi
MIN_CAKUPAN_RINGKASAN = 0.9

RUBRIK = [
    "skor_pelafalan", "skor_kelancaran", "skor_tata_bahasa",
    "skor_kosakata", "skor_nada", "skor_komunikasi",
]
BOBOT = {
    "skor_pelafalan": 0.20, "skor_kelancaran": 0.20, "skor_tata_bahasa": 0.20,
    "skor_kosakata": 0.20, "skor_nada": 0.10, "skor_komunikasi": 0.10,
}
ASSESS_RAW_COLS = [
    "assessment_id", "registration_id", "jenis_penilaian", "tanggal",
    "level_diminta", "level_final_laoshi",
] + RUBRIK

DATE_COLUMNS = {
    "ledger": ["tanggal"],
    "payments": ["tanggal_bayar"],
    "periods": ["tanggal_mulai", "tanggal_selesai", "batas_dp"],
    "refunds": ["tanggal_permintaan"],
    "assessments": ["tanggal"],
    "registrations": ["tanggal_daftar"],
    "reviews": ["tanggal"],
    "students": ["tanggal_daftar_pertama"],
    "status_history": ["waktu_perubahan"],
}
PRIMARY_KEYS = {
    "assessments": "assessment_id", "classes": "class_id",
    "enrollments": "enrollment_id", "ledger": "tx_id", "payments": "payment_id",
    "periods": "period_id", "programs": "program_id", "refunds": "refund_id",
    "registration_items": "item_id", "registration_payment_summary": "registration_id",
    "registrations": "registration_id", "reviews": "review_id",
    "status_history": "history_id", "students": "student_id",
    "teachers": "teacher_id", "users": "user_id", "laporan_bulanan": "bulan",
}

# Kolom uang (format Rp / titik ribuan / koma desimal -> angka)
MONEY_COLUMNS = {
    "payments": ["jumlah_idr"],
    "ledger": ["nominal_idr"],
    "registration_items": ["harga_idr"],
    "registrations": ["harga_total_idr"],
    "registration_payment_summary": ["harga_total_idr", "total_dibayar", "sisa_tagihan"],
    "programs": ["harga_idr"],
}
# Kolom ya/tidak -> True/False
BOOL_COLUMNS = {
    "registrations": ["butuh_asrama"],
    "refunds": ["sudah_ikut_kelas", "dapat_dipertimbangkan"],
    "students": ["is_archived"],
    "programs": ["is_aktif", "butuh_pretest"],
    "users": ["is_aktif"],
}
# Rentang wajar; di luar rentang -> dikosongkan
NUMERIC_RANGES = {
    "students": {"usia": (5, 80)},
    "reviews": {"rating": (1, 5)},
    "classes": {"kuota": (1, 500)},
}

# Kolom kategori yang diseragamkan
CATEGORICAL_COLS = {
    "registrations": ["status", "jenis_siswa", "mode_belajar", "pretest_status"],
    "students": ["status", "alamat_kota"],
    "status_history": ["status_lama", "status_baru", "tahap_batal", "alasan_kategori"],
    "refunds": ["alasan"],
    "payments": ["metode", "jenis"],
    "ledger": ["tipe", "kategori"],
    "reviews": ["label_sentimen"],
    "registration_payment_summary": ["status_pembayaran"],
    "programs": ["jenis"],
}

# ----------------------------------------------------------------------
# KAMUS PENYERAGAMAN LABEL  (silakan tambah/ubah sesuai data Haoxing)
#   CANONICAL : label baku yang dipakai dashboard
#   SYNONYMS  : kata lain (huruf kecil) -> label baku
# Kata yang mirip label baku (salah ketik) dicocokkan otomatis.
# Kolom tanpa CANONICAL: varian huruf/spasi/garis bawah disamakan ke bentuk TERBANYAK.
# ----------------------------------------------------------------------
_STATUS = ["aktif", "selesai", "batal", "terdaftar", "calon"]
CANONICAL = {
    "status": _STATUS,
    "status_lama": _STATUS,
    "status_baru": _STATUS,
    "status_pembayaran": ["lunas", "belum lunas"],
    "jenis_siswa": ["baru", "lanjutan"],
    "mode_belajar": ["offline", "online", "hybrid"],
    "metode": ["transfer", "tunai", "qris"],
    "tipe": ["masuk", "keluar"],
    "label_sentimen": ["positif", "negatif", "netral"],
}
_STATUS_SYN = {
    "cancel": "batal", "canceled": "batal", "cancelled": "batal",
    "dibatalkan": "batal", "batalkan": "batal", "membatalkan": "batal",
    "daftar": "terdaftar", "mendaftar": "terdaftar", "registered": "terdaftar",
    "active": "aktif", "berjalan": "aktif", "berlangsung": "aktif",
    "lulus": "selesai", "tamat": "selesai", "completed": "selesai",
    "complete": "selesai", "finished": "selesai", "done": "selesai",
    "lead": "calon", "prospek": "calon", "prospect": "calon",
}
SYNONYMS = {
    "status": _STATUS_SYN,
    "status_lama": _STATUS_SYN,
    "status_baru": _STATUS_SYN,
    "status_pembayaran": {
        "paid": "lunas", "sudah lunas": "lunas", "lunas semua": "lunas",
        "unpaid": "belum lunas", "belum bayar": "belum lunas",
        "belum dibayar": "belum lunas", "pending": "belum lunas",
    },
    "jenis_siswa": {"new": "baru", "siswa baru": "baru",
                    "lama": "lanjutan", "returning": "lanjutan", "continue": "lanjutan"},
    "mode_belajar": {"tatap muka": "offline", "luring": "offline", "onsite": "offline",
                     "daring": "online", "zoom": "online", "virtual": "online",
                     "campuran": "hybrid", "blended": "hybrid"},
    "metode": {"tf": "transfer", "transfer bank": "transfer", "bank transfer": "transfer",
               "cash": "tunai", "kas": "tunai", "qr": "qris", "qr code": "qris"},
    "tipe": {"in": "masuk", "pemasukan": "masuk", "out": "keluar", "pengeluaran": "keluar"},
    "label_sentimen": {"pos": "positif", "positive": "positif", "neg": "negatif",
                       "negative": "negatif", "neu": "netral", "neutral": "netral"},
}

# Nama kolom lain (mis. hasil unduhan dari web sistem) -> nama kolom yang dipakai dashboard.
# Hanya dipakai bila kolom baku belum ada.
COLUMN_ALIASES = {
    "ledger": {
        "tx_date": "tanggal", "date": "tanggal", "tanggal_transaksi": "tanggal",
        "tx_type": "tipe", "type": "tipe", "jenis_transaksi": "tipe",
        "category": "kategori", "description": "deskripsi", "keterangan": "deskripsi",
        "amount_idr": "nominal_idr", "amount": "nominal_idr", "nominal": "nominal_idr",
        "jumlah": "nominal_idr", "transaction_id": "tx_id",
    },
    "payments": {
        "payment_date": "tanggal_bayar", "paid_at": "tanggal_bayar", "date": "tanggal_bayar",
        "amount_idr": "jumlah_idr", "amount": "jumlah_idr",
        "method": "metode", "payment_method": "metode",
        "type": "jenis", "payment_type": "jenis",
    },
}
# Kata di nama file/sheet -> tabel (mis. "laporan-ledger-all.csv" -> ledger)
TABLE_ALIASES = {
    "jurnal": "ledger", "keuangan": "ledger", "kas": "ledger",
    "pembayaran": "payments", "payment": "payments",
    "student": "students", "siswa": "students",
    "registration": "registrations", "registrasi": "registrations", "pendaftaran": "registrations",
    "review": "reviews", "ulasan": "reviews",
    "assessment": "assessments", "penilaian": "assessments",
    "refund": "refunds", "class": "classes", "kelas": "classes",
    "teacher": "teachers", "pengajar": "teachers", "program": "programs",
    "period": "periods", "periode": "periods", "enrollment": "enrollments", "user": "users",
}
KNOWN_TABLES = sorted(PRIMARY_KEYS)

# Kolom minimal yang dipakai dashboard
REQUIRED_COLS = {
    "registrations": ["registration_id", "status"],
    "status_history": ["alasan_kategori", "tahap_batal"],
    "refunds": ["alasan"],
    "assessments": ["jenis_penilaian", "level_diminta", "level_final_laoshi", "skor_total"],
    "registration_payment_summary": ["registration_id", "status_pembayaran"],
}


# ----------------------------------------------------------------------
# Fungsi normalisasi
# ----------------------------------------------------------------------
def normalisasi_level(nilai):
    cocok = re.fullmatch(r"(?i)shuo\s*(\d+)", str(nilai).strip())
    if cocok and 1 <= int(cocok.group(1)) <= 5:
        return f"Shuo {int(cocok.group(1))}"
    return np.nan


def normalisasi_tanggal(nilai):
    s = str(nilai).strip()
    if not s or s.lower() in ("nan", "nat", "none"):
        return pd.NaT
    if re.match(r"^\d{4}-\d{2}-\d{2}", s):
        s = s[:10]
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y"):
        try:
            return pd.Timestamp(datetime.strptime(s, fmt))
        except ValueError:
            continue
    return pd.NaT


def parse_tanggal(nilai):
    """Tanggal dengan jam dibaca apa adanya; format dd/mm/yyyy dibaca hari-dulu."""
    if isinstance(nilai, (pd.Timestamp, datetime)):
        return pd.Timestamp(nilai)
    s = str(nilai).strip()
    if re.match(r"^\d{4}-\d{2}-\d{2}[ T]\d", s):
        return pd.to_datetime(s, errors="coerce")
    hasil = normalisasi_tanggal(s)
    if pd.isna(hasil) and s and s.lower() not in ("nan", "nat", "none"):
        hasil = pd.to_datetime(s, errors="coerce")
    return hasil


def parse_rupiah(v):
    """'Rp150.000' | 'Rp 800.000' | '500.000,00' | '1.250.000' | 350000 -> angka."""
    if isinstance(v, (int, float, np.integer, np.floating)):
        return np.nan if pd.isna(v) else float(v)
    s = str(v).strip().lower()
    if not s or s in ("nan", "none", "nat"):
        return np.nan
    neg = s.startswith("-") or (s.startswith("(") and s.endswith(")"))
    s = re.sub(r"rp\.?|idr|\s", "", s).strip("()-")
    if "," in s and "." in s:
        if s.rfind(",") > s.rfind("."):          # 1.250.000,50
            s = s.replace(".", "").replace(",", ".")
        else:                                     # 1,250,000.50
            s = s.replace(",", "")
    elif "," in s:
        s = s.replace(",", ".") if re.search(r",\d{1,2}$", s) else s.replace(",", "")
    elif "." in s and re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
        s = s.replace(".", "")                    # 150.000
    try:
        x = float(s)
    except ValueError:
        return np.nan
    return -x if neg else x


def _to_bool(v):
    if isinstance(v, (bool, np.bool_)):
        return bool(v)
    s = str(v).strip().lower()
    if s in ("true", "1", "ya", "y", "yes", "benar", "t"):
        return True
    if s in ("false", "0", "tidak", "no", "n", "tdk", "salah", "f"):
        return False
    return pd.NA


def _strip(x):
    return re.sub(r"\s+", " ", x).strip() if isinstance(x, str) else x


def unify_labels(series, col):
    """Seragamkan label: kamus baku/sinonim/salah ketik, atau bentuk terbanyak."""
    canon = CANONICAL.get(col, [])
    syn = SYNONYMS.get(col, {})
    s = series.astype("object").apply(_strip)
    changes = Counter()

    if canon:
        def f(x):
            if not isinstance(x, str):
                return x
            v = re.sub(r"[\s_\-]+", " ", x).strip().lower()
            if v in canon:
                return v
            if v in syn:
                return syn[v]
            m = difflib.get_close_matches(v, canon + list(syn), n=1, cutoff=0.82)
            return syn.get(m[0], m[0]) if m else v
        out = s.apply(f)
    else:
        key = s.apply(lambda x: re.sub(r"[\s_\-]+", " ", x).lower() if isinstance(x, str) else x)
        rep = {k: g.value_counts().index[0] for k, g in s.groupby(key)}
        out = key.map(rep).where(key.notna(), s)

    diff = (out != s) & s.notna()
    for a, b in zip(s[diff], out[diff]):
        if str(a).lower() != str(b).lower() or a != b:
            changes[f"{a}→{b}"] += 1
    return out, changes


# ----------------------------------------------------------------------
# Pembersihan
# ----------------------------------------------------------------------
def clean_assessments(df_in):
    missing = [c for c in ASSESS_RAW_COLS if c not in df_in.columns]
    if missing:
        raise ValueError("Tabel assessments tidak memiliki kolom: " + ", ".join(missing))
    df = df_in.copy()

    # 1. Skor: koma desimal -> titik, lalu numerik
    for c in RUBRIK:
        df[c] = pd.to_numeric(
            df[c].astype(str).str.strip().str.replace(",", ".", regex=False),
            errors="coerce",
        )

    # 2. Skor di luar 0-100 -> NaN (id dicatat untuk flag)
    mask_invalid = (df[RUBRIK] < 0) | (df[RUBRIK] > 100)
    invalid_ids = set(df.loc[mask_invalid.any(axis=1), "assessment_id"].astype(str))
    df[RUBRIK] = df[RUBRIK].mask(mask_invalid)

    # 3. Standardisasi level dan tanggal
    df["level_diminta"] = df["level_diminta"].apply(normalisasi_level)
    df["level_final_laoshi"] = df["level_final_laoshi"].apply(normalisasi_level)
    df["tanggal"] = pd.to_datetime(df["tanggal"].apply(normalisasi_tanggal), errors="coerce")
    df["jenis_penilaian"] = unify_labels(df["jenis_penilaian"], "jenis_penilaian")[0]

    # 4. Duplikat: pertahankan penilaian terbaru per registrasi & jenis
    n_sebelum = len(df)
    df = df.sort_values(
        ["registration_id", "jenis_penilaian", "tanggal", "assessment_id"],
        ascending=[True, True, False, False],
    )
    df = df.drop_duplicates(subset=["registration_id", "jenis_penilaian"], keep="first")
    n_duplikat = n_sebelum - len(df)

    # 5. Skor total berbobot (hanya jika keenam aspek ada)
    lengkap = df[RUBRIK].notna().all(axis=1)
    df["skor_total"] = np.nan
    df.loc[lengkap, "skor_total"] = sum(
        df.loc[lengkap, k] * w for k, w in BOBOT.items()
    ).round(1)

    # 6. Flag kualitas data
    df["flag_data"] = ""
    df.loc[df[RUBRIK].isna().any(axis=1), "flag_data"] = "skor_hilang"
    df.loc[df["assessment_id"].astype(str).isin(invalid_ids), "flag_data"] = "skor_di_luar_rentang"

    df = df.sort_values("assessment_id").reset_index(drop=True)
    info = {
        "duplikat_dihapus": int(n_duplikat),
        "skor_di_luar_rentang": int((df["flag_data"] == "skor_di_luar_rentang").sum()),
        "skor_hilang": int((df["flag_data"] == "skor_hilang").sum()),
    }
    return df, info


def clean_generic(name, df_in):
    df = df_in.copy()
    notes = []

    # teks: spasi rapi, kosong -> NaN
    text_cols = [c for c in df.columns
                 if df[c].dtype == object or pd.api.types.is_string_dtype(df[c])]
    for c in text_cols:
        df[c] = df[c].apply(lambda x: x.strip() if isinstance(x, str) else x)
        df[c] = df[c].replace(r"^\s*$", np.nan, regex=True)

    # label kategori
    label_changes = Counter()
    for col in CATEGORICAL_COLS.get(name, []):
        if col in df.columns:
            df[col], ch = unify_labels(df[col], col)
            label_changes.update(ch)
    if label_changes:
        top = sorted(label_changes.items(), key=lambda kv: -kv[1])[:8]
        notes.append("label diseragamkan: " + ", ".join(f"{k} ({v})" for k, v in top))

    # tanggal
    for col in DATE_COLUMNS.get(name, []):
        if col in df.columns and not pd.api.types.is_datetime64_any_dtype(df[col]):
            df[col] = pd.to_datetime(df[col].apply(parse_tanggal), errors="coerce")

    # uang
    uang = []
    for col in MONEY_COLUMNS.get(name, []):
        if col in df.columns and not pd.api.types.is_numeric_dtype(df[col]):
            df[col] = df[col].apply(parse_rupiah)
            if df[col].dropna().mod(1).eq(0).all():
                df[col] = df[col].astype("Int64")
            uang.append(col)
    if uang:
        notes.append("format Rupiah → angka: " + ", ".join(uang))

    # boolean
    for col in BOOL_COLUMNS.get(name, []):
        if col in df.columns:
            df[col] = df[col].apply(_to_bool).astype("boolean")

    # rentang angka
    for col, (lo, hi) in NUMERIC_RANGES.get(name, {}).items():
        if col in df.columns:
            v = pd.to_numeric(df[col].astype(str).str.replace(",", ".", regex=False), errors="coerce")
            bad = int(((v < lo) | (v > hi)).sum())
            v = v.mask((v < lo) | (v > hi))
            df[col] = v.astype("Int64") if v.dropna().mod(1).eq(0).all() else v
            if bad:
                notes.append(f"{col} di luar {lo}-{hi} dikosongkan: {bad}")

    # ID ganda
    n_dup = 0
    pk = PRIMARY_KEYS.get(name)
    if pk and pk in df.columns:
        dup = df.duplicated(subset=[pk], keep="last")
        n_dup = int(dup.sum())
        df = df[~dup].reset_index(drop=True)
        if n_dup:
            notes.append(f"ID ganda dihapus: {n_dup}")
    return df, {"duplikat_dihapus": n_dup, "notes": notes}


# ----------------------------------------------------------------------
# Pembacaan file (ZIP / Excel / CSV)
# ----------------------------------------------------------------------
def is_raw(path):
    p = "/" + path.replace("\\", "/").lower()
    stem = os.path.splitext(os.path.basename(p))[0]
    return "/raw/" in p or stem.endswith("_raw")


def table_name_ex(label):
    """Nama tabel dari nama file/sheet. Mengembalikan (nama, apakah_dikenali_dari_alias)."""
    s = os.path.splitext(os.path.basename(label))[0].lower().strip()
    s = re.sub(r"\s*\(\d+\)$", "", s)
    n = re.sub(r"[^a-z0-9]+", "_", s).strip("_")
    n = re.sub(r"_raw$", "", n)
    if n in KNOWN_TABLES:
        return n, False
    hits = [k for k in KNOWN_TABLES if re.search(rf"(^|_){re.escape(k)}(_|$)", n)]
    if hits:                                   # mis. laporan_ledger_all -> ledger
        return max(hits, key=len), True
    for t in n.split("_"):
        if t in TABLE_ALIASES:
            return TABLE_ALIASES[t], True
    return n, False


def table_name(label):
    return table_name_ex(label)[0]


def rename_columns(name, df):
    """Rapikan nama kolom (huruf kecil, snake_case) dan terapkan alias kolom."""
    mapping = {}
    norm = {c: re.sub(r"[\s\-]+", "_", str(c).strip().lower()) for c in df.columns}
    df = df.rename(columns=norm)
    for src, dst in COLUMN_ALIASES.get(name, {}).items():
        if src in df.columns and dst not in df.columns:
            df = df.rename(columns={src: dst})
            mapping[src] = dst
    return df, mapping


def _read_csv(content, raw):
    last = None
    for enc in ("utf-8-sig", "latin-1"):
        try:
            if raw:
                return pd.read_csv(io.BytesIO(content), dtype=str,
                                   keep_default_na=False, encoding=enc)
            return pd.read_csv(io.BytesIO(content), encoding=enc)
        except UnicodeDecodeError as e:
            last = e
    raise ValueError(f"Encoding file tidak dikenali: {last}")


def read_bundle(items):
    """items: list of (nama_file, bytes). Mengembalikan list entry tabel."""
    entries = []
    for path, content in items:
        base = os.path.basename(path)
        low = path.replace("\\", "/").lower()
        if "__macosx" in low or base.startswith("~$") or base.startswith("."):
            continue
        ext = os.path.splitext(base)[1].lower()

        if ext == ".zip":
            with zipfile.ZipFile(io.BytesIO(content)) as z:
                sub = [(f"{path}/{n}", z.read(n)) for n in z.namelist() if not n.endswith("/")]
            entries.extend(read_bundle(sub))
        elif ext == ".csv":
            raw = is_raw(path)
            try:
                df = _read_csv(content, raw)
            except Exception as e:
                raise ValueError(f"Gagal membaca {base}: {e}")
            nm, via = table_name_ex(base)
            entries.append({"name": nm, "raw": raw, "df": df, "source": base, "via_alias": via})
        elif ext in (".xlsx", ".xls"):
            try:
                sheets = pd.read_excel(io.BytesIO(content), sheet_name=None)
            except ImportError:
                raise ValueError("Membaca file Excel membutuhkan paket `openpyxl`. Tambahkan baris `openpyxl` ke "
                                 "requirements.txt di repositori (lalu reboot aplikasi), atau unggah data dalam bentuk ZIP/CSV.")
            except Exception as e:
                raise ValueError(f"Gagal membaca {base}: {e}")
            for sheet, df in sheets.items():
                raw = is_raw(path) or sheet.lower().endswith("_raw")
                nm, via = table_name_ex(sheet)
                entries.append({"name": nm, "raw": raw, "df": df,
                                "source": f"{base} [{sheet}]", "via_alias": via})
    return entries


def assemble_and_clean(entries):
    chosen = {}
    for e in entries:                       # data mentah menggantikan data bersih
        k = e["name"]
        if k not in chosen or e["raw"] >= chosen[k]["raw"]:
            chosen[k] = e

    tables, notes, awal, jenis, sumber = {}, {}, {}, {}, {}
    for name, e in sorted(chosen.items()):
        df, ren = rename_columns(name, e["df"])
        awal[name], sumber[name] = len(df), e["source"]
        pre = []
        if e.get("via_alias"):
            pre.append(f"dikenali sebagai tabel `{name}` dari nama file")
        if ren:
            pre.append("kolom diseragamkan: " + ", ".join(f"{a}→{b}" for a, b in ren.items()))
        if name not in KNOWN_TABLES:
            pre.append("nama tabel tidak dikenali dashboard (tidak dipakai)")
        if name == "assessments" and (e["raw"] or "flag_data" not in df.columns):
            df, info = clean_assessments(df)
            notes[name] = [
                f"duplikat dihapus: {info['duplikat_dihapus']}",
                f"baris skor di luar rentang: {info['skor_di_luar_rentang']}",
                f"baris skor kosong: {info['skor_hilang']}",
            ]
        else:
            df, info = clean_generic(name, df)
            notes[name] = info["notes"]
        notes[name] = pre + notes[name]
        tables[name] = df
        jenis[name] = e["raw"] or bool(notes[name])

    # Konsistensi antar tabel
    if (DROP_REG_TANPA_RINGKASAN and "registrations" in tables
            and "registration_payment_summary" in tables):
        reg_ids = set(tables["registrations"]["registration_id"].astype(str))
        valid = set(tables["registration_payment_summary"]["registration_id"].astype(str))
        buang = reg_ids - valid
        cakupan = (len(reg_ids) - len(buang)) / len(reg_ids) if reg_ids else 1.0
        # Hanya dikeluarkan bila ringkasan mencakup hampir semua registrasi (selisih kecil).
        # Jika ringkasan kosong/sedikit (mis. data baru), semua registrasi tetap dipakai.
        if buang and cakupan >= MIN_CAKUPAN_RINGKASAN:
            for name, df in tables.items():
                if "registration_id" in df.columns and name != "registration_payment_summary":
                    ada = df["registration_id"].astype(str).isin(buang)
                    if ada.any():
                        tables[name] = df[~ada].reset_index(drop=True)
                        notes[name].append(
                            f"{int(ada.sum())} baris dikeluarkan: registrasi tanpa ringkasan pembayaran")
                        jenis[name] = True
        elif buang:
            notes["registrations"].append(
                f"ringkasan pembayaran baru mencakup {cakupan * 100:.0f}% registrasi, "
                "jadi tidak ada registrasi yang dikeluarkan")
            jenis["registrations"] = True

    rows = [{
        "Tabel": name, "Sumber": sumber[name],
        "Jenis": "Mentah → dibersihkan" if jenis[name] else "Bersih",
        "Baris awal": awal[name], "Baris akhir": len(tables[name]),
        "Catatan": "; ".join(notes[name]) if notes[name] else "-",
    } for name in tables]
    return tables, pd.DataFrame(rows)


def validate(tables):
    problems = []
    for name, cols in REQUIRED_COLS.items():
        if name not in tables:
            problems.append(f"Tabel `{name}` tidak ditemukan.")
            continue
        miss = [c for c in cols if c not in tables[name].columns]
        if miss:
            problems.append(f"Tabel `{name}` kekurangan kolom: " + ", ".join(miss))
    return problems


# Kolom data pribadi: tidak ikut diekspor lewat tombol "Unduh data bersih"
PII_COLUMNS = {
    "students": ["nama", "kontak"],
    "teachers": ["nama"],
    "users": ["nama", "email"],
}


def export_clean_zip(tables):
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name, df in tables.items():
            df = df.drop(columns=[c for c in PII_COLUMNS.get(name, []) if c in df.columns])
            z.writestr(f"clean/{name}.csv", df.to_csv(index=False))
    return buf.getvalue()