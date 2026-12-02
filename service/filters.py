"""Line filtering for OCR output.

Filtering is optional and is requested by the ZDSR OCR addin subtype
("filtered" or "unfiltered").  Two sources are combined:

* ``filter.txt`` next to the service: user-editable rules.
* The ``filter`` section of ``config.json``: score, length and size limits.

Rules are re-read when the file changes, so editing ``filter.txt`` does not
require a service restart.
"""

from __future__ import annotations

import os
import re
import threading

WORDY = re.compile(r"[\w぀-ヿ㐀-䶿一-鿿가-힯]")


class LineFilter:
    def __init__(self, path: str, log):
        self.path = path
        self.log = log
        self._lock = threading.Lock()
        self._mtime = None
        self._drop = []
        self._delete = []
        self._replace = []

    def _rules(self):
        try:
            mtime = os.path.getmtime(self.path)
        except OSError:
            mtime = 0
        with self._lock:
            if mtime == self._mtime:
                return self._drop, self._delete, self._replace
            self._mtime = mtime
            drop, delete, replace = [], [], []
            if mtime:
                with open(self.path, encoding="utf-8") as handle:
                    for raw in handle:
                        line = raw.rstrip("\n")
                        if not line.strip() or line.startswith("#"):
                            continue
                        try:
                            if line.startswith("rep:") and "=>" in line:
                                wrong, right = line[4:].split("=>", 1)
                                replace.append((wrong, right))
                            elif line.startswith("re:"):
                                drop.append(re.compile(line[3:]))
                            elif line.startswith("del:"):
                                delete.append(re.compile(line[4:]))
                            else:
                                drop.append(re.compile(re.escape(line.strip()), re.I))
                        except re.error as exc:
                            self.log(f"filter.txt: skipped invalid rule {line!r}: {exc}")
            self._drop, self._delete, self._replace = drop, delete, replace
            return self._drop, self._delete, self._replace

    @staticmethod
    def _glyph_size(line: dict) -> float:
        """Approximate the size of one character in a line.

        The minimum of line height and width per character handles rotated or
        decorated labels whose bounding box is much taller than the glyphs.
        """

        def char_count(text: str) -> float:
            return sum(1 if ord(char) > 0x2E80 else 0.55 for char in text if not char.isspace()) or 1

        return min(line["box"][3], line["box"][2] / char_count(line["text"]))

    def apply(self, lines: list[dict], cfg: dict) -> list[dict]:
        drop, delete, replace = self._rules()
        min_chars = int(cfg.get("min_chars", 1) or 0)
        big_ratio = float(cfg.get("big_ratio", 0) or 0)

        if big_ratio and len(lines) >= 3:
            # Use the three longest lines as the reference size.  They are
            # usually the main body text; background fragments are shorter
            # and would bias a whole-screen median.
            main = sorted(lines, key=lambda line: -len(line["text"]))[:3]
            sizes = sorted(self._glyph_size(line) for line in main)
            reference = sizes[len(sizes) // 2]
            if reference:
                lines = [line for line in lines if self._glyph_size(line) <= big_ratio * reference]

        out = []
        for line in lines:
            text = line["text"]
            for wrong, right in replace:
                text = text.replace(wrong, right)
            for pattern in delete:
                text = pattern.sub("", text)
            text = text.strip()
            if not text or any(pattern.search(text) for pattern in drop):
                continue
            if len(WORDY.findall(text)) < min_chars:
                continue
            out.append(dict(line, text=text))
        return out
