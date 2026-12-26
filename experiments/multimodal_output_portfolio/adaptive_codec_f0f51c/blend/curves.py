"""Matched partial revisions for image and video. See PLAN_ZH for the price contract."""

import itertools

import numpy as np

STEPS = 8
MENU = tuple(
    sorted(
        itertools.product(range(STEPS + 1), repeat=2),
        key=lambda p: (int(p[0] > 0) + int(p[1] > 0), sum(p), *p),
    )
)
GRID = np.asarray(MENU)
VERTICES = np.flatnonzero(((GRID == 0) | (GRID == STEPS)).all(1))
WEIGHTS = GRID / STEPS
EDITS = (GRID > 0).sum(1)
FEE = (4 + EDITS) / 128
FULL = MENU.index((STEPS, STEPS))
SCALE = 255**2 * 0.0025


def mix(x, y, k):
    if (
        type(k) is not int
        or k not in range(STEPS + 1)
        or x.shape != y.shape
        or x.dtype != np.uint8
        or y.dtype != np.uint8
    ):
        raise ValueError("invalid blend")
    return (
        ((STEPS - k) * x.astype(np.uint16) + k * y.astype(np.uint16) + STEPS // 2)
        // STEPS
    ).astype("u1")


def normalized_inner(x, y):
    return np.mean(x * y, axis=tuple(range(1, x.ndim))) / SCALE


def geometry(visible, p, q):
    """Post-V features from the two offers and four 100 ms purchased frames."""
    if (
        visible.shape != (len(p), 4, 32, 32, 3)
        or p.shape != (len(p), 5, 32, 32, 3)
        or q.shape != p.shape
    ):
        raise ValueError("wrong evidence")
    raw = visible.astype(np.float64)
    velocity = np.diff(raw, axis=1)
    last = velocity[:, -1:]
    trend = (raw[:, 3:4] - raw[:, :1]) / 3
    dd = velocity[:, 1:] - velocity[:, :-1]
    change = q.astype(float) - p
    freq = np.mean(np.abs(velocity) > 2, axis=(1, 2, 3, 4))
    columns = [freq]
    for v in (velocity, trend, last, dd):
        columns.append(np.log1p(normalized_inner(v, v)))
    for block in (slice(0, 1), slice(1, None)):
        a = change[:, block]
        b = q[:, block].astype(float) - raw[:, -1:]
        denom = normalized_inner(a, a)
        columns.extend(
            (
                np.log1p(denom),
                np.log1p(normalized_inner(b, b)),
                np.mean(a != 0, axis=(1, 2, 3, 4)),
            )
        )
        for v in (last, trend, b):
            product = normalized_inner(v, a)
            columns.extend((np.arcsinh(product), product / (denom + 0.01)))
    return np.column_stack(columns)


def labels(p, q, target):
    """Target side only. The two quadratic sufficient statistics and all rendered losses."""
    mu = []
    nu = []
    scores = []
    for block in (slice(0, 1), slice(1, None)):
        x, y, t = p[:, block], q[:, block], target[:, block]
        d = y.astype(float) - x
        mu.append(normalized_inner(t.astype(float) - x, d))
        nu.append(normalized_inner(d, d))
        quality = []
        for k in range(STEPS + 1):
            err = mix(x, y, k).astype(float) - t
            quality.append(1 / (1 + normalized_inner(err, err)))
        scores.append(np.column_stack(quality))
    return np.column_stack(mu), np.column_stack(nu), np.stack(scores, axis=1)


def risk(fixed, quality):
    """Keep each audio/text component fixed and charge for V even at (0,0)."""
    if fixed.shape != (len(quality), 2) or quality.shape != (len(fixed), 2, STEPS + 1):
        raise ValueError("mismatched scores")
    if not all(
        np.isfinite(v).all() and v.min() >= 0 and v.max() <= 1 for v in (fixed, quality)
    ):
        raise ValueError("score range")
    items = np.stack((quality[:, 0, GRID[:, 0]], quality[:, 1, GRID[:, 1]]), axis=2)
    minimum = np.minimum(items.min(2), fixed.min(1)[:, None])
    gross = (items.sum(2) + fixed.sum(1)[:, None]) / 8 + minimum / 2
    return np.exp(-4 * (gross - FEE))


def features(z, observed, p, q):
    # No new score or target can enter these two designs.
    root = z[:, 0].copy()
    geo = np.concatenate(
        [
            geometry(observed[i : i + 64], p[i : i + 64], q[i : i + 64])
            for i in range(0, len(p), 64)
        ]
    )
    return root, np.column_stack((root, z[:, 2], geo))


def costs(p, q, target, fixed):
    blocks = [
        labels(p[i : i + 64], q[i : i + 64], target[i : i + 64])
        for i in range(0, len(p), 64)
    ]
    mu, nu, quality = (np.concatenate(items) for items in zip(*blocks, strict=True))
    return mu, nu, risk(fixed, quality)


def visible_curvature(p, q):
    """The directional squared norms need no target, once V has been purchased."""
    n = len(p)

    def block(x, y):
        delta = y.astype(float) - x
        return np.column_stack(
            [normalized_inner(d, d) for d in (delta[:, :1], delta[:, 1:])]
        )

    return np.concatenate(
        [block(p[i : i + 64], q[i : i + 64]) for i in range(0, n, 64)]
    )
