"""Numerical rank conditions for the exact-preservation statement."""
import json
import sys
import numpy as np
from projection_select import Network, Tokens, PROTECT, p


def spectrum(x):
    s = np.linalg.svd(x, compute_uv=False)
    return dict(shape=x.shape, rank=int(np.linalg.matrix_rank(x)),
                minimum=float(s[-1]), maximum=float(s[0]))


def report(m, t):
    out = dict(protect=spectrum(p.language(m, t, PROTECT).x),
               all_centered=spectrum(m.unembed-m.unembed.mean(0)))
    for name, size in (("airline", 15), ("retail", 16)):
        enc = p.ActionEncoder(m, t, name, size)
        other = np.delete(m.unembed, enc.labels, axis=0)
        out[name] = dict(contrast=spectrum(enc.u[:-1]-enc.u[-1]),
                         other=spectrum(other-other.mean(0)))
    return out


if __name__ == "__main__":
    print(json.dumps(report(Network(sys.argv[1]), Tokens(sys.argv[1])), indent=2, sort_keys=True))
