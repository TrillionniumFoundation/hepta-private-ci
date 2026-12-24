"""Cross-check compressed moments and derivatives against re-priced independent contracts."""

import json
import numpy as np

from contracts import Killed, Strip, differences, fields, physical, terms, nominal


def run():
    age = np.linspace(0.03, 1.37, 87)[:, None]
    x = np.linspace(0.065, 0.335, 17)[None, :]
    chart = fields(age, x)
    anchor = fields(0, 0.2)

    def direct(point, check=False):
        l, r = point
        op = Killed()
        c = op.c = Strip(physical(l, r))
        k, kr, b, w = terms(l, r)
        if check:
            assert (
                max(
                    abs(k - c.D / c.B),
                    abs(kr - c.Q / c.B),
                    abs(b - c.c1 / c.loss0),
                    abs(w - c.weight),
                )
                < 1e-11
            )
            assert 0 < c.weight < c.cap

        def h(a, d):
            s, e, p = np.moveaxis(op.moments(a, d), -1, 0)
            return 8 * e + 6 * (p - s)

        return h(age, x), h(0, 0.2)

    def approx(point):
        v = np.asarray(differences(*point))
        return chart[..., 1] + chart[..., 2:] @ v, anchor[1] + anchor[2:] @ v

    tests = []
    for l in [0.001, 0.04, 0.100]:
        for r in [0.823, 0.84, 0.854]:
            p = (l, r)
            a, c = direct(p, True)
            b, d = approx(p)
            err = float(abs(a - b).max())
            assert max(err, abs(c - d)) < 1e-11
            tests.append(dict(lam=l, rho=r, max_h=err, anchor=float(abs(c - d))))
    slopes = []
    for point in [nominal(), (0.005, 0.825), (0.091, 0.841), (0.074, 0.852)]:

        def jac(fn, k):
            step = 1e-5
            delta = np.eye(2)[k] * step

            def calc(pt):
                y, z = fn(pt)
                return (y - z).ravel()

            return (calc(point + delta) - calc(point - delta)) / (2 * step)

        a = np.stack([jac(direct, i) for i in range(2)], 1)
        b = np.stack([jac(approx, i) for i in range(2)], 1)
        rel = np.linalg.norm(a - b, axis=0) / np.linalg.norm(a, axis=0)
        assert np.max(rel) < 1e-6
        slopes.append(
            dict(
                point=point,
                relative=rel.tolist(),
                singular=np.linalg.svd(b, compute_uv=False).tolist(),
            )
        )
    basis = chart[..., 2:].reshape(-1, 3)
    original = basis.copy()
    original[:, 0] -= nominal()[1] * basis[:, 1]
    return dict(
        grid=[87, 17],
        tests=tests,
        derivatives=slopes,
        raw_singular=np.linalg.svd(original, compute_uv=False).tolist(),
        centered_singular=np.linalg.svd(basis, compute_uv=False).tolist(),
    )


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
