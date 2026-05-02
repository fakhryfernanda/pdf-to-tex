import tempfile
from pathlib import Path

import pytest
from PIL import Image

from pdf_to_latex.image_embed import (
    classify_region,
    crop_region,
    dedup_bboxes,
    embed_latex,
    process_page_images,
    save_crop,
)


class MockBbox:
    def __init__(self, bbox, label):
        self.bbox = bbox
        self.label = label


def _white_image(w=800, h=1000):
    return Image.new("RGB", (w, h), "white")


class TestClassifyRegion:
    def test_large_region_is_diagram(self):
        bbox = (100, 100, 600, 500)
        assert classify_region(bbox, 800, 1000) == "diagram"

    def test_small_region_is_math(self):
        bbox = (300, 400, 350, 420)
        assert classify_region(bbox, 800, 1000) == "math"

    def test_tall_narrow_region_is_math(self):
        bbox = (390, 100, 410, 800)
        assert classify_region(bbox, 800, 1000) == "math"

    def test_narrow_width_is_math(self):
        bbox = (390, 100, 420, 200)
        assert classify_region(bbox, 800, 1000) == "math"

    def test_medium_wide_region_is_diagram(self):
        bbox = (50, 100, 750, 500)
        assert classify_region(bbox, 800, 1000) == "diagram"


class TestDedupBboxes:
    def test_no_overlap_returns_all(self):
        bboxes = [[0, 0, 100, 100], [200, 0, 300, 100]]
        result = dedup_bboxes(bboxes)
        assert len(result) == 2

    def test_overlapping_merged(self):
        bboxes = [[0, 0, 100, 100], [10, 10, 110, 110]]
        result = dedup_bboxes(bboxes, iou_threshold=0.5)
        assert len(result) == 1
        assert result[0] == (0, 0, 110, 110)

    def test_empty_returns_empty(self):
        assert dedup_bboxes([]) == []

    def test_slightly_overlapping_below_threshold(self):
        bboxes = [[0, 0, 100, 100], [90, 90, 190, 190]]
        result = dedup_bboxes(bboxes, iou_threshold=0.5)
        assert len(result) == 2

    def test_multiple_overlaps_merged_to_one(self):
        bboxes = [[0, 0, 100, 100], [10, 0, 110, 100], [0, 10, 100, 110]]
        result = dedup_bboxes(bboxes, iou_threshold=0.3)
        assert len(result) == 1


class TestCropRegion:
    def test_crop_returns_correct_size(self):
        img = _white_image(800, 1000)
        cropped = crop_region(img, (100, 100, 300, 300))
        assert cropped.size == (200, 200)

    def test_crop_clamps_to_image_boundaries(self):
        img = _white_image(100, 100)
        cropped = crop_region(img, (-10, -10, 200, 200))
        assert cropped.size == (100, 100)

    def test_invalid_bbox_raises(self):
        img = _white_image(100, 100)
        with pytest.raises(ValueError):
            crop_region(img, (50, 50, 30, 30))


class TestSaveCrop:
    def test_saves_png_with_correct_naming(self):
        img = _white_image(50, 50)
        with tempfile.TemporaryDirectory() as tmpdir:
            path = save_crop(img, Path(tmpdir), 1, 0)
            assert path.exists()
            assert path.name == "fig_page1_0.png"
            assert path.suffix == ".png"
            reopened = Image.open(path)
            assert reopened.size == (50, 50)

    def test_creates_output_dir(self):
        img = _white_image(10, 10)
        with tempfile.TemporaryDirectory() as tmpdir:
            deep = Path(tmpdir) / "sub" / "dir"
            path = save_crop(img, deep, 2, 3)
            assert path.exists()
            assert path.name == "fig_page2_3.png"


class TestEmbedLatex:
    def test_generates_includegraphics(self):
        result = embed_latex("images/fig_page1_0.png")
        assert r"\includegraphics" in result
        assert "images/fig_page1_0.png" in result
        assert r"\textwidth" in result
        assert r"\par" in result


class TestProcessPageImages:
    def test_no_picture_regions_returns_empty(self):
        img = _white_image(800, 1000)
        layout_bboxes = [MockBbox([0, 0, 100, 100], "Text")]
        with tempfile.TemporaryDirectory() as tmpdir:
            result = process_page_images(img, layout_bboxes, "test", 1, Path(tmpdir))
            assert result == {}

    def test_diagram_region_returns_embed(self):
        img = _white_image(800, 1000)
        layout_bboxes = [MockBbox([100, 100, 600, 500], "Picture")]
        with tempfile.TemporaryDirectory() as tmpdir:
            result = process_page_images(img, layout_bboxes, "test", 1, Path(tmpdir))
            assert len(result) == 1
            key = (100, 100, 600, 500)
            assert key in result
            assert r"\includegraphics" in result[key]

    def test_math_classified_region_skipped(self):
        img = _white_image(800, 1000)
        layout_bboxes = [MockBbox([390, 400, 410, 420], "Picture")]
        with tempfile.TemporaryDirectory() as tmpdir:
            result = process_page_images(img, layout_bboxes, "test", 1, Path(tmpdir))
            assert result == {}

    def test_image_file_saved(self):
        img = _white_image(800, 1000)
        layout_bboxes = [MockBbox([100, 100, 700, 600], "Figure")]
        with tempfile.TemporaryDirectory() as tmpdir:
            result = process_page_images(img, layout_bboxes, "test", 1, Path(tmpdir))
            assert len(result) == 1
            img_dir = Path(tmpdir) / "images"
            assert img_dir.exists()
            png_files = list(img_dir.glob("*.png"))
            assert len(png_files) == 1
            assert png_files[0].name == "fig_page1_0.png"

    def test_overlapping_bboxes_maps_all_to_same_embed(self):
        img = _white_image(800, 1000)
        layout_bboxes = [
            MockBbox([100, 100, 600, 450], "Picture"),
            MockBbox([150, 120, 650, 480], "Picture"),
        ]
        with tempfile.TemporaryDirectory() as tmpdir:
            result = process_page_images(img, layout_bboxes, "test", 1, Path(tmpdir))
            assert len(result) == 2
            embeds = list(result.values())
            assert len(set(embeds)) == 1
