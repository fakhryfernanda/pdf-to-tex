"""Column detection and reading order for multi-column PDF layouts.

Detects column count via x-centroid histogram peak analysis, assigns
bboxes to columns, and identifies full-width spanning blocks.
"""


def detect_columns(bboxes: list[list[int]], page_width: int) -> int:
    """Detect number of text columns by clustering bbox x-centroids.

    Uses histogram binning and peak detection. Returns 1, 2, or 3.
    """
    if not bboxes:
        return 1

    # compute x-centroids
    centroids = [(b[0] + b[2]) / 2 for b in bboxes]
    if not centroids:
        return 1

    min_x = min(centroids)
    max_x = max(centroids)
    spread = max_x - min_x

    # narrow spread → single column
    if spread < page_width * 0.25:
        return 1

    # histogram with bin width ~10% of page_width
    bin_width = max(page_width * 0.10, 1)
    num_bins = max(int(page_width / bin_width), 2)
    hist = [0] * num_bins

    for c in centroids:
        idx = min(int(c / bin_width), num_bins - 1)
        hist[idx] += 1

    # simple smoothing (3-bin moving average)
    smoothed = hist[:]
    for i in range(1, num_bins - 1):
        smoothed[i] = (hist[i - 1] + hist[i] + hist[i + 1]) / 3

    # find peaks — bins above threshold and local maxima
    threshold = max(smoothed) * 0.15
    peaks = []
    for i in range(num_bins):
        if smoothed[i] < threshold:
            continue
        left = smoothed[i - 1] if i > 0 else 0
        right = smoothed[i + 1] if i < num_bins - 1 else 0
        if smoothed[i] >= left and smoothed[i] >= right:
            peaks.append(i)

    # merge peaks closer than 25% of page_width
    min_peak_dist = page_width * 0.25 / bin_width
    merged = []
    for p in peaks:
        if not merged or (p - merged[-1]) >= min_peak_dist:
            merged.append(p)

    return min(max(len(merged), 1), 3)


def _column_boundaries(page_width: int, column_count: int) -> list[int]:
    """Compute x-boundary cut points for N equal-width columns."""
    col_w = page_width / column_count
    return [int(i * col_w) for i in range(column_count + 1)]


def assign_to_column(bbox: list[int], boundaries: list[int]) -> int:
    """Assign a bbox to a column index by its x-centroid.

    boundaries: pre-computed column cut points, e.g. [0, 500, 1000] for 2 cols.
    Returns the column index (0-based). Bboxes spanning boundaries use
    leftmost matching column.
    """
    cx = (bbox[0] + bbox[2]) / 2
    for i in range(len(boundaries) - 1):
        if boundaries[i] <= cx < boundaries[i + 1]:
            return i
    # fallback: assign to nearest column
    return len(boundaries) - 2


def is_full_width(bbox: list[int], page_width: int, threshold: float = 0.7) -> bool:
    """Check if bbox spans most of the page width (e.g. a header or title)."""
    bbox_width = bbox[2] - bbox[0]
    return bbox_width >= page_width * threshold


def sort_by_reading_order(
    items: list[tuple[int, tuple, str]], page_width: int
) -> list[tuple[int, tuple, str]]:
    """Sort content items in reading order using column detection.

    Each item is (y_top, bbox_tuple, content).
    Full-width blocks (>70% page width) sort by y across all columns.
    Other items are grouped into columns left-to-right, then sorted
    top-to-bottom within each column.
    """
    if not items:
        return []

    # collect all bboxes for column detection
    bboxes = [[bbox_t[0], bbox_t[1], bbox_t[2], bbox_t[3]] for _, bbox_t, _ in items]

    col_count = detect_columns(bboxes, page_width)
    boundaries = _column_boundaries(page_width, col_count)

    # separate full-width and column items
    full_width_items = []
    column_items = [[] for _ in range(col_count)]

    for item in items:
        _, bbox_t, _ = item
        bbox = [bbox_t[0], bbox_t[1], bbox_t[2], bbox_t[3]]
        if is_full_width(bbox, page_width):
            full_width_items.append(item)
        else:
            col_idx = assign_to_column(bbox, boundaries)
            column_items[col_idx].append(item)

    # sort full-width items by y
    full_width_items.sort(key=lambda item: item[0])

    # sort each column by y
    for col in column_items:
        col.sort(key=lambda item: item[0])

    # interleave: for each "row" (based on full-width separators), output columns left-to-right
    result = []
    if not full_width_items:
        # no full-width: just output columns left to right
        for col in column_items:
            result.extend(col)
    else:
        # insert full-width items as row breaks between column batches
        full_idx = 0
        col_pointers = [0] * col_count
        current_y = -1

        while full_idx < len(full_width_items):
            fw_item = full_width_items[full_idx]
            fw_y = fw_item[0]

            # emit all column items above this full-width item
            for ci in range(col_count):
                while col_pointers[ci] < len(column_items[ci]):
                    col_item = column_items[ci][col_pointers[ci]]
                    if col_item[0] <= fw_y:
                        result.append(col_item)
                        col_pointers[ci] += 1
                    else:
                        break

            result.append(fw_item)
            full_idx += 1

        # emit remaining column items after last full-width
        for ci in range(col_count):
            while col_pointers[ci] < len(column_items[ci]):
                result.append(column_items[ci][col_pointers[ci]])
                col_pointers[ci] += 1

    return result
