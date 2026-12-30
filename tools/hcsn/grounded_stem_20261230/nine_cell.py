"""A reversible 3/5 -> 9 patch to the frozen optical reader. No teacher input."""
from functools import lru_cache
from pathlib import Path
from itertools import product
import json
import numpy as np

import optical_bank as ob
import optical_cell as oc

CFG = json.loads((Path(__file__).resolve().parent/"nine_weights.json").read_bytes())
BASE = (oc.MAIN, "static", "without_theta", oc.SAFE)
EDITS = ("base", "geometry", "patch", "veto", "selective")


def tile(raw):
    """Upright, white ink on black. One fixed crop, exact square area average."""
    x = np.asarray(raw)
    if x.shape != (28, 28) or x.dtype != np.uint8:
        raise ValueError("one 28 x 28 uint8 tile")
    y, z = np.nonzero(x >= CFG["bbox_threshold"])
    if not len(y):
        return np.zeros((8, 8), dtype=np.uint8)
    side = max(int(np.ptp(y)), int(np.ptp(z))) + 1
    # Coordinates in sixteenths of a pixel, zero extension outside canvas.
    def overlap(q):
        lo = 8*(int(q.min())+int(q.max())+1-side)
        target = lo+2*side*np.arange(9, dtype=np.int64)[:, None]
        source = 16*np.arange(29, dtype=np.int64)[None, :]
        return np.maximum(0, np.minimum(target[1:], source[:, 1:]) -
                          np.maximum(target[:-1], source[:, :-1]))
    den = 255*(2*side)**2
    mass = overlap(y) @ x.astype(np.int64) @ overlap(z).T
    return ((16*mass+den//2)//den).astype("u1")


def cavity(x):
    """Number of grey thresholds at which each cell is an enclosed background."""
    fg = x[:, None] >= np.arange(1, 17)[None, :, None, None]
    ext = np.zeros_like(fg)
    ext[:, :, (0, 7), :] = True
    ext[:, :, :, (0, 7)] = True
    ext &= ~fg
    for _ in range(63):
        n = np.pad(ext, ((0, 0), (0, 0), (1, 1), (1, 1)))
        new = ext | (~fg & (n[:, :, 2:, 1:-1] | n[:, :, :-2, 1:-1] |
                            n[:, :, 1:-1, 2:] | n[:, :, 1:-1, :-2]))
        if np.array_equal(new, ext):
            break
        ext = new
    return (~fg & ~ext).sum(1)


@lru_cache(1)
def additions():
    variants = list(product(*(ob.P[k] for k in ("widths", "slants", "radii", "row_skew"))))
    rows = []
    for line in CFG["styles"]:
        style = [np.array([[int(p[0]), int(p[1])] for p in s.split()])/9.
                 for s in line.split("/")]
        rows.extend(ob.draw(ob.segments(style), variants))
    images = np.unique(np.stack(rows), axis=0)
    images.flags.writeable = False
    return images, oc.describe(images)


def geometry(a, b):
    """The legacy 4-term integer distance, one shared template per comparison."""
    def fixed(d):
        return np.rint(np.clip(d, 0., 2.)*ob.P["q"]).astype("i8")
    s = sum(-w*fixed(1-u @ v.T)
            for w, u, v in zip(ob.P["readout"][:3], a[:3], b[:3], strict=True))
    s -= ob.P["readout"][3]*fixed(.5*(a[6] @ b[7].T+a[7] @ b[6].T))
    return s.min(1)


def evidence(x):
    h = cavity(x)
    upper, lower = (h[:, rows, 1:7].max((1, 2))
                    for rows in (slice(1, 4), slice(4, 7)))
    a = oc.describe(x)
    old, starts = oc.templates(), ob.bank()[1]
    old_costs = {k: geometry(a, [z[starts[k]:starts[k+1]] for z in old]) for k in (3, 5)}
    return upper, lower, old_costs, geometry(a, additions()[1])


def decide(base, info):
    u, l, old, new = info
    eligible = (base == 3) | (base == 5)
    d = np.where(base == 3, old[3], old[5])
    ratio = CFG["no_hole_percent"]+CFG["upper_per_level_percent"]*np.minimum(u, CFG["upper_cap"])
    flip = eligible & (l <= CFG["lower_limit"]) & (100*new < ratio*d)
    strong = (u >= CFG["high_evidence_upper"]) & (new < d)
    return dict(base=base.copy(), geometry=np.where(eligible & (new < d), 9, base),
                patch=np.where(flip, 9, base), veto=np.where(flip, -1, base),
                selective=np.where(flip, np.where(strong, 9, -1), base))


def undo(edited, indices, saved):
    prior = edited.copy()
    prior[indices] = saved
    return prior


def predict_many(x):
    pred, receipts = oc.run(x)
    out = {f"{k}.{e}": pred[k].copy() for k in BASE for e in EDITS}
    pool = np.flatnonzero(np.logical_or.reduce([np.isin(pred[k], (3, 5)) for k in BASE]))
    for start in range(0, len(pool), 64):
        idx = pool[start:start+64]
        info = evidence(x[idx])
        for k in BASE:
            for e, val in decide(pred[k][idx], info).items():
                out[f"{k}.{e}"][idx] = val
    for k in BASE:
        for e in EDITS:
            v = out[f"{k}.{e}"]
            idx = np.flatnonzero(v != pred[k])
            saved = pred[k][idx].copy()
            if (not np.isin(saved, (3, 5)).all() or not np.isin(v[idx], (-1, 9)).all()
                    or not np.array_equal(undo(v, idx, saved), pred[k])):
                raise ArithmeticError("locality or rollback")
    return out, receipts


def predict(tile8, *, edited=True):
    """An isolated tile, opt-out returns the unchanged pre-patch winner."""
    z = np.asarray(tile8)
    if z.shape != (8, 8):
        raise ValueError("expected 8 x 8 ink counts")
    if not edited:
        return oc.predict(z)
    return int(predict_many(z[None])[0][oc.MAIN+".patch"][0])
