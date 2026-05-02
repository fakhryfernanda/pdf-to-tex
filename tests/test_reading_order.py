import pytest

from pdf_to_latex.reading_order import (
    assign_to_column,
    detect_columns,
    is_full_width,
    sort_by_reading_order,
)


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


class TestSortByReadingOrder:
    def _item(self, bbox, content="text"):
        return (bbox[1], tuple(bbox), content)  # same format as in assemble_page

    def test_single_column_sorts_top_to_bottom(self):
        items = [
            self._item([100, 300, 400, 350]),
            self._item([100, 100, 400, 150]),
            self._item([100, 200, 400, 250]),
        ]
        result = sort_by_reading_order(items, page_width=1000)
        bboxes = [r[1] for r in result]
        assert bboxes == [
            (100, 100, 400, 150),
            (100, 200, 400, 250),
            (100, 300, 400, 350),
        ]

    def test_two_columns_left_then_right(self):
        items = [
            self._item([50, 300, 280, 350], "left-bottom"),
            self._item([50, 100, 280, 150], "left-top"),
            self._item([700, 100, 950, 150], "right-top"),
            self._item([700, 300, 950, 350], "right-bottom"),
        ]
        result = sort_by_reading_order(items, page_width=1000)
        contents = [r[2] for r in result]
        assert contents.index("left-top") < contents.index("left-bottom")
        assert contents.index("right-top") < contents.index("right-bottom")
        assert contents.index("left-bottom") < contents.index("right-top")

    def test_full_width_header_sorts_first(self):
        items = [
            self._item([50, 100, 280, 150], "col1"),
            self._item([700, 100, 950, 150], "col2"),
            self._item([50, 50, 950, 80], "header"),  # full-width
        ]
        result = sort_by_reading_order(items, page_width=1000)
        assert result[0][2] == "header"

    def test_full_width_header_between_columns(self):
        items = [
            self._item([50, 300, 280, 350], "left-row2"),
            self._item([50, 100, 280, 150], "left-row1"),
            self._item([700, 300, 950, 350], "right-row2"),
            self._item([700, 100, 950, 150], "right-row1"),
            self._item([50, 240, 950, 270], "full-width-middle"),
        ]
        result = sort_by_reading_order(items, page_width=1000)
        contents = [r[2] for r in result]
        assert contents[0] == "left-row1"
        assert contents[1] == "right-row1"
        assert contents[2] == "full-width-middle"
        assert contents[3] == "left-row2"
        assert contents[4] == "right-row2"

    def test_mixed_layout_1col_header_2col_body(self):
        items = [
            self._item([100, 10, 900, 40], "header1"),
            self._item([100, 50, 900, 80], "header2"),
            self._item([50, 120, 400, 160], "left1"),
            self._item([550, 120, 950, 160], "right1"),
            self._item([50, 180, 400, 220], "left2"),
            self._item([550, 180, 950, 220], "right2"),
        ]
        result = sort_by_reading_order(items, page_width=1000)
        contents = [r[2] for r in result]
        # headers first (sorted by y among full-width items)
        assert contents.index("header1") < contents.index("header2")
        # then columns: left then right, each sorted top-to-bottom
        assert contents.index("left1") < contents.index("left2")
        assert contents.index("right1") < contents.index("right2")
        assert contents.index("left2") < contents.index("right1")

    def test_empty_items(self):
        assert sort_by_reading_order([], page_width=1000) == []

    def test_all_full_width(self):
        items = [
            self._item([10, 300, 990, 350], "bottom"),
            self._item([10, 100, 990, 150], "top"),
        ]
        result = sort_by_reading_order(items, page_width=1000)
        assert result[0][2] == "top"
        assert result[1][2] == "bottom"
