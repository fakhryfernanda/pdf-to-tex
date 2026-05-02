# pdf_to_latex

PDF to LaTeX converter for math exam papers (SMA/olimpiade). Uses surya-ocr for layout analysis, text detection, and math-aware OCR — post-processed for section detection, enumerate formatting, and structure cleanup.

## Prerequisites

- Python >= 3.11
- LaTeX distribution (for compiling output): `texlive` or `texlive-most`
- GPU recommended (tested on 7.62GB VRAM)

## Installation

```bash
git clone <repo-url>
cd pdf_to_latex
uv sync
```

## Usage

```bash
uv run python -m pdf_to_latex.pdf_to_tex raw/soal.pdf
```

Output: `output/<stem>/<stem>.tex`

### Environment Variables

| Variable | Default | Description |
|---|---|---|
| `RECOGNITION_BATCH_SIZE` | 4 | Text lines per GPU batch |
| `RECOGNITION_PAGE_BATCH` | 4 | Pages per GPU chunk |
| `POST_PROCESS_MODE` | `code` | Post-processing: `code`, `hybrid`, `llm` |

## Project Structure

```
src/pdf_to_latex/       — Pipeline modules
  pdf_to_tex.py         — Main orchestrator
  post_process.py       — Section detection, enumerate, line joining
  cross_page.py         — Cross-page sentence merging
  reading_order.py      — Multi-column layout sorting
  tag_parser.py         — Surya HTML tags → LaTeX conversion
  pipeline_helpers.py   — Shared utilities (JSON persistence, env helpers)
  opencode_post.py      — Optional OpenCode-assisted post-processing
  to_markdown.py        — JSON → Markdown converter
tests/                  — 156 pytest tests
raw/                    — Input PDFs
output/                 — Generated .tex, .pdf, and intermediate JSON per document
```

## Testing

```bash
uv run pytest tests/
```
