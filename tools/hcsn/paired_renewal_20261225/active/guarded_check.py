"""Check the minimax claim including rank loss, empty boxes and analytic no-write cases."""

import itertools
import json
import math

import torch
from guarded_write import Guard, basis


def check():
    torch.set_num_threads(1)
    gen = torch.Generator().manual_seed(56272)

    def rand(*shape):
        return torch.randn(*shape, generator=gen, dtype=torch.float64)

    out = []
    for trial in range(12):
        x = rand(4, 6)
        m = rand(2, 6)
        if trial % 3 == 0:
            m = torch.cat([m, m[-1:]])
            x[3] = x[1]
        if trial % 3 == 1:
            m = x
        if trial % 3 == 2:
            m = m[:0]
        lock = basis(m)
        solver = Guard(x, lock)
        center = rand(4, 2)
        radius = rand(4, 2).abs() * 0.6
        lo, hi = center - radius, center + radius
        d, y, n, gap, skip = solver.protected(lo, hi)
        result = solver.evaluate(d, lo, hi, y, center)
        worst = math.inf
        for bits in itertools.product((False, True), repeat=8):
            t = torch.where(torch.tensor(bits).reshape_as(center), lo, hi)
            worst = min(
                worst,
                float(
                    t.square().sum()
                    - (t - x @ d).square().sum()
                    - 0.25 * d.square().sum()
                ),
            )
        assert abs(worst - result["worst"]) < 1e-10 and worst >= -1e-10
        assert result["gap"] < 1e-8 and float((m @ d).norm()) < 1e-10
        out.append(
            dict(
                trial=trial,
                anchors=len(m),
                rank=lock.shape[1],
                steps=n,
                skip=skip,
                dual_gap=gap,
                vertices=256,
                enum=worst,
                **result,
            )
        )
    # Point midpoint would move the model and harm a feasible target at zero.
    eye = torch.eye(2, dtype=torch.float64)
    lo, hi = eye * -1, 2 * eye
    s = Guard(eye, eye[:, :0])
    d, y, n, gap, skip = s.protected(lo, hi)
    assert not d.count_nonzero() and n == 0
    base = s.evaluate(s.gain @ ((lo + hi) / 2), lo, hi, y, lo)
    assert base["worst"] < 0
    refused = 0
    for a, b in [(hi, lo), (hi * float("nan"), hi), (lo[:1], hi[:1]), (lo, hi.float())]:
        try:
            s.protected(a, b)
        except ValueError:
            refused += 1
    assert refused == 4
    return dict(ambiguous=base, closed_vertices=out, rejected=refused)


if __name__ == "__main__":
    print(json.dumps(check(), allow_nan=False, indent=1))
