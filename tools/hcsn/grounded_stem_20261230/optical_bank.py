"""Render a fixed manual stroke bank as 8x8 counts, no fonts or external samples."""
from pathlib import Path
from functools import lru_cache
import json
import itertools
import numpy as np

HERE = Path(__file__).resolve().parent
P = json.loads((HERE/"optical_weights.json").read_bytes())


def stroke_styles():
    v1 = json.loads((HERE/"pen_motion_weights.json").read_bytes())
    v2 = json.loads((HERE/"pen_motion_v2_weights.json").read_bytes())
    for k, lines in enumerate(P["styles"]):
        styles = [[np.asarray(a, dtype=float)] for a in [v1["points"][k]]]
        if str(k) in v2["strokes"]:
            styles.append([np.asarray(q, dtype=float) for q in v2["strokes"][str(k)]])
        for line in lines:
            styles.append([np.array([[int(c[0]), int(c[1])] for c in s.split()])/9.
                           for s in line.split("/")])
        yield styles


def segments(style):
    paths = np.concatenate([np.stack([z[:-1], z[1:]], axis=1) for z in style])
    v = paths.reshape(-1, 2)
    low, span = np.min(v, axis=0), np.ptp(v, axis=0)
    if span[1] < .1 or np.any(np.linalg.norm(paths[:, 0]-paths[:, 1], axis=1) <= 0):
        raise ValueError("degenerate stroke")
    return (paths-low-.5*span)/np.where(span > 0, span, 1.)


def draw(path, views):
    w, slant, radius, skew = np.asarray(views).T
    x = w[:, None, None]*path[..., 0] + slant[:, None, None]*path[..., 1]
    y = path[..., 1]+skew[:, None, None]*path[..., 0]
    q = 4 + np.stack([x, -y], axis=-1)*(8.2-2*radius)[:, None, None, None]
    p = (np.arange(32)+.5)/4
    xx, yy = np.meshgrid(p, p)
    d2 = np.full((len(q), 32, 32), np.inf)
    for line in np.swapaxes(q, 0, 1):
        a = line[:, 0, :]
        delta = line[:, 1, :]-a
        dx, dy = delta.T[..., None, None]
        ox, oy = xx-a[:, 0, None, None], yy-a[:, 1, None, None]
        t = np.clip((ox*dx+oy*dy)/(dx*dx+dy*dy), 0., 1.)
        d2 = np.minimum(d2, (ox-t*dx)**2+(oy-t*dy)**2)
    bits = d2 <= radius[:, None, None]**2
    return bits.reshape(-1, 8, 4, 8, 4).sum((2, 4)).astype("u1")


@lru_cache(1)
def bank():
    variants = list(itertools.product(*(P[k] for k in ("widths", "slants", "radii", "row_skew"))))
    rows, starts, seen = [], [], set()
    for k, styles in enumerate(stroke_styles()):
        starts.append(len(rows))
        for style in styles:
            pictures = draw(segments(style), variants)
            for im in pictures:
                key = (k, im.tobytes())
                if key not in seen:
                    rows.append(im)
                    seen.add(key)
    out, labels = np.stack(rows), np.array(starts)
    out.setflags(write=False)
    labels.setflags(write=False)
    return out, labels
