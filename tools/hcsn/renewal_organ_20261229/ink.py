"""Direct geometric weights for 8x8 ink. No dataset imports, fitting or randomness."""
import itertools
import numpy as np

# A pair xy denotes pen coordinates on a 0..7 lattice. A space lifts the pen.
STROKES = (
    ("205061665727161120", "3050616566472715132130"),
    ("13314047 2767", "12303037", "22404147"),
    ("122050616253170777", "11205061722407176777"),
    ("112050617243 33546657371606", "007043646657371606"),
    ("5057 500474", "2124047464 6067"),
    ("6010134354746657371606", "60100333546466572706"),
    ("511113152757665443231415", "603022041627476654432313"),
    ("00705227", "00705327 1363"),
    ("205061524314152757665443121120", "305061523304152747665443122130"),
    ("633414122150717457", "54241311205061745537"),
)


def paths(d):
    for path in STROKES[d]:
        if any(len(s) % 2 for s in path.split()):
            raise ValueError("bad stroke")
        yield [np.array([int(i) for i in s], float).reshape(-1, 2) for s in path.split()]


def distance(path, slant, width):
    grid = np.stack(np.meshgrid(np.arange(8), np.arange(8)), -1)
    out = np.full((8, 8), np.inf)
    for stroke in path:
        pts = stroke.copy()
        pts[:, 0] = 3.5 + width * (pts[:, 0] - 3.5) + slant * (3.5 - pts[:, 1])
        for a, b in zip(pts, pts[1:]):
            v = b - a
            t = np.clip((grid - a) @ v / max(v @ v, 1e-8), 0, 1)
            out = np.minimum(out, np.sum((grid - a - t[..., None] * v)**2, -1))
    return out


def features(ink):
    """Scale/contrast invariant correlation on bounded greyscale events."""
    x = np.asarray(ink, float)
    if x.ndim != 3 or x.shape[1:] != (8, 8) or not np.isfinite(x).all():
        raise ValueError("finite 8x8 input batch required")
    x = x.reshape(len(x), 64)
    x = x - x.mean(axis=1, keepdims=True)
    length = np.linalg.norm(x, axis=1, keepdims=True)
    if np.any(length < 1e-8):
        raise ValueError("no contrast")
    return (x / length).astype("<f4").reshape(-1, 2, 32)


def bank():
    samples, labels = [], []
    for d in range(10):
        for p, s, w, sigma in itertools.product(paths(d), (-.08, .12, .32),
                                                 (.53, .71), (.56, .82)):
            labels.append(d)
            samples.append(np.exp(-distance(p, s, w) / (2*sigma*sigma)))
    return features(samples), np.asarray(labels)


def pool(scores, labels):
    return np.stack([scores[:, labels == i].max(axis=1) for i in range(10)], axis=1)


def cheap(events):
    w, labels = bank()
    return pool(events.reshape(-1, 64) @ w.reshape(-1, 64).T, labels)
