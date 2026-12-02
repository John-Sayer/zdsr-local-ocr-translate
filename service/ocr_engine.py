"""PP-OCRv6 engine and line assembly.

The service uses RapidOCR with explicit ONNX model paths so the OCR version
and model size do not depend on RapidOCR's defaults.  Detected text boxes are
merged into visual lines and sorted into a reading order before they are
returned to the screen reader.

The module is imported lazily by ``server.py`` so the translation part of the
service can start even when the OCR models or GPU runtime are missing.
"""

from __future__ import annotations

import glob
import os
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))

# os.add_dll_directory returns a handle that must stay alive; otherwise the
# directory is removed again when the handle is garbage collected.
_DLL_HANDLES = []


def _add_cuda_dll_dirs() -> None:
    """Add the CUDA/cuDNN DLL directories installed by the nvidia pip packages.

    onnxruntime-gpu loads its CUDA dependencies from
    ``site-packages/nvidia/*/bin``.  Without these directories on the DLL
    search path it silently falls back to CPU, which is an order of magnitude
    slower.
    """

    if not hasattr(os, "add_dll_directory"):
        return
    site = os.path.join(sys.prefix, "Lib", "site-packages", "nvidia")
    dirs = glob.glob(os.path.join(site, "*", "bin"))
    dirs += glob.glob(os.path.join(site, "*", "bin", "x86_64"))
    for directory in dirs:
        try:
            _DLL_HANDLES.append(os.add_dll_directory(directory))
        except OSError:
            continue
        os.environ["PATH"] = directory + os.pathsep + os.environ["PATH"]


def build(
    size: str = "small",
    use_cuda: bool = True,
    model_dir: str = "models/ppocrv6",
    gpu_mem_mb: int = 2048,
    limit_side: int | None = 960,
):
    """Create a RapidOCR engine for PP-OCRv6.

    ``size`` is ``small`` or ``medium``.  ``limit_side`` shrinks the longest
    image edge before detection; lower values use less GPU memory and run
    faster, but very small text may be missed.  Pass ``None`` to disable the
    limit.
    """

    _add_cuda_dll_dirs()

    from rapidocr import RapidOCR
    from rapidocr.utils.typings import OCRVersion, ModelType

    directory = model_dir if os.path.isabs(model_dir) else os.path.join(ROOT, model_dir)
    if size not in ("small", "medium"):
        raise ValueError("ocr.size must be 'small' or 'medium'")

    params = {
        "Global.use_cls": False,
        "Global.log_level": "warning",
        "Det.ocr_version": OCRVersion.PPOCRV6,
        "Det.model_type": ModelType(size),
        "Det.model_path": os.path.join(directory, f"PP-OCRv6_det_{size}.onnx"),
        "Rec.ocr_version": OCRVersion.PPOCRV6,
        "Rec.model_type": ModelType(size),
        "Rec.model_path": os.path.join(directory, f"PP-OCRv6_rec_{size}.onnx"),
        "Rec.rec_keys_path": os.path.join(directory, "ppocrv6_dict.txt"),
        "EngineConfig.onnxruntime.use_cuda": bool(use_cuda),
        "EngineConfig.onnxruntime.cuda_ep_cfg.cudnn_conv_algo_search": "HEURISTIC",
        # Grow the arena on demand instead of doubling it, and cap it so the
        # OCR engine does not take memory away from other applications.
        "EngineConfig.onnxruntime.cuda_ep_cfg.arena_extend_strategy": "kSameAsRequested",
        "EngineConfig.onnxruntime.cuda_ep_cfg.gpu_mem_limit": int(gpu_mem_mb) * 1024 * 1024,
    }
    if limit_side:
        params["Det.limit_side_len"] = int(limit_side)
        params["Det.limit_type"] = "max"
    return RapidOCR(params=params)


def merge_lines(boxes, texts, scores, max_gap: float = 1.5):
    """Merge detected boxes into visual lines.

    Boxes on the same line must overlap vertically by more than half their
    height and be separated horizontally by no more than ``max_gap`` line
    heights.  The gap limit keeps two columns from being joined into one
    sentence.

    Returns ``[(text, x, y, width, height, score)]`` sorted in reading order.
    """

    items = []
    for box, text, score in zip(boxes, texts, scores):
        xs = [point[0] for point in box]
        ys = [point[1] for point in box]
        items.append([min(xs), min(ys), max(xs), max(ys), text, float(score)])
    items.sort(key=lambda item: item[0])

    rows = []
    for item in items:
        height = item[3] - item[1]
        best = None
        for row in rows:
            last = row[-1]
            overlap = min(last[3], item[3]) - max(last[1], item[1])
            gap = item[0] - last[2]
            if (
                overlap > 0.5 * min(last[3] - last[1], height)
                and gap <= max_gap * max(last[3] - last[1], height, 1)
            ):
                best = row
                break
        if best is None:
            rows.append([item])
        else:
            best.append(item)

    out = []
    for row in rows:
        text = row[0][4]
        for previous, current in zip(row, row[1:]):
            gap = current[0] - previous[2]
            height = max(previous[3] - previous[1], 1)
            # Insert a space between Latin words when the boxes are visibly
            # apart.  CJK text is joined without a space.
            need_space = (
                gap > 0.3 * height
                and previous[4][-1:].isascii()
                and current[4][:1].isascii()
            )
            text += (" " if need_space else "") + current[4]
        x0 = min(item[0] for item in row)
        x1 = max(item[2] for item in row)
        y0 = min(item[1] for item in row)
        y1 = max(item[3] for item in row)
        out.append((text, x0, y0, x1 - x0, y1 - y0, min(item[5] for item in row)))
    return reading_order(out)


def reading_order(lines):
    """Sort lines into a reading order.

    Two-column layouts (a document page, a list next to a detail pane) are
    detected first and read column by column.  Everything else is grouped
    into paragraphs and read top to bottom.
    """

    columns = split_columns(lines)
    if columns:
        top, left, right, bottom = columns
        return _block_order(top) + reading_order(left) + reading_order(right) + _block_order(bottom)
    return _block_order(lines)


def split_columns(lines):
    """Return ``(top, left, right, bottom)`` for a two-column layout, or None."""

    if len(lines) < 6:
        return None
    x0 = min(line[1] for line in lines)
    x1 = max(line[1] + line[3] for line in lines)
    span = max(x1 - x0, 1)
    heights = sorted(line[4] for line in lines)
    median_height = heights[len(heights) // 2]
    # Lines that span most of the width (titles, separators) do not take part
    # in the search for the gutter.
    narrow = [line for line in lines if line[3] < 0.6 * span]
    intervals = sorted((line[1], line[1] + line[3]) for line in narrow)
    best = None
    reach = intervals[0][1] if intervals else x0
    for start, end in intervals[1:]:
        if (
            start - reach >= 1.5 * median_height
            and x0 + 0.2 * span <= (start + reach) / 2 <= x0 + 0.8 * span
        ):
            if best is None or start - reach > best[1] - best[0]:
                best = (reach, start)
        reach = max(reach, end)
    if not best:
        return None

    gutter_start, gutter_end = best
    left = [line for line in narrow if line[1] + line[3] <= gutter_start]
    right = [line for line in narrow if line[1] >= gutter_end]
    if len(left) < 3 or len(right) < 3:
        return None

    left_top = min(line[2] for line in left)
    left_bottom = max(line[2] + line[4] for line in left)
    right_top = min(line[2] for line in right)
    right_bottom = max(line[2] + line[4] for line in right)
    if min(left_bottom, right_bottom) - max(left_top, right_top) < 0.5 * min(
        left_bottom - left_top, right_bottom - right_top
    ):
        return None

    def left_aligned(column):
        # Document pages and lists share a left edge.  Chat bubbles on the
        # right side are right-aligned and have a ragged left edge, so they
        # are not treated as a second column.
        edges = sorted(line[1] for line in column)
        middle = edges[len(edges) // 2]
        return sum(abs(edge - middle) <= 2 * median_height for edge in edges) >= 0.7 * len(edges)

    if not (left_aligned(left) and left_aligned(right)):
        return None

    wide = [line for line in lines if line not in left and line not in right]
    content_top = min(left_top, right_top)
    top = [line for line in wide if line[2] + line[4] / 2 < content_top]
    bottom = [line for line in wide if line not in top]
    return top, left, right, bottom


def _block_order(lines):
    """Group lines into paragraphs, then read paragraphs top to bottom."""

    lines = sorted(lines, key=lambda line: (line[2], line[1]))
    blocks = []
    for line in lines:
        x0, y0 = line[1], line[2]
        x1, y1 = line[1] + line[3], line[2] + line[4]
        for block in blocks:
            vertical_gap = y0 - block["y1"]
            horizontal_overlap = min(x1, block["x1"]) - max(x0, block["x0"])
            if (
                -0.5 * block["h"] <= vertical_gap <= 1.0 * max(block["h"], line[4])
                and horizontal_overlap > 0.3 * min(x1 - x0, block["x1"] - block["x0"])
            ):
                block["lines"].append(line)
                block["x0"] = min(block["x0"], x0)
                block["x1"] = max(block["x1"], x1)
                block["y1"] = max(block["y1"], y1)
                block["h"] = line[4]
                break
        else:
            blocks.append(
                {"x0": x0, "x1": x1, "y0": y0, "y1": y1, "h": line[4], "lines": [line]}
            )

    blocks.sort(key=lambda block: block["y0"])
    rows = []
    for block in blocks:
        if rows and abs(block["y0"] - rows[-1][0]) <= 0.5 * block["h"]:
            rows[-1][1].append(block)
        else:
            rows.append([block["y0"], [block]])
    return [
        line
        for _, row_blocks in rows
        for block in sorted(row_blocks, key=lambda item: item["x0"])
        for line in block["lines"]
    ]
