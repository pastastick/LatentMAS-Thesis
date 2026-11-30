from pathlib import Path
import re
import sys
import shutil
from datetime import datetime

ROOT = Path(".")
TARGETS = [
    ROOT / "build/bab/Bab2.tex",
    ROOT / "build/bab/Bab3.tex",
]
APPLY = "--apply" in sys.argv

# Menghapus komentar untuk keperluan analisis, tetapi mempertahankan
# panjang teks dan posisi newline agar indeks tetap cocok dengan sumber.
def mask_comments(text):
    chars = list(text)
    in_comment = False
    escaped = False

    for i, ch in enumerate(text):
        if in_comment:
            if ch == "\n":
                in_comment = False
            else:
                chars[i] = " "
            continue

        if ch == "%" and not escaped:
            chars[i] = " "
            in_comment = True

        if ch == "\\":
            escaped = not escaped
        else:
            escaped = False

    return "".join(chars)


# Cari semua berkas .tex proyek, tetapi abaikan cadangan dan hasil rusak.
tex_files = [
    p for p in ROOT.rglob("*.tex")
    if ".git" not in p.parts
    and not p.name.endswith((".bak.tex", ".damaged.tex"))
    and ".damaged-" not in p.name
    and p not in TARGETS
]

# Kumpulkan semua referensi dari berkas LaTeX proyek.
references = set()
ref_pattern = re.compile(
    r"\\(?:eqref|ref|autoref|cref|Cref|pageref)\*?\s*\{([^}]+)\}"
)

for path in tex_files + [p for p in TARGETS if p.exists()]:
    text = path.read_text(encoding="utf-8")
    masked = mask_comments(text)
    for match in ref_pattern.finditer(masked):
        for label in match.group(1).split(","):
            references.add(label.strip())

# Hanya lingkungan equation tunggal yang diproses otomatis.
# align sengaja tidak diubah karena setiap baris bisa memiliki label berbeda.
env_pattern = re.compile(
    r"\\begin\{equation\}(.*?)\\end\{equation\}",
    re.DOTALL,
)
label_pattern = re.compile(r"\\label\s*\{([^}]+)\}")

total_changed = 0

for path in TARGETS:
    if not path.exists():
        print(f"[LEWATI] Berkas tidak ditemukan: {path}")
        continue

    original = path.read_text(encoding="utf-8")
    masked = mask_comments(original)
    replacements = []

    for match in env_pattern.finditer(masked):
        block = match.group(0)
        labels = label_pattern.findall(block)

        # Jangan mengubah persamaan tanpa label atau dengan banyak label.
        if len(labels) != 1:
            continue

        label = labels[0].strip()

        if label not in references:
            replacements.append((match.start(), match.end(), label))

    print(f"\n{path}: {len(replacements)} persamaan kandidat")

    for start, end, label in replacements:
        print(f"  - {label}")

    if APPLY and replacements:
        # Buat cadangan unik sebelum mengubah sumber.
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
        backup = path.with_name(path.name + f".before-equation-cleanup-{stamp}.bak")
        shutil.copy2(path, backup)
        print(f"  Cadangan: {backup}")

        updated = original
        # Ganti dari posisi terbesar ke terkecil agar indeks tidak bergeser.
        for start, end, label in reversed(replacements):
            block = updated[start:end]
            block = block.replace(
                r"\begin{equation}", r"\begin{equation*}", 1
            )
            block = block.replace(
                r"\end{equation}", r"\end{equation*}", 1
            )
            updated = updated[:start] + block + updated[end:]

        path.write_text(updated, encoding="utf-8")
        total_changed += len(replacements)

if APPLY:
    print(f"\nSelesai. {total_changed} persamaan diubah.")
else:
    print("\nSIMULASI SAJA — belum ada berkas yang diubah.")
    print("Jika daftar kandidat sudah benar, jalankan ulang dengan --apply.")
