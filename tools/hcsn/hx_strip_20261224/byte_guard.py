"""Fallback for bits close to the sign transition, with the same two-write interference."""

import argparse
from hashlib import sha256
from pathlib import Path
import json
import numpy as np
from byte_mix import integer, mixing, library, simulate, sources
from roll_switch import payload
from roll_decision import sharpen


def protected(p, a, b, old, new, q):
    # Bits are separate dynamical systems. Recompute BOTH writes for any uncertain bit.
    if a.shape != b.shape or a.shape != p.shape[:-1] + (8,):
        raise ValueError("bit shape")
    safe = np.minimum(abs(a), abs(b)) >= 0.3 + 3 / q + 1e-10
    i, j, g, r, k = np.where(~safe)
    coeff = p[i, j, g, r, :]

    def fix(u, x):
        y = u.copy()
        orig = x[j, g, :, k]
        y[i, j, g, r, k] = (orig * coeff).sum(-1)
        return y

    return fix(a, old), fix(b, new), safe


def check(lib, source, q=251):
    prob, t, _ = sources(source)
    p = np.stack([sharpen(prob, k) for k in (1, 64)])
    old, new = payload(t.shape[1])
    true = (t @ new) > 0
    a = integer(p, q)
    raw = [p @ v for v in (old, new)]
    ref = simulate(*raw, (64, 512, 4096))
    trials = []
    for order in ([0, 1, 2, 3, 4, 5], [5, 4, 3, 2, 1, 0]):
        w = integer(p[..., order], q)[..., np.argsort(order)]
        drive = [mixing(lib, w, v, q) for v in (old, new)]
        x, y, safe = protected(p, *drive, old, new, q)
        for exact, mixed in zip(raw, (x, y)):
            assert np.max(abs(exact[~safe] - mixed[~safe]), initial=0.0) <= 1e-13
            assert ((exact * mixed)[safe] > 0).all()
            assert (abs(exact[safe]) >= 0.3).all()
        obs = simulate(x, y, (64, 512, 4096))
        row = {}
        for delay, u in ref.items():
            assert np.array_equal(obs[delay], u)
            row[str(delay)] = dict(
                digest=sha256(u.tobytes()).hexdigest(),
                hit=(u == true).all(-1).sum((1, 2, 3)).tolist(),
                changed=int(np.sum(u != obs[delay])),
            )
        trials.append(
            dict(
                rows=row,
                bits=(~safe).sum((1, 2, 3, 4)).tolist(),
                bytes=(~safe).any(-1).sum((1, 2, 3)).tolist(),
                ties=int((a != w).any(-1).sum()),
            )
        )
    return trials


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--object", type=Path, required=True)
    p.add_argument("--review", action="store_true")
    args = p.parse_args()
    lib = library(args.object)
    r = {name: check(lib, name) for name in ("tower", "field")}
    out = Path("byte_guard.json")
    if args.review:
        assert r == json.loads(out.read_text())
    else:
        out.write_text(json.dumps(r, separators=(",", ":"), allow_nan=False) + "\n")
    for name, z in r.items():
        print(name, z[0]["bits"], z[0]["bytes"], z[0]["rows"]["4096"], z[1]["bits"])
