"""Stabilise OCR output for continuous recognition.

ZDSR can call the OCR addin repeatedly while a region is being scanned, for
example for subtitles.  Raw OCR output flickers: a sentence appears one
character at a time, punctuation comes and goes, and static text such as a
clock is returned on every frame.

``Stabilizer`` keeps the output readable:

1. A result that is almost identical to the last committed result is treated
   as OCR jitter and returned unchanged, so the screen reader does not repeat
   the same sentence.
2. New text must remain unchanged for ``stable_s`` seconds before it is
   accepted, so half-written sentences are not read.
3. A gap longer than ``stream_gap_s`` is treated as a single, manual OCR
   request and returned immediately.
4. Text that stays in the same place across several content updates (clocks,
   banners, permanent labels) is no longer read.  Text directly next to new
   content is still read, which keeps a speaker name attached to a new line.
"""

from __future__ import annotations

import difflib
import re
import threading
import time

_IGNORED = re.compile(r"""[\s，。、,.!！?？…·:：;；"“”'‘’()（）\[\]【】~～\-]""")


def _normalise(text: str) -> str:
    return _IGNORED.sub("", text)


class Stabilizer:
    def __init__(self, cfg: dict):
        self.cfg = cfg
        self.lock = threading.Lock()
        self.state = {}

    def process(self, key, lines: list[dict], now: float | None = None) -> list[dict]:
        if not lines:
            # The screen is empty. Drop the old state so text that appears
            # later is treated as new instead of as jitter.
            with self.lock:
                self.state.pop(key, None)
            return []

        gap = float(self.cfg.get("stream_gap_s", 2.0))
        stable_s = float(self.cfg.get("stable_s", 0.6))
        same_ratio = float(self.cfg.get("same_ratio", 0.85))
        now = time.time() if now is None else now
        text = _normalise("".join(line["text"] for line in lines))

        with self.lock:
            state = self.state.get(key)
            if state is None or now - state["t"] > gap:
                self.state[key] = {
                    "t": now,
                    "committed": text,
                    "out": lines,
                    "pending": None,
                    "since": now,
                    "tracks": [],
                }
                self._update_tracks(self.state[key], lines)
                return lines

            state["t"] = now
            if self._same(text, state["committed"], same_ratio):
                state["pending"] = None
                return state["out"]

            if state["pending"] is None or not self._same(text, state["pending"], 0.97):
                state["pending"] = text
                state["since"] = now

            if now - state["since"] >= stable_s:
                state["committed"] = text
                state["pending"] = None
                fresh = self._update_tracks(state, lines)
                if fresh:
                    state["out"] = fresh
                return state["out"]

            return state["out"]

    @staticmethod
    def _update_tracks(state: dict, lines: list[dict]) -> list[dict]:
        """Update per-line appearance counts and return the lines to read."""

        def overlap(a, b):
            ix = max(0, min(a[0] + a[2], b[0] + b[2]) - max(a[0], b[0]))
            iy = max(0, min(a[1] + a[3], b[1] + b[3]) - max(a[1], b[1]))
            union = a[2] * a[3] + b[2] * b[3] - ix * iy
            return ix * iy / union if union else 0

        old = list(state["tracks"])
        tracks, counts = [], []
        for line in lines:
            box, text = line["box"], _normalise(line["text"])
            matched = None
            for track in old:
                ratio = difflib.SequenceMatcher(None, text, track["text"]).ratio()
                # Same line if the text is almost identical regardless of
                # position (a list scrolled upward), if this is the visible
                # remainder of a line cut off at the top edge, or if the boxes
                # overlap and the text is similar (OCR jitter).
                if (
                    ratio >= 0.8
                    or (len(text) >= 3 and text in track["text"])
                    or (overlap(box, track["box"]) >= 0.4 and ratio >= 0.5)
                ):
                    matched = track
                    break
            count = matched["n"] + 1 if matched else 1
            if matched:
                old.remove(matched)
            tracks.append({"box": box, "text": text, "n": count, "miss": 0})
            counts.append(count)

        for track in old:
            # Keep a missing line for four more frames: brief filtering or
            # occlusion should not make it look like new content.
            if track.get("miss", 0) < 4:
                tracks.append(dict(track, miss=track.get("miss", 0) + 1))
        state["tracks"] = tracks

        new_boxes = [line["box"] for line, count in zip(lines, counts) if count == 1]
        if not new_boxes:
            return []

        def near(a, b):
            height = max(a[3], b[3])
            gap_x = max(b[0] - (a[0] + a[2]), a[0] - (b[0] + b[2]), 0)
            gap_y = max(b[1] - (a[1] + a[3]), a[1] - (b[1] + b[3]), 0)
            return gap_x <= height * 0.5 and gap_y <= height

        return [
            line
            for line, count in zip(lines, counts)
            if count == 1 or any(near(line["box"], box) for box in new_boxes)
        ]

    @staticmethod
    def _same(a: str, b: str, ratio: float) -> bool:
        if a == b:
            return True
        if abs(len(a) - len(b)) >= 3:
            return False
        return difflib.SequenceMatcher(None, a, b).ratio() >= ratio
