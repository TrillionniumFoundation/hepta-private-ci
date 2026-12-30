"""Handwritten MiniWoB++ visual readout. Inputs are displayed text and CSS pixels.

No task ID, browser handle, DOM, solution labels, model download, or fitted data.
This cell is specialized to the two English color tasks and their original scale.
"""

from __future__ import annotations

import re

import numpy as np


# Rows define a Euclidean nearest-color linear classifier on [R, G, B, 1].
_PALETTE = {
    "red": (255, 0, 0), "blue": (0, 0, 255), "olive": (128, 128, 0),
    "lime": (0, 255, 0), "black": (0, 0, 0), "white": (255, 255, 255),
    "grey": (128, 128, 128), "purple": (128, 0, 128), "orange": (255, 165, 0),
    "yellow": (255, 255, 0), "cyan": (0, 255, 255), "pink": (255, 192, 203),
    "magenta": (255, 0, 255),
}
_PROTOTYPES = np.array(list(_PALETTE.values()), dtype=np.int32)
_COLOR_WEIGHTS = np.column_stack((2 * _PROTOTYPES, -(_PROTOTYPES**2).sum(axis=1)))
# Each row responds to one primary against the two others, cancelling gray.
_OPPONENT = np.array([[2, -1, -1], [-1, 2, -1], [-1, -1, 2]], dtype=np.int32)
_PRIMARIES = ("red", "green", "blue")
_HEADER = 50
Point = tuple[int, int]


def _runs(active):
    """Half-open extents of contiguous active rows/columns."""
    edges = np.flatnonzero(np.diff(np.r_[False, active, False]))
    return zip(edges[::2].tolist(), edges[1::2].tolist())


def _regions(mask, y_offset):
    """Projection segmentation for separate rows of isolated objects."""
    for top, bottom in _runs(mask.any(axis=1)):
        for left, right in _runs(mask[top:bottom].any(axis=0)):
            yield (left + right) // 2, y_offset + (top + bottom) // 2, right-left, bottom-top


def _color(rgb, x, y):
    v = np.median(rgb[y-3:y+3, x-3:x+3], axis=(0, 1)).astype(np.int32)
    scores = _COLOR_WEIGHTS @ np.r_[v, 1] - v @ v
    i = int(scores.argmax())
    return tuple(_PALETTE)[i] if scores[i] >= -(12**2) else None


def _swatch(rgb):
    # The prompt can show a swatch, including yellow on yellow and white.
    # Look for its rectangular outline rather than sampling a fixed position.
    ink = (rgb[:_HEADER] < 32).all(axis=2)
    tiles = np.lib.stride_tricks.sliding_window_view(ink, (12, 12))
    outline = (tiles[:, :, (0, -1), :].all(axis=(2, 3))
               & tiles[:, :, :, (0, -1)].all(axis=(2, 3)))
    y, x = np.nonzero(outline)
    return _color(rgb, int(x[0])+6, int(y[0])+6) if len(x) == 1 else None


def _single(rgb, name):
    if name not in _PALETTE:
        return None
    # Black borders remain visible for white tiles on the white background.
    ink = (rgb[_HEADER:] < 32).all(axis=2)
    boxes = [(x, y) for x, y, w, h in _regions(ink, _HEADER)
             if 48 <= w <= 56 and 48 <= h <= 56]
    targets = [(x, y) for x, y in boxes if _color(rgb, x, y) == name]
    return targets[0] if len(boxes) == 4 and len(targets) == 1 else None


def _multi(rgb, name, history):
    chroma = np.ptp(rgb[_HEADER:], axis=2) >= 10
    squares = list(_regions(chroma, _HEADER))
    if len(squares) != 12:
        return None
    todo = []
    selected = set()
    for x, y, w, h in squares:
        if not (10 <= w <= 14 and 10 <= h <= 14):
            return None
        v = np.median(rgb[y-3:y+3, x-3:x+3], axis=(0, 1)).astype(np.int32)
        scores = _OPPONENT @ v
        best = int(scores.argmax())
        # Reject non-primary or ambiguous hue, including a monochrome crop.
        if scores[best] < 20 or np.ptp(np.delete(v, best)) > 4:
            return None
        # A clicked shade receives a black ring. Confirm the screenshot before
        # advancing, and abstain if the received action log and pixels disagree.
        patch = rgb[max(y-9, 0):y+9, max(x-9, 0):x+9]
        marked = int((patch < 16).all(axis=2).sum()) >= 50
        if marked:
            if _PRIMARIES[best] != name:
                return None
            selected.add((x, y))
        elif _PRIMARIES[best] == name:
            todo.append((x, y))
    if selected != set(history) or len(selected) != len(history):
        return None
    if todo:
        return todo[0]
    if not selected:
        return None
    # The only large grayscale control below the grid is the Submit button.
    start = max(y+h//2 for _, y, _, h in squares) + 4
    ink = (rgb[start:] < 248).all(axis=2)
    buttons = [(x, y) for x, y, w, h in _regions(ink, start)
               if w >= 55 and 16 <= h <= 45]
    return buttons[0] if len(buttons) == 1 else None


def predict(query: str, rgb: np.ndarray, history: list[Point]) -> Point | None:
    """Return one proposed center in CSS pixels or abstain. One fresh frame per step."""
    if not isinstance(query, str) or not isinstance(rgb, np.ndarray):
        return None
    if rgb.dtype != np.uint8 or rgb.ndim != 3 or rgb.shape[2] != 3:
        return None
    if rgb.shape[0] < 210 or rgb.shape[1] < 160:
        return None
    rgb = rgb[:210, :160]
    text = " ".join(query.lower().split())
    match = re.fullmatch(r"click on the (?:([a-z]+) )?colored box\.?", text)
    if match and not history:
        return _single(rgb, match.group(1) or _swatch(rgb))
    match = re.fullmatch(r"select all the shades of (red|green|blue) and press submit\.?", text)
    if match:
        return _multi(rgb, match.group(1), history)
    return None
