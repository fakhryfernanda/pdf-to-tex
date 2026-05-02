import os
import subprocess
import tempfile
import time
from pathlib import Path

from pdf_to_latex.post_process import post_process


OPENCODE_TIMEOUT = 120
OPENCODE_RETRIES = 1

PROMPT_BASE = """Edit this LaTeX file to fix its document structure. Follow these rules:

1. JOIN BROKEN SENTENCES — paragraphs split across multiple lines should be merged into single paragraphs.
2. ENUMERATE — wrap ALL numbered items (1. 2. 3.) in a SINGLE \\begin{enumerate}...\\end{enumerate} block.
3. COMMENTS — add % Nomor X above each \\item.
4. MC OPTIONS — multiple-choice options (A. B. C. D.) should use \\item[A.] \\item[B.] format inside a nested \\begin{enumerate} (keep original A/B/C/D labels).
5. SECTIONS — if you see PEMBAHASAN, PENYELESAIAN, or KUNCI JAWABAN headers, wrap accordingly with \\section*{{Soal}} and \\section*{{Pembahasan}} (only if >=2 sections).
6. GARBAGE — remove stray fragments like "By Ruangguru", "SMA MARSUDIRINI BEKASI | 2025-2026 | N".
7. MATH — do NOT modify ANY math expressions inside $...$ or \\[...\\].
8. PREAMBLE — do NOT add \\documentclass, \\usepackage, \\begin/end{{document}} — only the body content.
9. EXPLANATIONS — do NOT explain what you did. Just edit the file directly.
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
