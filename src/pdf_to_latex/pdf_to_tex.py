"""PDF to LaTeX Pipeline for Math Worksheets.

Converts scanned math worksheet PDFs into valid, compilable .tex files.
Models are loaded sequentially to stay within a 7.62GB VRAM budget.
Each phase saves intermediate results to output/<stem>/ for debugging.

Pipeline phases:
  1. Layout — LayoutPredictor on all pages → bboxes with labels
  2. Detection — DetectionPredictor on page batches → text line bboxes
  3. Recognition — RecognitionPredictor on page batches → OCR text with math
  4. Image embed — crop Picture/Figure regions, save as PNG, generate \\includegraphics
  5. Cross-page — merge dangling sentences across page breaks
  6. Post-process — fix structure (code or OpenCode-assisted): line join, enumerate, sections, MC grouping
  7. Assembly — build .tex document with proper preamble

Required env vars:
  RECOGNITION_BATCH_SIZE=4     (default: 4)  — text lines per GPU batch
  RECOGNITION_PAGE_BATCH=4    (default: 4)  — pages per GPU chunk (lower = less VRAM)
  POST_PROCESS_MODE=code|null  (default: code) — post-processing mode (code/hybrid/llm)

Usage:
  uv run python -m pdf_to_latex.pdf_to_tex raw/soal.pdf

Known limitations:
  - Table recognition out of scope (placeholder only)
  - Picture/Figure regions are cropped and embedded; small regions (<15% page) are still OCR-processed (not embedded)
  - Cross-page dangling line detection uses heuristics (may miss or over-merge)
  - Tested on 1-column and 2-column layouts only
"""

import gc
import os
import sys
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()
os.environ.setdefault("RECOGNITION_BATCH_SIZE", "4")
os.environ.setdefault("RECOGNITION_PAGE_BATCH", "4")
os.environ.setdefault("POST_PROCESS_MODE", "code")

import fitz
from PIL import Image

from surya.common.surya.schema import TaskNames
from surya.detection import DetectionPredictor
from surya.foundation import FoundationPredictor
from surya.layout import LayoutPredictor
from surya.recognition import RecognitionPredictor

from pdf_to_latex.pipeline_helpers import (
    PLACEHOLDER_LABELS,
    SKIP_LABELS,
    extract_detection_bboxes,
    get_page_batch_size,
    get_recognition_batch_size,
    placeholder_for_label,
    save_phase_json,
    should_rerun_low_confidence,
)
from pdf_to_latex.reading_order import sort_by_reading_order
from pdf_to_latex.tag_parser import convert_surya_tags_to_latex, escape_latex_outside_math, normalize_unicode
from pdf_to_latex.cross_page import merge_across_pages
from pdf_to_latex.image_embed import process_page_images
from pdf_to_latex.post_process import post_process
from pdf_to_latex.opencode_post import get_post_process_mode, post_process_opencode

DPI = 220
BLOCK_FORMULA_LABELS = {"Formula"}
SECTION_LABELS = {"Section-header", "Title"}


def pdf_to_images(pdf_path: str, dpi: int = DPI) -> list[Image.Image]:
    doc = fitz.open(pdf_path)
    images = []
    for page in doc:
        mat = fitz.Matrix(dpi / 72, dpi / 72)
        pix = page.get_pixmap(matrix=mat)
        images.append(Image.frombytes("RGB", [pix.width, pix.height], pix.samples))
    return images


def crop_formulas(image: Image.Image, bboxes: list) -> list[Image.Image]:
    crops = []
    w, h = image.size
    for bbox in bboxes:
        x1, y1, x2, y2 = bbox
        x1, y1 = max(0, x1), max(0, y1)
        x2, y2 = min(w, x2), min(h, y2)
        if x2 > x1 and y2 > y1:
            crops.append(image.crop((x1, y1, x2, y2)))
    return crops


def surya_to_latex_inline(text: str) -> str:
    text = normalize_unicode(text)
    text = convert_surya_tags_to_latex(text)
    return escape_latex_outside_math(text)


def assemble_page(
    layout_bboxes,
    ocr_lines,
    block_formula_latex: list[tuple[list, str]],
    page_idx: int,
    page_width: int,
    image_embeds: dict | None = None,
) -> str:
    content_items = []

    # index block formula by bbox for lookup
    formula_by_bbox = {tuple(bbox): latex for bbox, latex in block_formula_latex}

    skip_bboxes = [b.bbox for b in layout_bboxes if b.label in SKIP_LABELS]
    suppress_bboxes = [b.bbox for b in layout_bboxes if b.label in PLACEHOLDER_LABELS]

    def is_in_skip(bbox):
        x1, y1, x2, y2 = bbox
        for s in skip_bboxes:
            sx1, sy1, sx2, sy2 = s
            if x1 >= sx1 and y1 >= sy1 and x2 <= sx2 and y2 <= sy2:
                return True
        return False

    def is_in_suppress(bbox):
        x1, y1, x2, y2 = bbox
        for s in suppress_bboxes:
            sx1, sy1, sx2, sy2 = s
            if x1 >= sx1 and y1 >= sy1 and x2 <= sx2 and y2 <= sy2:
                return True
        return False

    # block formulas, placeholders, and skip regions
    for b in layout_bboxes:
        bbox_t = tuple(b.bbox)
        if b.label in BLOCK_FORMULA_LABELS:
            latex = formula_by_bbox.get(bbox_t, r"\text{[formula]}")
            content_items.append((b.bbox[1], bbox_t, f"\\[\n{latex}\n\\]"))
        elif b.label in PLACEHOLDER_LABELS:
            embed = (image_embeds or {}).get(bbox_t)
            text = embed if embed else placeholder_for_label(b.label, page_idx)
            content_items.append((b.bbox[1], bbox_t, text))
        elif b.label in SKIP_LABELS:
            content_items.append((b.bbox[1], bbox_t, f"% [skip {b.label} page {page_idx}]"))

    # ocr text lines
    for line in ocr_lines:
        bbox = line.bbox
        bbox_t = tuple(bbox)
        if is_in_skip(bbox) or is_in_suppress(bbox):
            continue
        text = line.text.strip()
        if not text:
            continue
        confidence = getattr(line, "confidence", 1.0)

        label = next(
            (b.label for b in layout_bboxes if _bbox_contains(b.bbox, bbox)),
            "Text",
        )

        converted = surya_to_latex_inline(text)

        if should_rerun_low_confidence(text, confidence):
            converted += "  % LOW_CONF"

        if label in SECTION_LABELS:
            item = f"\\subsection*{{{converted}}}"
        else:
            item = converted

        content_items.append((bbox[1], bbox_t, item))

    content_items = sort_by_reading_order(content_items, page_width)
    return "\n\n".join(item for _, _, item in content_items)


def _bbox_contains(outer, inner):
    ox1, oy1, ox2, oy2 = outer
    ix1, iy1, ix2, iy2 = inner
    return ox1 <= ix1 and oy1 <= iy1 and ox2 >= ix2 and oy2 >= iy2


def build_tex(segments: list[str], stem: str) -> str:
    lines = [
        r"\documentclass{article}",
        r"\usepackage[utf8]{inputenc}",
        r"\usepackage[T1]{fontenc}",
        r"\usepackage{amsmath,amssymb,amsfonts}",
        r"\usepackage{graphicx}",
        r"\usepackage{enumitem}",
        r"",
        r"\begin{document}",
        r"",
        rf"\title{{{stem}}}",
        r"\maketitle",
        r"",
    ]
    for content in segments:
        if content.strip():
            lines.append(content)
        lines.append("")
    lines.append(r"\end{document}")
    return "\n".join(lines)


def main(pdf_path: str, out_path: str | None = None):
    pdf_path = Path(pdf_path)
    stem = pdf_path.stem
    clean_stem = stem.removeprefix("raw-")
    output_dir = Path("output") / clean_stem
    output_dir.mkdir(parents=True, exist_ok=True)
    out_path = Path(out_path) if out_path else output_dir / (clean_stem + ".tex")
    out_path.parent.mkdir(parents=True, exist_ok=True)

    import torch

    print("Rendering PDF pages...")
    images = pdf_to_images(str(pdf_path))

    batch_size = get_recognition_batch_size()
    print(f"RECOGNITION_BATCH_SIZE={batch_size}")

    # ── Phase 1: Layout ──────────────────────────────────────────────
    print(f"Phase 1: Layout pass on {len(images)} page(s)...")
    layout_predictor = LayoutPredictor()
    layout_results = layout_predictor(images)
    del layout_predictor
    gc.collect()
    torch.cuda.empty_cache()

    # ── Phase 2: Detection ───────────────────────────────────────────
    print("Phase 2: Detection pass...")
    det_predictor = DetectionPredictor()
    page_batch = get_page_batch_size()
    detection_results = []
    for i in range(0, len(images), page_batch):
        chunk_imgs = images[i:i + page_batch]
        detection_results.extend(det_predictor(chunk_imgs))
        gc.collect()
        torch.cuda.empty_cache()
        if len(images) > page_batch:
            print(f"  Chunk {i // page_batch + 1}/{(len(images) + page_batch - 1) // page_batch} done")
    bboxes = extract_detection_bboxes(detection_results)
    save_phase_json({"page_count": len(images), "bboxes": bboxes}, output_dir / "detection.json")
    del det_predictor
    gc.collect()
    torch.cuda.empty_cache()

    # ── Phase 3: Recognition + Formulas ──────────────────────────────
    print("Phase 3: Recognition pass (math enabled)...")
    page_batch = get_page_batch_size()
    foundation = FoundationPredictor()
    rec_predictor = RecognitionPredictor(foundation)

    rec_results = []
    for i in range(0, len(images), page_batch):
        chunk_imgs = images[i:i + page_batch]
        chunk_bboxes = bboxes[i:i + page_batch]
        chunk_results = rec_predictor(chunk_imgs, bboxes=chunk_bboxes, recognition_batch_size=batch_size)
        rec_results.extend(chunk_results)
        gc.collect()
        torch.cuda.empty_cache()
        if len(images) > page_batch:
            print(f"  Chunk {i // page_batch + 1}/{(len(images) + page_batch - 1) // page_batch} done")

    pages_content = []
    raw_pages = []
    for page_idx, (image, layout, rec) in enumerate(
        zip(images, layout_results, rec_results), 1
    ):
        print(f"  Page {page_idx}: assembling...")

        formula_bboxes = [b.bbox for b in layout.bboxes if b.label in BLOCK_FORMULA_LABELS]
        crops = crop_formulas(image, formula_bboxes)
        if crops:
            tasks = [TaskNames.block_without_boxes] * len(crops)
            crop_bboxes = [[[0, 0, c.width, c.height]] for c in crops]
            tex_results = rec_predictor(crops, tasks, bboxes=crop_bboxes)
            block_formula_latex = [
                (bbox, res.text_lines[0].text if res.text_lines else "")
                for bbox, res in zip(formula_bboxes, tex_results)
            ]
        else:
            block_formula_latex = []

        print(f"    {len(formula_bboxes)} block formula(s), {len(rec.text_lines)} text line(s)")

        image_embeds = process_page_images(
            image, layout.bboxes, clean_stem, page_idx, output_dir,
        )
        if image_embeds:
            print(f"    {len(image_embeds)} image region(s) embedded")

        content = assemble_page(
            layout.bboxes,
            rec.text_lines,
            block_formula_latex,
            page_idx,
            image.size[0],
            image_embeds=image_embeds,
        )
        pages_content.append(content)
        raw_lines = [line.text.strip() for line in rec.text_lines if line.text.strip()]
        raw_pages.append(raw_lines)

    del rec_predictor
    del foundation
    gc.collect()
    torch.cuda.empty_cache()

    # ── Phase 4: Cross-page continuity ────────────────────────────────
    print(f"Phase 4: Cross-page merge ({len(pages_content)} segments)...")
    merged = merge_across_pages(pages_content, raw_pages)
    print(f"  → {len(merged)} segment(s) after merge")

    # ── Phase 5: Post-process ──────────────────────────────────────────
    post_mode = get_post_process_mode()
    print(f"Phase 5: Post-processing (mode={post_mode})...")
    if post_mode == "code":
        post_processed = [post_process(seg) for seg in merged]
    else:
        post_processed = []
        chunk_size = 2
        for i in range(0, len(merged), chunk_size):
            chunk = merged[i:i + chunk_size]
            combined = "\n\n".join(chunk)
            processed = post_process_opencode(combined, mode=post_mode)
            post_processed.append(processed)
        if len(merged) > chunk_size:
            print(f"  → {len(post_processed)} chunk(s) after opencode")

    # ── Phase 6: Assembly ─────────────────────────────────────────────
    print("Phase 6: Building .tex document...")
    tex = build_tex(post_processed, stem)
    out_path.write_text(tex, encoding="utf-8")
    save_phase_json(
        {"output_path": str(out_path), "pages": len(pages_content), "segments": len(merged)},
        output_dir / "metadata.json",
    )
    print(f"Saved to {out_path}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: uv run python pdf_to_tex.py <file.pdf> [output.tex]")
        sys.exit(1)
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
