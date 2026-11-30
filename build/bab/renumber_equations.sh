#!/usr/bin/env bash
set -euo pipefail

FILES=(
  "/root/projects/first-experiment/skripsi/build/bab/Bab2.tex"
  "/root/projects/first-experiment/skripsi/build/bab/Bab3.tex"
)

python3 - "${FILES[@]}" <<'PY'
import re
import sys
import shutil
from pathlib import Path
from collections import defaultdict

paths = [Path(p) for p in sys.argv[1:]]
texts = {}

for path in paths:
    if not path.is_file():
        sys.exit(f"ERROR: File tidak ditemukan: {path}")
    texts[path] = path.read_text(encoding="utf-8")

# Gabungkan isi kedua file agar referensi silang antarbab terdeteksi.
combined = "\n".join(texts.values())

# Hapus komentar LaTeX sebelum mencari label dan referensi.
# Tanda % yang di-escape (\%) tidak dianggap sebagai awal komentar.
def strip_comments(text):
    result = []
    for line in text.splitlines(keepends=True):
        line = re.sub(r"(?<!\\)(?:\\\\)*%.*", lambda m: m.group(0) if False else "", line)
        result.append(line)
    return "".join(result)

# Pemrosesan komentar yang mempertahankan % ter-escape.
def remove_comments(text):
    out = []
    for line in text.splitlines(keepends=True):
        chars = []
        i = 0
        while i < len(line):
            if line[i] == "%":
                # Hitung jumlah backslash tepat sebelum %.
                j = i - 1
                while j >= 0 and line[j] == "\\":
                    j -= 1
                if (i - 1 - j) % 2 == 0:
                    break
            chars.append(line[i])
            i += 1
        out.append("".join(chars))
    return "".join(out)

clean = {p: remove_comments(t) for p, t in texts.items()}
combined_clean = "\n".join(clean.values())

label_pattern = re.compile(r"\\label\s*\{\s*(eq:[^{}\s]+)\s*\}")
ref_pattern = re.compile(
    r"\\(?:eqref|ref|autoref|cref|Cref|vref|pageref)\s*\{([^{}]+)\}"
)

definitions = defaultdict(list)
for path, text in clean.items():
    for match in label_pattern.finditer(text):
        definitions[match.group(1)].append((path, match.start()))

references = set()
for match in ref_pattern.finditer(combined_clean):
    for label in match.group(1).split(","):
        label = label.strip()
        if label.startswith("eq:"):
            references.add(label)

duplicates = {label: locs for label, locs in definitions.items()
              if len(locs) > 1}
undefined = references - definitions.keys()

print("=== HASIL PEMERIKSAAN LABEL PERSAMAAN ===")
print(f"Jumlah label eq: unik: {len(definitions)}")
print(f"Jumlah label yang dirujuk: {len(references & definitions.keys())}")

if duplicates:
    print("\nPERINGATAN: Label duplikat ditemukan:")
    for label, locs in duplicates.items():
        print(f"  {label}")
        for path, pos in locs:
            line = clean[path].count("\n", 0, pos) + 1
            print(f"    {path}:{line}")
else:
    print("Tidak ditemukan label eq: duplikat.")

if undefined:
    print("\nPERINGATAN: Referensi eq: tanpa definisi:")
    for label in sorted(undefined):
        print(f"  {label}")
else:
    print("Tidak ditemukan referensi eq: tanpa definisi.")

# Environment bernomor yang dapat dibuat starred.
# Lingkungan yang sudah starred tidak diubah.
env_pattern = re.compile(
    r"\\begin\{(equation|align|gather|multline|flalign|alignat)\}"
    r"(.*?)"
    r"\\end\{\1\}",
    re.DOTALL
)

changed_total = 0

for path, original in texts.items():
    text = clean[path]
    replacements = []
    for match in env_pattern.finditer(text):
        env = match.group(1)
        body = match.group(2)
        labels = label_pattern.findall(body)

        # Hanya proses persamaan yang memiliki label eq:.
        if not labels:
            continue

        # Jika salah satu label digunakan di tempat lain, pertahankan nomor.
        if any(label in references for label in labels):
            continue

        # Hindari mengubah lingkungan yang sudah mengandung nested environment.
        # Cocok untuk lingkungan persamaan biasa; skip jika ada nested begin/end.
        if re.search(r"\\begin\{(?:equation|align|gather|multline|flalign|alignat)", body):
            print(f"SKIP lingkungan bersarang: {path}")
            continue

        replacements.append((match.start(), match.end(), env, match.group(0)))

    if not replacements:
        print(f"\n{path}: tidak ada persamaan yang perlu diubah.")
        continue

    # Backup file asli sekali, sebelum penulisan.
    backup = path.with_suffix(path.suffix + ".bak")
    shutil.copy2(path, backup)
    print(f"\nBackup: {backup}")

    # Terapkan dari posisi akhir agar offset tidak bergeser.
    updated = original
    for start, end, env, block in reversed(replacements):
        starred = block.replace(
            rf"\begin{{{env}}}",
            rf"\begin{{{env}*}}",
            1
        ).replace(
            rf"\end{{{env}}}",
            rf"\end{{{env}*}}",
            1
        )
        updated = updated[:start] + starred + updated[end:]

    path.write_text(updated, encoding="utf-8")
    changed_total += len(replacements)

    print(f"{path}: {len(replacements)} lingkungan diubah menjadi starred.")

print(f"\nSelesai. Total lingkungan persamaan diubah: {changed_total}")
print("Periksa laporan di atas sebelum melakukan kompilasi LaTeX.")
PY
