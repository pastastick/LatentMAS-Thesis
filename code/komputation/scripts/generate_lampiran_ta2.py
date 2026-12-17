#!/usr/bin/env python3
"""Generate illustrative TA2 appendix samples from tracked JSON/Markdown logs.

Run from any directory:
    python code/komputation/scripts/generate_lampiran_ta2.py

Inputs:
    code/komputation/results/bench/bench_<task>_moi_kv_and_text_lampiran.json
    build/assets/lampiran/bench/<task>_moi_kv_and_text_lampiran.md

Output:
    build/assets/lampiran/lampiran_contoh.tex

The five-question hybrid runs are used only as illustrative transcript sources;
they are not used to calculate the main 100-question results in Chapter IV.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
RESULTS_DIR = Path("code/komputation/results/bench")
TRANSCRIPT_DIR = Path("build/assets/lampiran/bench")
DEFAULT_OUTPUT = Path("build/assets/lampiran/lampiran_contoh.tex")
GITHUB_BENCH_URL = (
    "https://github.com/pastastick/LatentMAS-Thesis/tree/main/"
    "build/assets/lampiran"
)

# Position is the zero-based position in the five-question hybrid run. It also
# determines four sequential call IDs: Planner, Critic, Refiner, Judger.
EXAMPLES = [
    {
        "task": "gsm8k",
        "title": "GSM8K: penalaran matematika",
        "position": 0,
        "key_kind": "scalar",
        "expected_correct": False,
    },
    {
        "task": "arc_challenge",
        "title": "ARC-Challenge: penalaran sains pilihan ganda",
        "position": 1,
        "key_kind": "scalar",
    },
    {
        "task": "humanevalplus",
        "title": "HumanEval+: generasi kode Python",
        "position": 0,
        "key_kind": "code_test",
    },
]
AGENT_CHAIN = ["planner", "critic", "refiner", "judger"]
CALL_HEADER = re.compile(
    r"^### Call (\d{4}) — `([^`]+)` \(([^)]+)\)\s*$", re.MULTILINE
)


def read_json(path: Path) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"JSON sumber tidak ditemukan: {path}")
    with path.open("r", encoding="utf-8") as handle:
        data = json.load(handle)
    if not isinstance(data, dict):
        raise ValueError(f"Struktur JSON bukan objek: {path}")
    return data


def tex_escape(value: Any) -> str:
    """Escape plain text for LaTeX (not math)."""
    text = str(value)
    # Normalize a few typography characters for pdfLaTeX compatibility.
    text = (text.replace("\u2018", "'").replace("\u2019", "'")
                .replace("\u201c", '"').replace("\u201d", '"')
                .replace("\u2013", "--").replace("\u2014", "---")
                .replace("\u00a0", " ").replace("\u2026", "..."))
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
        "`": r"\texttt{\char96}",
    }
    return "".join(replacements.get(char, char) for char in text)


def plain_to_tex(text: str) -> str:
    """Render plain, possibly multiline text in a wrap-friendly style."""
    lines = text.strip().splitlines()
    rendered = []
    for line in lines:
        if line.strip():
            rendered.append(tex_escape(line.strip()) + r"\par")
        else:
            rendered.append(r"\smallskip")
    return "\n".join(rendered)


def markdown_to_tex(text: str) -> str:
    """Small Markdown-to-LaTeX converter for the plain-text model samples."""
    text = text.strip()
    # Preserve math as math instead of escaping its TeX syntax.
    protected: dict[str, str] = {}

    def protect(value: str) -> str:
        token = f"ZXMATH{len(protected)}ZX"
        protected[token] = value
        return token

    text = re.sub(
        r"\$\$(.+?)\$\$",
        lambda m: protect(r"\[" + m.group(1).strip() + r"\]"),
        text,
        flags=re.S,
    )
    text = re.sub(
        r"(?<!\\)\$(?!\$)(.+?)(?<!\\)\$",
        lambda m: protect(r"\(" + m.group(1).strip() + r"\)"),
        text,
        flags=re.S,
    )
    # Preserve common raw LaTeX math fragments emitted without dollar fences.
    text = re.sub(
        r"\\boxed\{([^{}]*)\}",
        lambda m: protect(r"\(\boxed{" + m.group(1) + r"}\)"),
        text,
    )

    rendered_lines: list[str] = []
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            rendered_lines.append(r"\smallskip")
            continue
        if line in {"---", "***", "___"}:
            rendered_lines.append(r"\medskip\hrule\medskip")
            continue
        heading = re.match(r"^#{1,4}\s+(.+)$", line)
        if heading:
            rendered_lines.append(r"\textbf{" + tex_escape(heading.group(1)) + r"}\par")
            continue
        bullet = re.match(r"^(?:[-*]|\d+[.)])\s+(.*)$", line)
        prefix = r"\textbullet\ " if bullet and line.startswith(("-", "*")) else ""
        content = bullet.group(1) if bullet else line
        content = tex_escape(content)
        content = re.sub(r"\*\*(.+?)\*\*", r"\\textbf{\1}", content)
        content = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"\\textit{\1}", content)
        content = re.sub(r"`([^`]+)`", r"\\texttt{\1}", content)
        for token, math_tex in protected.items():
            content = content.replace(token, math_tex)
        rendered_lines.append(prefix + content + r"\par")

    rendered = "\n".join(rendered_lines)
    # Restore protected math that could span multiple lines.
    for token, math_tex in protected.items():
        rendered = rendered.replace(token, math_tex)
    return rendered


def extract_fenced_code(text: str) -> str | None:
    match = re.fullmatch(r"\s*```(?:[\w+-]+)?\s*\n?(.*?)\n?```\s*", text, re.S)
    return match.group(1).strip("\n") if match else None


def code_to_tex(text: str) -> str:
    """Use monospaced, wrapping text while preserving code indentation."""
    lines = text.rstrip().splitlines()
    rendered = []
    for line in lines:
        indent = len(line) - len(line.lstrip(" "))
        prefix = rf"\hspace*{{{0.45 * indent:.2f}em}}" if indent else ""
        rendered.append(prefix + tex_escape(line.lstrip(" ")) + r"\par")
    return "\n".join(rendered)


def load_example(root: Path, config: dict[str, Any]) -> tuple[dict[str, Any], str]:
    task = config["task"]
    stem = f"{task}_moi_kv_and_text_lampiran"
    json_path = root / RESULTS_DIR / f"bench_{stem}.json"
    md_path = root / TRANSCRIPT_DIR / f"{stem}.md"
    data = read_json(json_path)

    meta = data.get("_meta", {})
    if meta.get("task") != task:
        raise ValueError(f"Task metadata tidak cocok di {json_path}")
    if meta.get("latent_mode") != "moi" or meta.get("comm_mode") != "kv_and_text":
        raise ValueError(f"Sumber bukan run MoI hybrid: {json_path}")
    if meta.get("limit") != 5:
        raise ValueError(f"Run lampiran seharusnya limit=5: {json_path}")

    results = data.get("results")
    if not isinstance(results, list) or len(results) != 5:
        raise ValueError(f"Diharapkan tepat 5 hasil pada {json_path}")
    position = int(config["position"])
    result = results[position]
    expected_correct = config.get("expected_correct")
    if expected_correct is not None and result.get("correct") is not expected_correct:
        raise ValueError(
            f"Status contoh tidak sesuai konfigurasi: task={task}, "
            f"position={position}, expected_correct={expected_correct}, "
            f"actual={result.get('correct')}"
        )
    if not md_path.is_file():
        raise FileNotFoundError(f"Transkrip Markdown tidak ditemukan: {md_path}")
    return result, md_path.read_text(encoding="utf-8")


def parse_call_blocks(markdown: str) -> dict[int, dict[str, Any]]:
    matches = list(CALL_HEADER.finditer(markdown))
    calls: dict[int, dict[str, Any]] = {}
    for i, match in enumerate(matches):
        call_id = int(match.group(1))
        role = match.group(2)
        mode = match.group(3)
        end = matches[i + 1].start() if i + 1 < len(matches) else len(markdown)
        block = markdown[match.start():end].strip()
        # Markdown archive repeats some calls verbatim. Keep the first copy.
        if call_id in calls:
            continue

        def section(name: str) -> str:
            pattern = rf"#### {re.escape(name)}\s*\n\s*```text\s*\n(.*?)\n```"
            found = re.search(pattern, block, re.S)
            return found.group(1).strip() if found else ""

        def meta_value(key: str) -> str:
            found = re.search(rf"^- {re.escape(key)}: (.+)$", block, re.M)
            return found.group(1).strip() if found else "-"

        calls[call_id] = {
            "role": role,
            "mode": mode,
            "user_prompt": section("User Prompt"),
            "response": section("Response"),
            "input_tokens": meta_value("input_tokens"),
            "output_tokens": meta_value("output_tokens"),
            "duration_s": meta_value("duration_s"),
        }
    return calls


def link_paragraph() -> str:
    # URL underscores must remain literal inside \href; do not run tex_escape here.
    url = GITHUB_BENCH_URL.replace("%", r"\%").replace("#", r"\#")
    return (
        "Dokumentasi transkrip lengkap dan aset pendukung dapat ditelusuri pada "
        + r"\href{" + url + r"}{folder aset lampiran di GitHub}."
    )


def render_sample(config: dict[str, Any], result: dict[str, Any]) -> str:
    task = config["task"]
    title = config["title"]
    question = result.get("question", "")
    answer = result.get("answer_text", "")
    prediction = result.get("prediction", "")
    gold = result.get("gold", "")

    if not question or not answer:
        raise ValueError(f"Question/answer kosong untuk {task}")

    parts = [rf"\section{{{tex_escape(title)}}}"]
    parts.append(r"\noindent\textbf{Pertanyaan}\par")
    parts.append(r"\begin{kotakrespon}{QA}")
    question_for_display = re.sub(
        r"```python\s*YOUR_PYTHON_CODE\s*```:?",
        "[kode Python mandiri]",
        question,
    )
    question_for_display = re.sub(r"```[\w+-]*\s*\n?", "", question_for_display).replace("```", "")
    parts.append(markdown_to_tex(question_for_display))
    parts.append(r"\end{kotakrespon}")

    parts.append(r"\noindent\textbf{Kunci jawaban / kriteria evaluasi}\par")
    if config["key_kind"] == "code_test":
        key_text = (
            "HumanEval+ tidak menggunakan satu string jawaban kanonis. "
            "Kebenaran keluaran berupa fungsi Python yang memenuhi spesifikasi "
            "soal dan lolos test harness benchmark. Pada contoh ini, status "
            "evaluasi tercatat benar (test harness lulus)."
        )
        parts.append(plain_to_tex(key_text))
    else:
        parts.append(plain_to_tex(str(gold)))

    parts.append(r"\noindent\textbf{ANSWER MAS (keluaran akhir sistem)}\par")
    parts.append(r"\begin{kotakrespon}{Keluaran Judger}")
    fenced = extract_fenced_code(answer) if task == "humanevalplus" else None
    if fenced is not None:
        parts.append(code_to_tex(fenced))
    else:
        parts.append(markdown_to_tex(answer))
    parts.append(r"\end{kotakrespon}")
    status = "lulus" if result.get("correct") is True else "tidak lulus"
    parts.append(
        (
            r"\noindent\textit{Hasil evaluasi pada sampel ini: "
            + status
            + ("; keluaran diuji dengan test harness HumanEval+" if config["key_kind"] == "code_test" else
               r". Prediksi: \texttt{" + tex_escape(str(prediction)) + r"}; kunci: \texttt{" + tex_escape(str(gold)) + "}")
            + r".}\par"
        )
    )
    return "\n\n".join(parts)


def render_agent_chain(root: Path, gsm_result: dict[str, Any], gsm_markdown: str, position: int) -> str:
    calls = parse_call_blocks(gsm_markdown)
    first_call = position * len(AGENT_CHAIN) + 1
    pieces = [
        r"\chapter{Contoh Komunikasi Antar-Agen}",
        r"\label{lamp:komunikasi-agen}",
        (
            "Bagian ini menampilkan satu contoh rantai komunikasi "
            "Planner--Critic--Refiner--Judger pada sampel GSM8K. "
            "Setiap agen menerima instruksi (\\textit{prompt}) yang berbeda. "
            "Mulai agen Critic, konteks dari agen sebelumnya juga diteruskan "
            "sebagai informasi pendukung. Isi berikut ditranskripsikan dari "
            "arsip panggilan LLM."
        ).replace("\u001bprompt\u001b", r"\textit{prompt}"),
        link_paragraph(),
    ]
    for offset, expected_role in enumerate(AGENT_CHAIN):
        call_id = first_call + offset
        call = calls.get(call_id)
        if call is None:
            raise ValueError(
                f"Transkrip komunikasi tidak lengkap: Call {call_id:04d} tidak ditemukan"
            )
        if call["role"] != expected_role:
            raise ValueError(
                f"Urutan agen tidak sesuai pada Call {call_id:04d}: "
                f"{call['role']} != {expected_role}"
            )
        title = expected_role.capitalize()
        pieces.append(rf"\section{{Agen {title}}}")
        pieces.append(
            r"\noindent\textbf{Metadata panggilan:} "
            + f"input {tex_escape(call['input_tokens'])} token; "
            + f"output {tex_escape(call['output_tokens'])} token; "
            + f"durasi {tex_escape(call['duration_s'])} detik.\\par"
        )
        pieces.append(r"\begin{kotakrespon}{Prompt Agen " + title + "}")
        prompt_for_display = re.sub(r"```[\w+-]*\s*\n?", "", call["user_prompt"]).replace("```", "")
        pieces.append(markdown_to_tex(prompt_for_display))
        pieces.append(r"\end{kotakrespon}")
        pieces.append(r"\begin{kotakrespon}{Keluaran Agen " + title + "}")
        response = call["response"]
        fenced = extract_fenced_code(response)
        pieces.append(code_to_tex(fenced) if fenced is not None else markdown_to_tex(response))
        pieces.append(r"\end{kotakrespon}")
    pieces.append(
        r"Catatan: sampel komunikasi ini berasal dari run hybrid lima soal "
        r"\texttt{kv\_and\_text}, yang disediakan untuk ilustrasi transkrip. "
        r"Sampel tersebut bukan pengganti log utama dan tidak digunakan "
        r"untuk menghitung hasil kuantitatif Bab IV."
    )
    return "\n\n".join(pieces)


def generate(root: Path, output: Path) -> None:
    loaded: dict[str, tuple[dict[str, Any], str]] = {}
    for config in EXAMPLES:
        loaded[config["task"]] = load_example(root, config)

    sections = [
        "% Generated by code/komputation/scripts/generate_lampiran_ta2.py",
        "% Do not edit manually; rerun the generator from the repository root.",
        r"\chapter{Contoh QA, Kunci Jawaban, dan Keluaran ANSWER MAS}",
        r"\label{lamp:contoh-qa}",
        (
            "PDF ini menampilkan contoh terpilih agar alur evaluasi dapat "
            "dibaca tanpa memuat seluruh transkrip. Dokumentasi lengkap "
            "tersedia pada arsip Markdown di tautan berikut."
        ),
        link_paragraph(),
        (
            "Contoh di bawah dipilih dari run hybrid MoI dengan lima soal "
            "per benchmark untuk memperlihatkan pertanyaan, kunci atau "
            "kriteria evaluasi, serta keluaran akhir sistem. Sampel "
            "mencakup hasil yang lulus dan tidak lulus. Run ini berfungsi "
            "sebagai pemasok ilustrasi transkrip dan "
            "menggunakan subsampel tersendiri; hasilnya tidak digunakan "
            "untuk tabel atau pengujian kuantitatif utama Bab IV."
        ),
    ]
    for config in EXAMPLES:
        result, _ = loaded[config["task"]]
        sections.append(render_sample(config, result))

    gsm_config = EXAMPLES[0]
    gsm_result, gsm_markdown = loaded["gsm8k"]
    sections.append(
        render_agent_chain(
            root,
            gsm_result,
            gsm_markdown,
            int(gsm_config["position"]),
        )
    )

    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text("\n\n".join(sections).rstrip() + "\n", encoding="utf-8")
    print(f"Lampiran contoh berhasil dibuat: {output}")
    print("Sampel: GSM8K (posisi 1), ARC-C (posisi 2), HumanEval+ (posisi 1)")
    print("Komunikasi agen: GSM8K, Planner -> Critic -> Refiner -> Judger")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--root",
        type=Path,
        default=REPO_ROOT,
        help="Root repository (default: terdeteksi dari lokasi script).",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help="Path output relatif terhadap root repository.",
    )
    args = parser.parse_args()
    root = args.root.resolve()
    output = args.output if args.output.is_absolute() else root / args.output
    try:
        generate(root, output)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
