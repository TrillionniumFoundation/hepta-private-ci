"""Can freely chosen keys remove the precision problem at equal measurement energy?"""

import json
import torch

from bench import SEEDS
from local_edit import generate, wire, rms
from paired import CURVE, decode, speed
from solver import cubic


def isotropic(x, anchors):
    flat = x.flatten(0, 1)
    basis = torch.linalg.svd(anchors, full_matrices=True).Vh[12:].T
    u, s, vt = torch.linalg.svd(flat @ basis, full_matrices=False)
    k = (u @ vt) * s.square().mean().sqrt()
    projected = flat + (k - flat @ basis) @ basis.T
    error = float((projected.square().sum() / flat.square().sum() - 1).abs())
    drift = float(((projected - flat) @ anchors.T).abs().max())
    if max(error, drift) > 1e-11:
        raise ArithmeticError("probe energy or protected projection drift")
    return projected.view_as(x), error, drift


def estimate(x, anchors, w, observed, table):
    basis = torch.linalg.svd(anchors, full_matrices=True).Vh[12:].T
    k = x.flatten(0, 1) @ basis
    v = decode(observed)
    target, _ = cubic(v, table)
    delta = (
        basis
        @ torch.linalg.lstsq(k, (target - x @ w).flatten(0, 1), driver="gelsd").solution
    )
    return w + delta, float(torch.linalg.svdvals(k)[-1])


def cases():
    table = torch.tensor(CURVE["pieces"])
    for seed in SEEDS:
        x, test, w0, anchors, wstar, _, _ = generate(seed, 1000, True, table)
        better, energy, drift = isotropic(x, anchors)
        for name, q in [("original", x), ("equalized", better)]:
            v = speed(q @ wstar, table)
            observed = wire(q @ wstar, table)
            if v.min() < 0.01 or v.max() > 0.99:
                raise ArithmeticError("margin assumption failed")
            for bits in [8, 10, 12, 16]:
                rounded = (observed * (1 << bits)).round() / (1 << bits)
                w, smin = estimate(q, anchors, w0, rounded, table)
                if (anchors @ (w - w0)).abs().max() > 1e-10:
                    raise ArithmeticError("old keys changed")
                yield dict(
                    seed=seed,
                    keys=name,
                    bits=bits,
                    smallest_singular=smin,
                    v_min=float(v.min()),
                    v_max=float(v.max()),
                    energy_drift=energy,
                    projected_drift=drift,
                    relative_weight=float((w - wstar).norm() / (wstar - w0).norm()),
                    transfer=rms(wire(test @ w, table) - wire(test @ wstar, table)),
                )


if __name__ == "__main__":
    torch.set_num_threads(1)
    torch.set_default_dtype(torch.float64)
    print(json.dumps(list(cases()), separators=(",", ":"), allow_nan=False))
