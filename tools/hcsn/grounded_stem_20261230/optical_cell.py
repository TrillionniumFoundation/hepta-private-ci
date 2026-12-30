"""Finite pre-action 8x8 grayscale digit classifier. Never dispatches an action."""
from functools import lru_cache
from hashlib import sha256
import numpy as np
from scipy import ndimage

from optical_bank import bank, P
from hia_action import choose_receipt
from scale_replay import flow
from tools.hcsn.theta_memory_20261229.memory import from_tolerance

MAIN = "scan_theta"
SAFE = "agreement"
MEM = from_tolerance(.01, rho=P["theta_rho"])


def centered(ink):
    # A partial shift using this image's own first moments, never batch estimates.
    y, x = np.mgrid[0:8, 0:8]
    m = np.maximum(ink.sum((1, 2), keepdims=True), .01)
    def offset(coord, gain):
        shift = (3.5 - (ink*coord).sum((1, 2), keepdims=True)/m)*gain
        return coord - np.clip(shift, -.6, .6)
    i = np.broadcast_to(np.arange(len(ink))[:, None, None], ink.shape)
    return ndimage.map_coordinates(ink, (i, offset(y, .30), offset(x, .65)),
                                   order=1, mode="grid-constant")


def flatten(x):
    a = x.reshape(len(x), -1)
    return a/np.maximum(np.sqrt((a*a).sum(1, keepdims=True)), 1.e-12)


def gradient(x):
    y, z = np.gradient(np.pad(x, ((0, 0), (1, 1), (1, 1))), axis=(1, 2))
    v = np.maximum(0, np.stack([y, -y, z, -z], axis=1))
    return ndimage.gaussian_filter(v, sigma=(0, 0, .55, .55))[:, :, 1:-1, 1:-1]


def shapes(x):
    # Soft topological cues from three fixed binarizations. Ink and cavity
    # profiles use an explicit zero exterior, no inferred acquisition order.
    cuts = np.array([.23, .43, .67])[None, :, None, None]
    bits = x[:, None] > cuts
    exterior = np.zeros_like(bits)
    exterior[:, :, (0, 7), :] = True
    exterior[:, :, :, (0, 7)] = True
    exterior &= ~bits
    for _ in range(64):
        h = np.pad(exterior, ((0, 0), (0, 0), (1, 1), (1, 1)))
        grown = exterior | ((h[:, :, 1:-1, :-2] | h[:, :, 1:-1, 2:] |
                             h[:, :, :-2, 1:-1] | h[:, :, 2:, 1:-1]) & ~bits)
        if np.array_equal(exterior, grown):
            break
        exterior = grown
    cavity = (~bits & ~exterior).mean(1)
    def runs(z):
        return (z & ~np.pad(z[..., :-1], ((0, 0), (0, 0), (0, 0), (1, 0)))).sum(-1).mean(1)
    return np.concatenate([runs(bits), runs(bits.swapaxes(2, 3)),
                           x.sum(1)*.45, x.sum(2)*.45, 2*cavity.reshape(len(x), -1)], axis=1)


def scans(x):
    tr = x.swapaxes(1, 2)
    v = np.stack([x, x[:, :, ::-1], tr, tr[:, :, ::-1]], axis=1).reshape(-1, 8, 1)
    a, gain = P["boundary_drive"]
    d = a+gain*v
    b = flow(d, np.full_like(d, P["boundary_clock"]))
    neutral = flow(np.full((1, 8, 1), a), np.full((1, 8, 1), P["boundary_clock"]))
    t = np.arange(8)
    dt = P["theta_dt"]
    h = (MEM.features(t*dt)*(-np.expm1(-dt*MEM.rates))) @ MEM.weights
    theta = np.tril(h[t[:, None]-t[None, :]]) @ v
    r = P["linear_decay"]
    linear = np.tril((1-r)*r**(t[:, None]-t[None, :])) @ v
    return tuple(y.reshape(len(x), -1) for y in (b-neutral, theta, linear))


def describe(raw):
    x = centered(raw.astype(float)/16.)
    # Directed chamfer distance uses the foreground support, not its complement.
    distances = np.array([ndimage.distance_transform_edt(z < .35) for z in x])
    distances = np.minimum(distances, 2.5)/2.5
    mass = x/np.maximum(x.sum((1, 2), keepdims=True), .01)
    block = [flatten(v) for v in (x, gradient(x), shapes(x), *scans(x))]
    return block + [mass.reshape(len(x), -1), distances.reshape(len(x), -1)]


@lru_cache(1)
def templates():
    return describe(bank()[0])


def classify_block(x):
    a = describe(x)
    b = templates()
    _, start = bank()
    def fixed(d):
        return np.rint(np.clip(d, 0., 2.)*P["q"]).astype("i8")
    ink, grad, geometry, scan, theta, linear = [
        fixed(1-u @ v.T) for u, v in zip(a[:6], b[:6], strict=True)]
    chamfer = fixed(.5*(a[6] @ b[7].T+a[7] @ b[6].T))
    bank_rows = (ink, grad, geometry, chamfer, scan, theta)
    weights = -np.array(P["readout"])
    g = sum(int(w)*z for w, z in zip(weights[:4], bank_rows[:4], strict=True))
    baseline = g + weights[4]*scan
    def perclass(matrix):
        return np.minimum.reduceat(matrix, start, axis=1)
    objective = baseline+weights[5]*theta
    # Exactly one common stroke hypothesis per candidate in the HIA readout.
    ends = [*start[1:], objective.shape[1]]
    pick = np.stack([p+objective[:, p:q].argmin(1)
                     for p, q in zip(start, ends, strict=True)], axis=1)
    rows = np.stack([np.take_along_axis(z, pick, axis=1) for z in bank_rows], axis=-1)
    return rows, {
        "one_shape": ink[:, start],
        "nearest_image": perclass(ink),
        "edge": perclass(grad),
        "chamfer": perclass(chamfer),
        "static": perclass(g),
        "without_theta": perclass(baseline),
        "without_renewal": perclass(g+weights[5]*theta),
        "simple_decay": perclass(g+(weights[4]+weights[5])*linear),
        "renewal_alone": perclass(scan),
        "theta_alone": perclass(theta),
        MAIN: perclass(objective),
    }


def decisions(cost):
    best = cost.min(1, keepdims=True)
    return np.where((cost == best).sum(1) == 1, cost.argmin(1), -1)


def run(raw):
    x = np.asarray(raw)
    if (x.ndim != 3 or x.shape[1:] != (8, 8) or not 1 <= len(x) <= 10000 or
            x.dtype.kind not in "iu" or x.min() < 0 or x.max() > 16):
        raise ValueError("expected N by 8 by 8 integer counts 0..16")
    out, digest, vm_program = {}, sha256(), None
    for i in range(0, len(x), 48):
        block = x[i:i+48]
        rows, costs = classify_block(block)
        results = {k: decisions(v) for k, v in costs.items()}
        gated = []
        for j, row in enumerate(rows.tolist()):
            receipt = choose_receipt(row, P["readout"], -(2**32), 1)
            index, *logits = receipt["values"]
            if index != results[MAIN][j] or logits != (-costs[MAIN][j]).tolist():
                raise ArithmeticError("independent integer mismatch")
            if vm_program is not None and receipt["program_sha256"] != vm_program:
                raise ArithmeticError("program changed")
            vm_program = receipt["program_sha256"]
            digest.update(bytes.fromhex(receipt["input_sha256"]))
            digest.update(np.array(receipt["values"], dtype="<i8").tobytes())
            results[MAIN][j] = index
            best, second = sorted(-s for s in logits)[:2]
            margin = 100*(second-best) >= P["ambiguous_min_gap_pct"]*second
            agree = index == results["static"][j] and index in (
                results["nearest_image"][j], results["edge"][j])
            gated.append(index if margin and agree else -1)
        results[SAFE] = np.array(gated)
        invalid = (block.max((1, 2)) == block.min((1, 2)))
        for k, z in results.items():
            z[invalid] = -1
            out.setdefault(k, []).extend(z.tolist())
    return {k: np.array(v) for k, v in out.items()}, {
        "hia_calls": len(raw), "checked_output_integers": len(raw)*11,
        "program_sha256": vm_program, "input_and_output_sha256": digest.hexdigest()}


def predict(image, *, cautious=False):
    """Return an unprivileged digit proposal for an isolated ink tile, or -1."""
    x = np.asarray(image)
    if x.shape != (8, 8):
        raise ValueError("expected an isolated 8x8 count image")
    return int(run(x[None])[0][SAFE if cautious else MAIN][0])
