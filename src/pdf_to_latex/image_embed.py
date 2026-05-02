"""Image cropping, classification, deduplication, and LaTeX embedding.

Extracts Picture/Figure regions from rendered PIL images (Surya bbox
coordinates), classifies them as diagram vs math-like, deduplicates
overlapping regions, saves as PNG, and generates \\includegraphics LaTeX.
"""

from pathlib import Path

from PIL import Image


def classify_region(bbox, page_width: int, page_height: int) -> str:
    """Classify a region as 'diagram' or 'math' using size and aspect ratio.

    Conservative — defaults to 'diagram' so genuine diagrams get embedded.
    Only returns 'math' for regions that are clearly math-like:
      - Tall and tiny (e.g. integral sign, fraction): area < 2%, aspect > 1.5
      - Very narrow and small (e.g. single character): width < 5%, area < 5%
    """
    x1, y1, x2, y2 = bbox
    bw = max(x2 - x1, 1)
    bh = max(y2 - y1, 1)
    area_ratio = (bw * bh) / (max(page_width * page_height, 1))
    aspect = bh / bw

    if area_ratio > 0.15:
        return "diagram"
    if area_ratio < 0.005:
        return "math"
    if area_ratio < 0.02 and aspect > 1.5:
        return "math"
    if bw < page_width * 0.05 and area_ratio < 0.05:
        return "math"
    return "diagram"


def _iou(a, b) -> float:
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    xi1 = max(ax1, bx1)
    yi1 = max(ay1, by1)
    xi2 = min(ax2, bx2)
    yi2 = min(ay2, by2)
    inter = max(0, xi2 - xi1) * max(0, yi2 - yi1)
    area_a = (ax2 - ax1) * (ay2 - ay1)
    area_b = (bx2 - bx1) * (by2 - by1)
    union = area_a + area_b - inter
    return inter / union if union > 0 else 0.0


def _union_bbox(a, b):
    return (
        min(a[0], b[0]),
        min(a[1], b[1]),
        max(a[2], b[2]),
        max(a[3], b[3]),
    )


def dedup_bboxes(bboxes: list, iou_threshold: float = 0.5) -> list:
    """Merge overlapping bboxes with IoU > threshold into their union.

    Returns deduplicated list of bboxes (order not preserved).
    """
    if not bboxes:
        return []
    bboxes = [tuple(b) for b in bboxes]
    merged = True
    while merged:
        merged = False
        new_bboxes = []
        used = [False] * len(bboxes)
        for i in range(len(bboxes)):
            if used[i]:
                continue
            current = bboxes[i]
            for j in range(i + 1, len(bboxes)):
                if used[j]:
                    continue
                if _iou(current, bboxes[j]) > iou_threshold:
                    current = _union_bbox(current, bboxes[j])
                    used[j] = True
                    merged = True
            new_bboxes.append(current)
            used[i] = True
        bboxes = new_bboxes
    return bboxes


def crop_region(image: Image.Image, bbox) -> Image.Image:
    """Crop a region from a PIL image using Surya bbox coordinates."""
    x1, y1, x2, y2 = bbox
    x1, y1 = max(0, int(x1)), max(0, int(y1))
    x2, y2 = min(image.width, int(x2)), min(image.height, int(y2))
    if x2 <= x1 or y2 <= y1:
        raise ValueError(f"Invalid bbox after clamping: {bbox}")
    return image.crop((x1, y1, x2, y2))


def save_crop(crop: Image.Image, output_dir: Path, page_idx: int, idx: int) -> Path:
    """Save a cropped image as PNG and return the path."""
    output_dir.mkdir(parents=True, exist_ok=True)
    path = output_dir / f"fig_page{page_idx}_{idx}.png"
    crop.save(path, "PNG")
    return path


def embed_latex(rel_path: str) -> str:
    """Generate \\includegraphics LaTeX with width=\\textwidth."""
    return rf"\par\noindent\includegraphics[width=\textwidth]{{{rel_path}}}\par"


def process_page_images(
    image: Image.Image,
    layout_bboxes: list,
    stem: str,
    page_idx: int,
    output_dir: Path,
) -> dict:
    """Process all Picture/Figure regions on a page.

    Returns a dict mapping **original** bbox tuple -> LaTeX embed string.
    Overlapping bboxes are deduped for saving, but each original bbox
    that overlaps a saved crop gets mapped to the same embed.
    Regions classified as 'math' are excluded (let OCR handle them).
    """
    image_dir = output_dir / "images"
    pic_bboxes = [
        b.bbox for b in layout_bboxes
        if b.label in ("Picture", "Figure")
    ]
    if not pic_bboxes:
        return {}

    deduped = dedup_bboxes(pic_bboxes)
    page_width = image.width
    page_height = image.height

    saved_embeds = {}
    idx = 0
    for bbox in deduped:
        kind = classify_region(bbox, page_width, page_height)
        if kind == "math":
            continue
        try:
            crop = crop_region(image, bbox)
        except ValueError:
            continue
        path = save_crop(crop, image_dir, page_idx, idx)
        saved_embeds[tuple(bbox)] = embed_latex(f"images/{path.name}")
        idx += 1

    result = {}
    for orig in pic_bboxes:
        orig_t = tuple(orig)
        for d_bbox, embed in saved_embeds.items():
            if _iou(orig_t, d_bbox) > 0.1:
                result[orig_t] = embed
                break
    return result
