import os
import subprocess
import tempfile
import time
from pathlib import Path

from pdf_to_latex.post_process import post_process


OPENCODE_TIMEOUT = 300
OPENCODE_RETRIES = 1

PROMPT_BASE = """Edit this LaTeX file. Output must be ONLY body content (no preamble, no \\documentclass, no \\begin/end{{document}}). Follow these rules exactly — do not ask questions, do not explain:

1. JOIN BROKEN SENTENCES — merge split paragraphs into single paragraphs.
2. ENUMERATE — wrap numbered items (1. 2. 3.) inside \\begin{enumerate}...\\end{enumerate}.
3. COMMENTS — add % Nomor X above each \\item.
4. MC OPTIONS — multiple-choice (A. B. C. D.) use nested \\begin{enumerate}[label=\\Alph*.].
5. SECTIONS — if PEMBAHASAN or PENYELESAIAN or KUNCI JAWABAN headers found, wrap with \\section*{{Soal}} and \\section*{{Pembahasan}} (only if >=2 sections).
6. GARBAGE — remove "By Ruangguru", "SMA ... | 2025-2026 | N", stray digits, page headers/footers.
7. MATH — do NOT modify anything inside $...$ or \\[...\\].
8. IMAGES — keep existing \\includegraphics and \\par\\noindent wrappers unchanged.
9. TABLES — keep existing \\text{{[Tabel...]}} placeholders unchanged.
"""


def get_template_path() -> Path | None:
    path = os.environ.get("POST_PROCESS_TEMPLATE")
    if path:
        return Path(path)
    default = Path(__file__).resolve().parent.parent.parent / "templates" / "default.md"
    return default if default.exists() else None


def load_template(path: Path | None = None) -> str | None:
    template_path = path or get_template_path()
    if template_path is None or not template_path.exists():
        return None
    return template_path.read_text(encoding="utf-8")


def _build_prompt(template_content: str | None = None) -> str:
    if not template_content:
        return PROMPT_BASE
    return PROMPT_BASE + f"\n\nReference template (follow this format):\n{template_content}"


def get_post_process_mode() -> str:
    return os.environ.get("POST_PROCESS_MODE", "code")


def _run_opencode_once(tmp_path: str, prompt: str) -> bool:
    cmd = [
        "opencode", "run",
        "-f", tmp_path,
        "--dangerously-skip-permissions",
        prompt,
    ]
    subprocess.run(cmd, capture_output=True, text=True, timeout=OPENCODE_TIMEOUT)
    return True


def post_process_opencode(text: str, mode: str = "hybrid") -> str:
    if mode == "code":
        return post_process(text)

    template_content = load_template()
    prompt = _build_prompt(template_content)

    if mode == "hybrid":
        preprocessed = post_process(text)
    else:
        preprocessed = text

    tmp_path = None
    for attempt in range(OPENCODE_RETRIES):
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".tex", delete=False, encoding="utf-8"
            ) as f:
                f.write(preprocessed)
                tmp_path = f.name

            if attempt > 0:
                print(f"    OpenCode retry {attempt + 1}/{OPENCODE_RETRIES}...")

            _run_opencode_once(tmp_path, prompt)
            result = Path(tmp_path).read_text(encoding="utf-8")
            return result

        except (subprocess.TimeoutExpired, FileNotFoundError, OSError) as e:
            if attempt == OPENCODE_RETRIES - 1:
                print(f"  OpenCode failed after {OPENCODE_RETRIES} attempts, falling back to code mode")
                return post_process(text)
            time.sleep(5)

        finally:
            if tmp_path:
                tmp = Path(tmp_path)
                if tmp.exists():
                    tmp.unlink()
                    tmp_path = None

    return post_process(text)
