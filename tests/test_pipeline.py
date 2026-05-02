import json
import os
import tempfile
from pathlib import Path

import pytest


class TestPhaseJsonPersistence:
    def test_save_and_load_json_roundtrip(self):
        """Intermediate phase results can be saved/loaded as JSON."""
        from pdf_to_latex.pipeline_helpers import save_phase_json, load_phase_json

        data = {
            "page_count": 5,
            "bboxes": [[[10, 20, 200, 50], [15, 60, 195, 90]], []],
        }
        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "test.json"
            save_phase_json(data, path)
            assert path.exists()
            loaded = load_phase_json(path)
            assert loaded == data

    def test_load_nonexistent_returns_none(self):
        from pdf_to_latex.pipeline_helpers import load_phase_json

        assert load_phase_json(Path("/nonexistent/path.json")) is None

    def test_save_creates_parent_dirs(self):
        from pdf_to_latex.pipeline_helpers import save_phase_json

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "deep" / "nested" / "data.json"
            save_phase_json({"key": "val"}, path)
            assert path.exists()


class TestEnvVarHandling:
    def test_recognition_batch_size_default(self):
        """Default RECOGNITION_BATCH_SIZE is 4 when not set."""
        from pdf_to_latex.pipeline_helpers import get_recognition_batch_size

        old = os.environ.pop("RECOGNITION_BATCH_SIZE", None)
        try:
            assert get_recognition_batch_size() == 4
        finally:
            if old is not None:
                os.environ["RECOGNITION_BATCH_SIZE"] = old

    def test_recognition_batch_size_from_env(self):
        from pdf_to_latex.pipeline_helpers import get_recognition_batch_size

        os.environ["RECOGNITION_BATCH_SIZE"] = "8"
        assert get_recognition_batch_size() == 8

    def test_page_batch_size_default(self):
        """Default RECOGNITION_PAGE_BATCH is 4 when not set."""
        from pdf_to_latex.pipeline_helpers import get_page_batch_size

        old = os.environ.pop("RECOGNITION_PAGE_BATCH", None)
        try:
            assert get_page_batch_size() == 4
        finally:
            if old is not None:
                os.environ["RECOGNITION_PAGE_BATCH"] = old

    def test_page_batch_size_from_env(self):
        from pdf_to_latex.pipeline_helpers import get_page_batch_size

        os.environ["RECOGNITION_PAGE_BATCH"] = "2"
        assert get_page_batch_size() == 2


class TestBboxExtraction:
    def test_extract_bboxes_from_detection_results(self):
        """Extract [x_min, y_min, x_max, y_max] from detection PolygonBox results."""
        from pdf_to_latex.pipeline_helpers import extract_detection_bboxes

        class MockPolygonBox:
            def __init__(self, bbox):
                self.bbox = bbox

        class MockDetectionResult:
            def __init__(self, boxes):
                self.bboxes = boxes

        results = [
            MockDetectionResult([
                MockPolygonBox([10, 20, 200, 50]),
                MockPolygonBox([15, 60, 195, 90]),
            ]),
            MockDetectionResult([
                MockPolygonBox([5, 10, 300, 40]),
            ]),
        ]
        bboxes = extract_detection_bboxes(results)
        assert bboxes == [
            [[10, 20, 200, 50], [15, 60, 195, 90]],
            [[5, 10, 300, 40]],
        ]


class TestPlaceholderForLabel:
    def test_picture_placeholder_contains_fbox_and_gambar(self):
        from pdf_to_latex.pipeline_helpers import placeholder_for_label

        result = placeholder_for_label("Picture", 1)
        assert r"\fbox" in result
        assert "Gambar" in result
        assert "halaman 1" in result

    def test_figure_placeholder_same_as_picture(self):
        from pdf_to_latex.pipeline_helpers import placeholder_for_label

        assert placeholder_for_label("Figure", 2) == placeholder_for_label("Picture", 2)

    def test_table_placeholder_contains_tabel_and_manual(self):
        from pdf_to_latex.pipeline_helpers import placeholder_for_label

        result = placeholder_for_label("Table", 3)
        assert "Tabel" in result
        assert "halaman 3" in result
        assert "manual" in result

    def test_unknown_label_raises(self):
        from pdf_to_latex.pipeline_helpers import placeholder_for_label

        with pytest.raises(ValueError):
            placeholder_for_label("UnknownLabel", 1)


class TestLowConfidenceRerun:
    def test_rerun_low_conf_with_math(self):
        from pdf_to_latex.pipeline_helpers import should_rerun_low_confidence

        assert should_rerun_low_confidence("<math>frac{x}{y}</math>", 0.3)

    def test_skip_high_conf_even_with_math(self):
        from pdf_to_latex.pipeline_helpers import should_rerun_low_confidence

        assert not should_rerun_low_confidence("<math>frac{x}{y}</math>", 0.9)

    def test_skip_low_conf_without_math(self):
        from pdf_to_latex.pipeline_helpers import should_rerun_low_confidence

        assert not should_rerun_low_confidence("plain text", 0.3)

    def test_rerun_low_conf_text_with_math_marker(self):
        from pdf_to_latex.pipeline_helpers import should_rerun_low_confidence

        assert should_rerun_low_confidence("Hitunglah <math>frac{1}{2}</math>", 0.4)

    def test_skip_empty_text(self):
        from pdf_to_latex.pipeline_helpers import should_rerun_low_confidence

        assert not should_rerun_low_confidence("", 0.3)
