"""ETL data mobil untuk analisis harga. Jalankan dengan uv run src/pipeline.py."""
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data/raw/automobileEDA_dirty_training.csv"
OUTPUT = ROOT / "data/processed/automobileEDA_processed.csv"
DATE = "transaction_date"


def load_data():
    return pd.read_csv(RAW)


def inspect_data(df):
    print("1. Pemeriksaan awal")
    print(df.head().to_string(index=False))
    print(f"Ukuran: {len(df)} baris, {len(df.columns)} kolom")
    print(pd.DataFrame({"tipe": df.dtypes, "kosong": df.isna().sum()}).to_string())
    print("Duplikat:", df.duplicated().sum())
    for col in df.select_dtypes(include="object").columns.drop(DATE):
        print(col, df[col].dropna().unique().tolist())


def parse_dates(series):
    # Bulan Inggris diubah menjadi angka agar tidak bergantung pada locale OS.
    months = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
    values = series.str.strip()
    for i, month in enumerate(months, 1):
        values = values.str.replace(f"-{month}-", f"/{i:02}/", regex=False)
    dates = pd.Series(pd.NaT, index=series.index, dtype="datetime64[ns]")
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%m-%d-%Y"):
        dates = dates.fillna(pd.to_datetime(values, format=fmt, errors="coerce"))
    if (dates.isna() & series.notna()).any():
        raise ValueError("Format tanggal tidak dikenal")
    # Gunakan tanggal tengah hanya jika kedua tetangga berselisih dua hari.
    prev, following = dates.shift(), dates.shift(-1)
    gap = dates.isna() & (following - prev == pd.Timedelta(days=2))
    dates.loc[gap] = prev[gap] + pd.Timedelta(days=1)
    if dates.isna().any() or not dates.is_monotonic_increasing:
        raise ValueError("Periksa urutan tanggal dan celah pada data sumber")
    return dates


def clean_data(raw):
    df = raw.drop_duplicates().copy()
    duplicates = len(raw) - len(df)
    df["date_inferred"] = df[DATE].isna().astype(int)
    df[DATE] = parse_dates(df[DATE])
    df = df.dropna(subset=["price"]).copy()
    for col in df.select_dtypes(include="object"):
        df[col] = df[col].str.strip().str.lower().replace("", pd.NA)
    for col in ("make", "num-of-doors"):
        df[col] = df[col].fillna("unknown")

    # Empat mesin rotor tidak memiliki langkah piston konvensional.
    rotor = df["engine-type"].eq("rotor") & df["stroke"].isna()
    df["stroke_not_applicable"] = rotor.astype(int)
    df.loc[rotor, "stroke"] = 0.0

    hp = "horsepower"
    band = "horsepower-binned"
    df["horsepower_imputed"] = df[hp].isna().astype(int)
    medians = df.groupby(band)[hp].transform("median")
    df[hp] = df[hp].fillna(medians)
    # Nilai tanpa kelas melampaui semua tenaga yang sudah berlabel High.
    above_high = df[hp] > df.loc[df[band].eq("high"), hp].max()
    df.loc[df[band].isna() & above_high, band] = "high"

    changed = [c for c in raw if not raw.loc[df.index, c].equals(df[c])]
    print("\n2. Cleaning")
    print(f"Baris: {len(raw)} -> {len(df)} | duplikat dihapus: {duplicates} | "
          f"tanpa harga: {len(raw) - duplicates - len(df)}")
    print(f"Sel kosong: {raw.isna().sum().sum()} -> {df.isna().sum().sum()}")
    print("Kolom berubah:", ", ".join(changed))
    print("Penanda baru:", ", ".join(df.columns.difference(raw.columns)))
    return df.reset_index(drop=True)


def minmax(series):
    span = series.max() - series.min()
    if span == 0:
        return pd.Series(0.0, index=series.index)
    return (series - series.min()) / span


def transform_data(clean):
    df = clean.copy()
    for col in ("horsepower", "curb-weight"):
        df[col + "_minmax"] = minmax(df[col])
    styles = pd.get_dummies(df["body-style"], prefix="body", dtype=int)
    df = pd.concat([df, styles], axis=1)
    print("\n3. Contoh transformasi")
    cols = ["horsepower", "horsepower_minmax", "body-style", *styles.columns]
    print(df[cols].drop_duplicates("body-style").round(6).to_string(index=False))
    return df


def validate(df):
    if df.empty or df.isna().any().any() or df.duplicated().any():
        raise ValueError("Hasil kosong, mengandung nilai kosong atau duplikat")
    if not np.isfinite(df.select_dtypes(include="number").to_numpy()).all():
        raise ValueError("Terdapat nilai numerik tidak hingga")
    if (df[["price", "horsepower", "curb-weight"]] <= 0).any().any():
        raise ValueError("Harga, tenaga dan bobot harus positif")
    for col in ("horsepower_minmax", "curb-weight_minmax"):
        if not df[col].between(0, 1).all():
            raise ValueError(f"Skala tidak valid: {col}")
    if not df.filter(regex="^body_").sum(axis=1).eq(1).all():
        raise ValueError("Setiap mobil harus memiliki satu tipe bodi")


def save_data(df, path=OUTPUT):
    if path.resolve() == RAW.resolve():
        raise ValueError("File mentah tidak boleh ditimpa")
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False, date_format="%Y-%m-%d", lineterminator="\n")
    print(f"\n4. Tersimpan: {path} ({len(df)} baris, {len(df.columns)} kolom)")


def main():
    raw = load_data()
    inspect_data(raw)
    clean = clean_data(raw)
    result = transform_data(clean)
    validate(result)
    save_data(result)


if __name__ == "__main__":
    main()
