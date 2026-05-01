import os
import re
import sys
from pathlib import Path

# os.environ.setdefault("TORCH_DEVICE", "cpu")
os.environ.setdefault("RECOGNITION_BATCH_SIZE", "4")

import fitz
from PIL import Image

from surya.common.surya.schema import TaskNames
from surya.detection import DetectionPredictor
from surya.foundation import FoundationPredictor
from surya.layout import LayoutPredictor
from surya.recognition import RecognitionPredictor

from tag_parser import convert_surya_tags_to_latex

DPI = 220
BLOCK_FORMULA_LABELS = {"Formula"}
SKIP_LABELS = {"Picture", "Figure", "Page-header", "Page-footer"}
SECTION_LABELS = {"Section-header", "Title"}
LATEX_SPECIAL = re.compile(r"([%&_#])")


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
    text = convert_surya_tags_to_latex(text)
    return LATEX_SPECIAL.sub(r"\\\1", text)


def assemble_page(
    layout_bboxes,
    ocr_lines,
    block_formula_latex: list[tuple[list, str]],
    page_idx: int,
) -> str:
    content_items = []

    # index block formula by bbox for lookup
    formula_by_bbox = {tuple(bbox): latex for bbox, latex in block_formula_latex}

    skip_bboxes = [b.bbox for b in layout_bboxes if b.label in SKIP_LABELS]

    def is_in_skip(bbox):
        x1, y1, x2, y2 = bbox
        for s in skip_bboxes:
            sx1, sy1, sx2, sy2 = s
            if x1 >= sx1 and y1 >= sy1 and x2 <= sx2 and y2 <= sy2:
                return True
        return False

    # position lookup from layout for reading-order-aware sort
    position_map = {tuple(b.bbox): getattr(b, "position", None) for b in layout_bboxes}

    def sort_key(item):
        _, bbox_t, _ = item
        pos = position_map.get(bbox_t)
        if pos is not None:
            return (0, pos)
        # fallback: sort by y then x
        x1, y1, x2, y2 = bbox_t
        return (1, y1)

    # block formulas and skip regions
    for b in layout_bboxes:
        bbox_t = tuple(b.bbox)
        if b.label in BLOCK_FORMULA_LABELS:
            latex = formula_by_bbox.get(bbox_t, r"\text{[formula]}")
            content_items.append((b.bbox[1], bbox_t, f"\\[\n{latex}\n\\]"))
        elif b.label in SKIP_LABELS:
            content_items.append((b.bbox[1], bbox_t, f"% [picture region page {page_idx} bbox {b.bbox}]"))

    # ocr text lines
    for line in ocr_lines:
        bbox = line.bbox
        bbox_t = tuple(bbox)
        if is_in_skip(bbox):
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

        if confidence < 0.5:
            converted += "  % LOW_CONF"

        if label in SECTION_LABELS:
            item = f"\\subsection*{{{converted}}}"
        else:
            item = converted

        content_items.append((bbox[1], bbox_t, item))

    content_items.sort(key=sort_key)
    return "\n\n".join(item for _, _, item in content_items)


def _bbox_contains(outer, inner):
    ox1, oy1, ox2, oy2 = outer
    ix1, iy1, ix2, iy2 = inner
    return ox1 <= ix1 and oy1 <= iy1 and ox2 >= ix2 and oy2 >= iy2


def build_tex(pages_content: list[str], stem: str) -> str:
    lines = [
        r"\documentclass{article}",
        r"\usepackage{amsmath,amssymb,amsfonts}",
        r"\usepackage[utf8]{inputenc}",
        r"\usepackage[T1]{fontenc}",
        r"",
        r"\begin{document}",
        r"",
        rf"\title{{{stem}}}",
        r"\maketitle",
        r"",
    ]
    for i, content in enumerate(pages_content, 1):
        lines.append(f"\\section*{{Halaman {i}}}")
        lines.append(content if content.strip() else r"\textit{(kosong)}")
        lines.append(r"\clearpage")
        lines.append("")
    lines.append(r"\end{document}")
    return "\n".join(lines)


def main(pdf_path: str, out_path: str | None = None):
    pdf_path = Path(pdf_path)
    out_path = Path(out_path) if out_path else pdf_path.with_suffix(".tex")

    import torch

    print("Rendering PDF pages...")
    images = pdf_to_images(str(pdf_path))

    print(f"Layout pass on {len(images)} page(s)...")
    layout_predictor = LayoutPredictor()
    layout_results = layout_predictor(images)
    del layout_predictor
    torch.cuda.empty_cache()

    print("Recognition pass (math enabled)...")
    foundation = FoundationPredictor()
    rec_predictor = RecognitionPredictor(foundation)
    det_predictor = DetectionPredictor()
    rec_results = rec_predictor(images, det_predictor=det_predictor)
    del det_predictor
    torch.cuda.empty_cache()

    pages_content = []
    for page_idx, (image, layout, rec) in enumerate(
        zip(images, layout_results, rec_results), 1
    ):
        print(f"  Page {page_idx}: assembling...")

        # block formulas
        formula_bboxes = [b.bbox for b in layout.bboxes if b.label in BLOCK_FORMULA_LABELS]
        crops = crop_formulas(image, formula_bboxes)
        if crops:
            tasks = [TaskNames.block_without_boxes] * len(crops)
            bboxes = [[[0, 0, c.width, c.height]] for c in crops]
            tex_results = rec_predictor(crops, tasks, bboxes=bboxes)
            block_formula_latex = [
                (bbox, res.text_lines[0].text if res.text_lines else "")
                for bbox, res in zip(formula_bboxes, tex_results)
            ]
        else:
            block_formula_latex = []

        print(f"    {len(formula_bboxes)} block formula(s), {len(rec.text_lines)} text line(s)")

        content = assemble_page(
            layout.bboxes,
            rec.text_lines,
            block_formula_latex,
            page_idx,
        )
        pages_content.append(content)

    tex = build_tex(pages_content, pdf_path.stem)
    out_path.write_text(tex, encoding="utf-8")
    print(f"Saved to {out_path}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: uv run python pdf_to_tex.py <file.pdf> [output.tex]")
        sys.exit(1)
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None)
