# Arsip Aset Lampiran Penelitian

Folder ini memuat aset dan transkrip pendukung lampiran skripsi. PDF hanya menampilkan beberapa contoh representatif; pembaca dapat menelusuri file Markdown di folder `bench/` untuk melihat dokumentasi lebih lengkap.

## Struktur

- `bench/`: transkrip Markdown per benchmark, metode, dan medium komunikasi.
- `lampiran_f_hparam.tex`: sumber LaTeX Lampiran A (hiperparameter dan lingkungan eksekusi).
- `lampiran_contoh.tex`: hasil generator untuk contoh QA, kunci jawaban, keluaran ANSWER MAS, dan komunikasi antar-agen.

Hasil eksperimen dalam format JSON tetap disimpan di `code/komputation/results/bench/`. Folder tersebut memiliki README tersendiri yang menjelaskan struktur JSON dan regenerasi agregat.

## Benchmark

| Nama pada nama file | Benchmark | Jenis tugas |
|---|---|---|
| `gsm8k` | GSM8K | Penalaran matematika |
| `arc_challenge` | ARC-Challenge (ARC-C) | Penalaran sains pilihan ganda |
| `humanevalplus` | HumanEval+ | Generasi kode Python |

## Nama metode dan kondisi

| Nama | Keterangan |
|---|---|
| `raw` | Formulasi representasi laten raw |
| `soft` | Formulasi representasi laten soft |
| `sample` | Formulasi representasi laten sample |
| `moi` | Mixture of Inputs |
| `gumbel` | Eksperimen formulasi Gumbel; bukan salah satu dari lima perlakuan utama Bab IV |
| `mix` | Eksperimen variasi campuran tambahan; bukan bagian dari matriks utama |
| `raw_baseline` | Kondisi baseline satu-agen |
| `raw_text` | Kondisi komunikasi berbasis teks |

## Medium dan akhiran nama file

- `_kv_s0`: eksperimen medium KV-cache dengan seed 0.
- `_text_s0`: eksperimen komunikasi berbasis teks dengan seed 0.
- `_kv_and_text_lampiran`: run hybrid yang digunakan sebagai pemasok transkrip contoh lampiran.
- `s0`: seed eksperimen 0.
- `_lampiran`: data yang disiapkan sebagai sumber ilustrasi lampiran.

Run hybrid `_kv_and_text_lampiran` memakai lima soal per benchmark dan subsampel yang berbeda dari eksperimen utama. Data ini digunakan untuk menampilkan contoh prompt serta keluaran agen; **jangan gunakan untuk menghitung angka hasil utama Bab IV**.

## Cara membaca transkrip Markdown

Berkas transkrip umumnya berisi konfigurasi run, ringkasan hasil, hasil per soal, pertanyaan, prediksi, kunci, dan keluaran sistem. Pada berkas yang memiliki log panggilan, setiap blok `Call` memuat metadata panggilan, system prompt, user prompt, dan response. Nama agen yang digunakan dalam rantai adalah `planner`, `critic`, `refiner`, dan `judger`.

Pada kondisi teks/hybrid, user prompt dan respons masing-masing agen dapat dibaca sebagai komunikasi tekstual. Pada kondisi KV utama, berkas Markdown mendokumentasikan keluaran yang tersedia pada log; jangan menganggapnya sebagai rekaman teks lengkap atas seluruh operasi internal KV-cache.

## Data utama dan data tambahan

Matriks utama Bab IV terdiri atas 15 sel: empat metode KV-cache (`raw`, `soft`, `sample`, `moi`) dan satu pembanding teks (`text`), masing-masing pada tiga benchmark. Folder `bench/` juga menyimpan berkas tambahan seperti baseline, Gumbel, dan eksperimen campuran. Berkas tambahan tersebut tetap dipertahankan sebagai dokumentasi, tetapi bukan semuanya bagian dari matriks perlakuan utama.

Buka `bench/` dan pilih file berdasarkan nama benchmark, metode, serta medium yang diperlukan. Tidak ada keharusan menggunakan semua file dalam folder ini untuk membaca sampel pada PDF.

## Membuat ulang contoh lampiran

Dari direktori utama repository, jalankan:

```bash
python code/komputation/scripts/generate_lampiran_ta2.py
```

Generator membaca tiga JSON hybrid MoI dan transkrip Markdown yang bersesuaian, memeriksa metadata serta status evaluasi sampel, lalu membuat `lampiran_contoh.tex`. File ini memuat contoh QA, kunci/kriteria evaluasi, keluaran akhir Judger, dan satu rangkaian prompt-respons empat agen.

Sampel hybrid berisi lima soal per benchmark dan hanya digunakan sebagai ilustrasi. Jangan gunakan sampel tersebut untuk menghitung ulang hasil kuantitatif utama Bab IV.
