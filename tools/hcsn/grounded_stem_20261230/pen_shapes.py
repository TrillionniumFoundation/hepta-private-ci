"""A directly written, label-free-at-build-time ten-class stroke dictionary.

Each pair of digits below means (x,y) on my Cartesian 0..9 sketch pad.
Every line is one connected, ordered path. Repeated strokes approximate lifts
as straight segments because the eight-point input carries no lift flags.
"""
from functools import lru_cache
import numpy as np

# Curved / angular strokes, alternate starting positions and stroke orders.
SHAPES = (
    ( # 0
        "69 39 17 04 11 30 60 81 94 87 69",
        "89 49 17 04 11 30 60 81 94 78 49",
        "59 88 95 82 60 30 11 04 17 39 69",
        "17 39 69 88 95 82 60 30 11 04 17",
        "17 04 11 30 60 81 94 87 69 39 17",
        "96 78 49 18 04 11 40 70 92 96",
    ),
    ( # 1
        "05 59 50",
        "03 69 60",
        "07 39 30",
        "06 99 80",
        "09 00",
        "59 40 80",
        "05 59 50 10 90",
        "06 59 50 90",
    ),
    ( # 2
        "06 18 49 78 96 84 00 90",
        "07 39 79 97 86 01 00 90",
        "06 19 59 87 85 21 00 90",
        "08 29 79 96 84 31 00 11 32 60 90",
        "06 18 49 67 64 30 00 12 33 60 91",
        "07 29 69 96 65 00 91",
    ),
    ( # 3
        "07 29 69 87 75 44 74 93 81 50 20 01",
        "09 89 44 74 93 81 50 10 01",
        "08 49 99 35 74 93 81 60 20 02",
        "08 39 79 97 74 34 23 54 83 81 60 20 01",
        "08 29 69 97 75 54 82 70 20",
        "09 99 45 95 40 00",
    ),
    ( # 4
        "29 04 94 79 70",
        "59 03 93 79 70",
        "09 04 94 89 70",
        "89 03 93 89 80",
        "79 70 79 03 93",
        "29 04 84 70",
        "79 03 93 74 79 70",
        "09 04 84 89 80",
    ),
    ( # 5
        "99 19 15 55 84 92 70 30 01",
        "99 29 05 45 84 92 70 30 02",
        "89 19 04 15 45 84 92 70 30 11",
        "19 04 25 65 93 80 30 01 19 99",
        "29 05 65 93 70 30 01 99 19",
        "19 05 55 84 92 70 30 01",
        "89 09 04 75 93 70 00",
    ),
    ( # 6
        "89 58 25 03 11 40 70 92 84 55 24 03",
        "89 69 37 14 12 30 70 92 84 55 24 02",
        "69 38 15 03 11 40 70 92 84 55 24 13",
        "79 37 04 02 20 60 91 93 74 34 12",
        "89 49 26 03 10 50 82 74 35 04",
        "59 27 04 11 40 70 92 84 55 24 03 22",
    ),
    ( # 7
        "09 99 30",
        "07 09 99 20",
        "09 59 99 54 40",
        "08 49 99 53 30 14 84",
        "09 99 20 84 14",
        "08 59 99 30 15 85",
        "09 99 72 70",
    ),
    ( # 8
        "79 39 17 25 84 92 70 20 01 03 35 86 88 69",
        "39 17 25 84 92 70 20 01 03 35 86 88 49",
        "39 69 88 86 35 03 11 40 70 92 84 25 17 39",
        "55 17 28 49 79 97 75 23 01 20 70 92 73 45",
        "45 15 03 11 30 70 92 74 16 18 39 69 97 45",
        "18 26 84 92 70 30 11 03 35 97 88 59 18",
        "96 75 13 01 30 70 91 93 54 17 28 59 88 96",
    ),
    ( # 9
        "97 79 39 17 15 34 74 96 99 90",
        "98 69 29 07 15 44 85 98 91 70",
        "79 39 17 15 44 74 96 88 79 70",
        "97 78 49 17 04 33 74 97 80",
        "89 49 18 06 14 44 85 89 73 50 10",
        "18 49 79 96 75 34 15 17 49 79 96 80",
        "79 49 18 06 14 44 85 89 70 40",
    ),
)


def normalize(x):
    """Independent per-axis normalization, without batch statistics."""
    x = np.asarray(x, dtype=np.float64)
    a = np.min(x, axis=1, keepdims=True)
    r = np.ptp(x, axis=1, keepdims=True)
    return (2 * (x - a) - r) / np.where(r > 0, r, 1)


def draw(line, width, slant):
    x, y = np.array([[int(i) for i in pair] for pair in line.split()]).T
    xy = np.stack((width*x + slant*y, y), axis=-1)
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(xy, axis=0), axis=1))]
    if np.any(np.diff(arc) <= 0):
        raise ValueError("duplicate adjacent knot")
    return np.array([np.interp(np.linspace(0, arc[-1], 8), arc, z) for z in xy.T]).T


@lru_cache(maxsize=1)
def bank():
    rows, start = [], []
    for shapes in SHAPES:
        start.append(len(rows))
        rows.extend(draw(line, w, s) for line in shapes
                    for w in (.76, .50, 1.04) for s in (0., .16, -.14))
    p, starts = normalize(rows), np.asarray(start, dtype=int)
    p.setflags(write=False)
    starts.setflags(write=False)
    return p, starts
