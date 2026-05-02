# pdf_to_latex

PDF to LaTeX converter for math exam papers (SMA/olimpiade).

Converts scanned math worksheet PDFs into compilable `.tex` files using surya-ocr for layout analysis, text detection, and math-aware OCR, with post-processing for section detection, enumerate formatting, and structure cleanup.

## Setup

```bash
uv sync
```

## Usage

```bash
RECOGNITION_BATCH_SIZE=4 uv run python -m pdf_to_latex.pdf_to_tex raw/soal.pdf
```

Output: `output/<stem>/<stem>.tex`

### Environment Variables

| Variable | Default | Description |
|---|---|---|
| `RECOGNITION_BATCH_SIZE` | 4 | Text lines per GPU batch |
| `RECOGNITION_PAGE_BATCH` | 4 | Pages per GPU chunk |
| `POST_PROCESS_MODE` | code | Post-processing: `code`, `hybrid`, `llm` |

## Project Structure

```
src/pdf_to_latex/     — Pipeline modules
  pdf_to_tex.py       — Main orchestrator
  post_process.py     — Structure cleanup (sections, enumerate)
  cross_page.py       — Cross-page sentence merging
  reading_order.py    — Multi-column layout sorting
  tag_parser.py       — Surya tags → LaTeX conversion
  pipeline_helpers.py — Shared utilities
  opencode_post.py    — OpenCode-assisted post-processing
  to_markdown.py      — JSON → Markdown converter
tests/                — Test suite (pytest)
raw/                  — Input PDFs
output/               — Generated .tex, .pdf, and intermediate JSON
```

## Tests

```bash
uv run pytest tests/
```
