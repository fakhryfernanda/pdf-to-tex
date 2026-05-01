import json
import os
import tempfile
from pathlib import Path

import pytest


class TestPhaseJsonPersistence:
    def test_save_and_load_json_roundtrip(self):
        """Intermediate phase results can be saved/loaded as JSON."""
        from pipeline_helpers import save_phase_json, load_phase_json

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
        from pipeline_helpers import load_phase_json

        assert load_phase_json(Path("/nonexistent/path.json")) is None

    def test_save_creates_parent_dirs(self):
        from pipeline_helpers import save_phase_json

        with tempfile.TemporaryDirectory() as tmpdir:
            path = Path(tmpdir) / "deep" / "nested" / "data.json"
            save_phase_json({"key": "val"}, path)
            assert path.exists()


class TestEnvVarHandling:
    def test_recognition_batch_size_default(self):
        """Default RECOGNITION_BATCH_SIZE is 4 when not set."""
        from pipeline_helpers import get_recognition_batch_size

        old = os.environ.pop("RECOGNITION_BATCH_SIZE", None)
        try:
            assert get_recognition_batch_size() == 4
        finally:
            if old is not None:
                os.environ["RECOGNITION_BATCH_SIZE"] = old

    def test_recognition_batch_size_from_env(self):
        from pipeline_helpers import get_recognition_batch_size

        os.environ["RECOGNITION_BATCH_SIZE"] = "8"
        assert get_recognition_batch_size() == 8

    def test_page_batch_size_default(self):
        """Default RECOGNITION_PAGE_BATCH is 4 when not set."""
        from pipeline_helpers import get_page_batch_size

        old = os.environ.pop("RECOGNITION_PAGE_BATCH", None)
        try:
            assert get_page_batch_size() == 4
        finally:
            if old is not None:
                os.environ["RECOGNITION_PAGE_BATCH"] = old

    def test_page_batch_size_from_env(self):
        from pipeline_helpers import get_page_batch_size

        os.environ["RECOGNITION_PAGE_BATCH"] = "2"
        assert get_page_batch_size() == 2


class TestBboxExtraction:
    def test_extract_bboxes_from_detection_results(self):
        """Extract [x_min, y_min, x_max, y_max] from detection PolygonBox results."""
        from pipeline_helpers import extract_detection_bboxes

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
