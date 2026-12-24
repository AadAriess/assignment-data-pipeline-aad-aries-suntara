# Pipeline ETL untuk analisis harga mobil

Proyek Data Engineering sesi 3 AI Engineering Bootcamp ini menyiapkan data harga, tanggal transaksi, merek, dimensi, mesin, dan konsumsi bahan bakar mobil. Setiap baris hasil mewakili satu catatan dengan harga teramati.

| Tahap                                   | Baris | Kolom | Sel kosong | Baris duplikat |
| --------------------------------------- | ----: | ----: | ---------: | -------------: |
| CSV mentah                              |   205 |    30 |         17 |              4 |
| Setelah deduplikasi                     |   201 |    30 |         16 |              0 |
| Setelah cleaning dan penambahan penanda |   198 |    33 |          0 |              0 |
| CSV akhir                               |   198 |    40 |          0 |              0 |

## Setup dan eksekusi

Gunakan terminal di folder hasil ekstraksi yang memuat `pyproject.toml`. Siapkan koneksi internet untuk instalasi pertama. Jika belum memiliki uv, jalankan perintah berikut di Ubuntu atau macOS.

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Buka ulang terminal setelah instalasi. Untuk Windows, gunakan `winget install --id=astral-sh.uv -e` di PowerShell. Dari direktori proyek, jalankan perintah berikut.

```bash
uv --version
uv python install 3.12
uv sync --locked
uv run --locked python src/pipeline.py
```

uv membuat lingkungan lokal `.venv` dan memasang versi paket dari `uv.lock`. Tidak perlu mengaktifkan lingkungan secara manual. Jika memakai VS Code, pilih interpreter dari `.venv`. File `requirements.txt` berisi daftar paket yang diekspor dari lockfile.

Terminal menampilkan lima baris pertama, ukuran, nama dan tipe kolom, jumlah sel kosong per kolom, duplikat, kategori unik, perubahan saat cleaning, serta contoh transformasi. Eksekusi ulang cukup dengan perintah terakhir. Pipeline membuat ulang [CSV hasil](data/processed/automobileEDA_processed.csv) dan mempertahankan CSV sumber.

Jalankan lima pengujian berikut untuk memeriksa jumlah data dan harga, tanggal, penanganan nilai kosong, transformasi, serta ekspor dan perlindungan file sumber.

```bash
uv run --locked python -m unittest discover -s tests -v
```

## Sumber dan struktur

Dataset berasal dari `Dataset_Sesi_3.zip`. Pipeline hanya membaca `automobileEDA_dirty_training.csv`.

```text
data-pipeline-assignment/
├── data/
│   ├── raw/automobileEDA_dirty_training.csv
│   └── processed/automobileEDA_processed.csv
├── src/pipeline.py
├── tests/test_pipeline.py
├── documentation/
│   ├── data-flow-diagram.png
│   └── data-flow-diagram.dot
├── .python-version
├── .gitattributes
├── .gitignore
├── pyproject.toml
├── uv.lock
├── requirements.txt
└── README.md
```

## Alur ETL

1. **Extract** — `load_data()` membaca CSV mentah menggunakan Pandas.
2. **Transform** — `inspect_data()` menampilkan profil awal. `clean_data()` menangani masalah kualitas. `transform_data()` menambah fitur dan `validate()` memeriksa hasil sebelum penulisan.
3. **Load** — `save_data()` membuat folder tujuan jika diperlukan dan menulis CSV tanpa indeks.

![Alur pengolahan data otomotif](documentation/data-flow-diagram.png)

## Temuan dan keputusan cleaning

Empat baris identik di seluruh kolom dihapus dengan mempertahankan kemunculan pertama. Salah satu duplikat memiliki merek kosong. Itu sebabnya hanya satu merek perlu diisi setelah deduplikasi.

| Kolom               | Kosong di awal | Penanganan dan alasan                                                                                                                                                                           |
| ------------------- | -------------: | ----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `price`             |              3 | Keluarkan tiga catatan karena harga menjadi target analisis. Mengisi harga buatan akan memengaruhi distribusi target.                                                                           |
| `transaction_date`  |              2 | Urutan harian memungkinkan inferensi 10 Februari dan 21 Mei 2025. Isi hanya jika tanggal sebelum dan sesudah terpaut tepat dua hari. Tandai dengan `date_inferred=1`.                           |
| `make`              |              2 | Isi `unknown` setelah deduplikasi agar tidak menebak merek.                                                                                                                                     |
| `num-of-doors`      |              2 | Pertahankan sebagai kategori teks dan gunakan `unknown` agar jumlah pintu tidak diasumsikan.                                                                                                    |
| `stroke`            |              4 | Keempatnya bermesin rotor. Simpan 0 sebagai kode dengan `stroke_not_applicable=1`. Keluarkan baris bertanda ini saat menghitung statistik langkah piston.                                       |
| `horsepower`        |              3 | Isi median tenaga per kelas setelah membuang baris tanpa harga. Dua nilai kelas low menjadi 73 dan satu medium menjadi 116. Penanda `horsepower_imputed=1` membedakan estimasi dari pengukuran. |
| `horsepower-binned` |              1 | Tenaga 262 melebihi maksimum kelas high yang teramati (207). Beri kelas high dan pertahankan nilai aslinya karena tidak ada bukti kesalahan ukur.                                               |

**Tanggal.** Pandas membaca `transaction_date` sebagai `object`. Pipeline mengonversinya menjadi `datetime64[ns]` dan menulis CSV berformat ISO. Pola `YYYY-MM-DD`, `DD/MM/YYYY`, `MM-DD-YYYY`, dan `DD-Mon-YYYY` dibaca terpisah. Urutan harian dan contoh seperti `01-15-2025` mendukung interpretasi bulan di depan untuk tanggal numerik dengan tanda hubung dan tahun di akhir. Jadi `01-03-2025` berarti 3 Januari. Format asing atau celah yang tidak dapat dipastikan menghentikan proses.

**Kategori.** Hapus spasi di tepi dan gunakan huruf kecil. Contohnya `ALFA-ROMERO` menjadi `alfa-romero`, `dodge  ` menjadi `dodge`, `SEDAN` dan `Sedan` menjadi `sedan`, `RWD` menjadi `rwd`, `Mpfi` menjadi `mpfi`, dan `Medium` menjadi `medium`. Nilai `awd` dan `4wd` tetap terpisah. Beberapa label juga berbeda dari referensi pada posisi baris yang sama. Tanpa ID transaksi bersama, pipeline tidak mengganti label yang valid berdasarkan urutan baris.

## Transformasi dan contoh hasil

Tenaga dan bobot memiliki satuan dan rentang berbeda. Min–max menggunakan `(x - minimum) / (maksimum - minimum)` sehingga keduanya berada pada skala 0–1. Rentang tenaga adalah 48–262 dan bobot 1488–4066. Kolom konstan akan menghasilkan nol. Nilai asli tetap tersedia untuk interpretasi.

Tipe bodi tidak memiliki urutan alami. One-hot encoding menghasilkan lima indikator biner dengan tepat satu nilai aktif per baris. Tabel berikut membulatkan hasil ke enam desimal.

| Nilai awal         | Kolom baru         |    Hasil |
| ------------------ | ------------------ | -------: |
| horsepower = 111   | horsepower_minmax  | 0.294393 |
| curb-weight = 2548 | curb-weight_minmax | 0.411171 |
| horsepower = 154   | horsepower_minmax  | 0.495327 |
| horsepower = 102   | horsepower_minmax  | 0.252336 |

| body-style  | body_convertible | body_hardtop | body_hatchback | body_sedan | body_wagon |
| ----------- | ---------------: | -----------: | -------------: | ---------: | ---------: |
| convertible |                1 |            0 |              0 |          0 |          0 |
| hatchback   |                0 |            0 |              1 |          0 |          0 |
| sedan       |                0 |            0 |              0 |          1 |          0 |
