"""R16 follow-up. Restrict the translation of class-pair hyperplanes."""
import numpy as np
from edit import _channels, geometry, plan


def bounded(A, b, W, c, *, relax=False, cap=True, spectral=True):
    """Plan one intercept correction and return diagnostics in canonical units."""
    A, b, W, c = [np.asarray(t, dtype=float) for t in (A, b, W, c)]
    measurement = geometry(A, b, W, c)
    if measurement is None:
        return -1, 0., {}
    H, P, scale = measurement
    _, V = _channels(A, b, W - W.mean(axis=0))
    gram = V @ V.T
    participation = np.trace(gram)**2 / np.sum(gram**2)
    S = H**.7 * P**.3
    k, second = np.argsort(S)[:2]
    gap = S[k] / S[second]
    # In the lower-crowding regime allow slightly weaker evidence.
    broad = relax and participation > 7.15
    threshold, limit = (.74, .88) if broad else (.72, .86)
    if S[k] >= threshold or gap >= limit:
        return -1, 0., {}
    sep = np.min(np.linalg.norm(np.delete(V, k, axis=0) - V[k], axis=1))
    if sep <= 0.:
        return -1, 0., {}
    # Resolve the larger of two risks. Crowded or weakly supported
    # adjustments should translate pairwise boundaries the least.
    strong = float(np.clip((.55 - S[k]) / .16, 0., 1.))
    spread = float(np.clip((participation - 6.95) / .30, 0., 1.)) if spectral else 0.
    floor = .065 + .265 * spread
    radius = floor + (.72 - floor) * strong
    raw = plan(measurement, gate=False)[1]
    delta = min(raw, radius * sep) if cap else raw
    return int(k), float(delta), dict(requested=raw, radius=radius, separation=float(sep),
                                        translated=float(delta / sep), participation=float(participation))


def edit(A, b, W, c):
    """The primary estimator keeps the original gate and activates both limits."""
    k, d, _ = bounded(A, b, W, c)
    new = np.array(c, dtype=float, copy=True)
    if k >= 0:
        new[k] += d
    return new
