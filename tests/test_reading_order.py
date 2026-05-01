import pytest

from reading_order import assign_to_column, detect_columns, is_full_width


class TestDetectColumns:
    def test_empty_bboxes_returns_one(self):
        assert detect_columns([], 1000) == 1

    def test_single_column_centered(self):
        bboxes = [[400, 10, 600, 50] for _ in range(10)]
        assert detect_columns(bboxes, 1000) == 1

    def test_two_columns_distinct(self):
        left = [[50, 10, 300, 50] for _ in range(10)]
        right = [[700, 10, 950, 50] for _ in range(10)]
        assert detect_columns(left + right, 1000) == 2

    def test_three_columns_distinct(self):
        col1 = [[50, 10, 280, 50] for _ in range(5)]
        col2 = [[350, 10, 650, 50] for _ in range(5)]
        col3 = [[720, 10, 950, 50] for _ in range(5)]
        assert detect_columns(col1 + col2 + col3, 1000) == 3

    def test_two_columns_with_noise(self):
        left = [[50, 10, 300, 50] for _ in range(10)]
        right = [[700, 10, 950, 50] for _ in range(10)]
        noise = [[480, 10, 520, 50]]  # center noise
        assert detect_columns(left + right + noise, 1000) == 2

    def test_narrow_page_one_column(self):
        bboxes = [[10, 10, 300, 50] for _ in range(10)]
        assert detect_columns(bboxes, 400) == 1

    def test_sparse_single_column(self):
        bboxes = [[200, 10, 300, 50], [210, 60, 310, 100], [190, 110, 290, 150]]
        assert detect_columns(bboxes, 1000) == 1


class TestAssignToColumn:
    def test_centroid_in_left_column(self):
        boundaries = [0, 500, 1000]
        assert assign_to_column([50, 10, 300, 50], boundaries) == 0

    def test_centroid_in_right_column(self):
        boundaries = [0, 500, 1000]
        assert assign_to_column([700, 10, 950, 50], boundaries) == 1

    def test_centroid_on_boundary_goes_right(self):
        boundaries = [0, 500, 1000]
        assert assign_to_column([400, 10, 600, 50], boundaries) == 1  # centroid=500, [500,1000)

    def test_three_column_assignment(self):
        boundaries = [0, 333, 666, 1000]
        assert assign_to_column([50, 10, 280, 50], boundaries) == 0
        assert assign_to_column([350, 10, 650, 50], boundaries) == 1
        assert assign_to_column([720, 10, 950, 50], boundaries) == 2


class TestIsFullWidth:
    def test_wide_bbox_is_full_width(self):
        assert is_full_width([50, 10, 950, 50], 1000) is True

    def test_narrow_bbox_is_not_full_width(self):
        assert is_full_width([50, 10, 300, 50], 1000) is False

    def test_exactly_at_threshold(self):
        assert is_full_width([0, 10, 700, 50], 1000) is True  # 70% exactly

    def test_custom_threshold(self):
        assert is_full_width([50, 10, 750, 50], 1000, threshold=0.8) is False

    def test_bbox_at_page_edge(self):
        assert is_full_width([0, 10, 1000, 50], 1000) is True
