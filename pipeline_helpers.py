import json
import os
from pathlib import Path


def save_phase_json(data, path: Path) -> None:
    """Save phase results to JSON file, creating parent dirs if needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def load_phase_json(path: Path):
    """Load phase results from JSON file, or None if not found."""
    if not path.exists():
        return None
    return json.loads(path.read_text(encoding="utf-8"))


def get_recognition_batch_size() -> int:
    """Read RECOGNITION_BATCH_SIZE from env, default 4."""
    return int(os.environ.get("RECOGNITION_BATCH_SIZE", "4"))


def get_page_batch_size() -> int:
    """Read RECOGNITION_PAGE_BATCH from env, default 4.

    Controls how many pages are processed at once during recognition.
    Lower values reduce VRAM usage for large PDFs.
    """
    return int(os.environ.get("RECOGNITION_PAGE_BATCH", "4"))


def extract_detection_bboxes(detection_results: list) -> list[list[list[int]]]:
    """Extract [x_min, y_min, x_max, y_max] bboxes from DetectionPredictor results.

    Converts PolygonBox objects to flat bbox lists, one list per page.
    """
    return [[list(p.bbox) for p in result.bboxes] for result in detection_results]


PLACEHOLDER_LABELS = {"Picture", "Figure", "Table"}
SKIP_LABELS = {"Page-header", "Page-footer"}


def placeholder_for_label(label: str, page_idx: int) -> str:
    """Generate LaTeX placeholder text for a layout region label."""
    if label in ("Picture", "Figure"):
        return (
            r"\begin{center}" + "\n"
            + rf"\fbox{{\text{{[Gambar halaman {page_idx}]}}}}" + "\n"
            + r"\end{center}"
        )
    if label == "Table":
        return (
            r"\begin{center}" + "\n"
            + rf"\text{{[Tabel halaman {page_idx} -- manual entry needed]}}" + "\n"
            + r"\end{center}"
        )
    raise ValueError(f"Unknown placeholder label: {label}")


def should_rerun_low_confidence(text: str, confidence: float) -> bool:
    """Check if a low-confidence text line containing math should be re-recognized."""
    if not text:
        return False
    if confidence >= 0.5:
        return False
    if "<math>" in text:
        return True
    return False
