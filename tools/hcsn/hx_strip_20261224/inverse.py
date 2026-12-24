"""Invert reachable eight-frame boundary paths. No hidden state is supplied to the receiver."""

import itertools
import json
import numpy as np
import torch

from cohort import Table, evolve
from invert_proof import verify


def quadratic_axis(z):
    m = np.floor(z + 0.5)
    u = z - m
    weights = (0.5 * (0.5 - u) ** 2, 0.75 - u * u, 0.5 * (0.5 + u) ** 2)
    return m.astype(int), weights


class Inverse:
    def __init__(self, quadratic=False):
        self.quadratic = quadratic
        fields = Table()
        s, c, p = fields.bank[0].numpy()
        self.s = s
        self.h = 8 * c + 6 * (p - s)
        self.offset = float(6 - 8 * fields.rest[0] - 6 * fields.rest[1])

    def decode(self, b):
        b = np.asarray(b, dtype=np.float64)
        if b.ndim != 2 or b.shape[1] != 8 or not np.isfinite(b).all():
            raise ValueError("expected finite paths of length 8")
        ok = np.ones(len(b), dtype=bool)
        prev = np.zeros(len(b))
        drive = []
        initial = np.ones(len(b))
        born = []
        theta = [np.zeros(len(b))]
        for t in range(8):
            active = [0] + list(range(3, t + 1))
            weight = np.stack([initial if s == 0 else born[s - 3] for s in active], 1)
            ages = np.stack([theta[t] - theta[s] for s in active], 1)
            xpos = np.stack(
                [np.full(len(b), 96.0) if not s else 96 - 640 * b[:, s - 1] for s in active], 1
            )
            # For a rejected path only, keep remaining vector operations in range.
            xpos = np.clip(xpos, 1.0, 190.0)
            j = xpos.astype(int)
            f = xpos - j
            if self.quadratic:
                mid_x, wx = quadratic_axis(xpos)

            def value(u, tab):
                p = (ages + u[:, None]) * 256
                if self.quadratic:
                    mid_t, wt = quadratic_axis(p)
                    values = sum(
                        wt[i] * wx[k] * tab[mid_t + i - 1, mid_x + k - 1]
                        for i in range(3)
                        for k in range(3)
                    )
                    return (weight * values).sum(1)
                i = p.astype(int)
                r = p - i
                low = tab[i, j] * (1 - f) + tab[i, j + 1] * f
                high = tab[i + 1, j] * (1 - f) + tab[i + 1, j + 1] * f
                return (weight * (low + r * (high - low))).sum(1)

            def target(u):
                return 0.35 * prev + 0.08775 * np.tanh(self.offset + value(u, self.h))

            lo = np.full(len(b), 0.03)
            hi = np.full(len(b), 0.17)
            good = (target(lo) < b[:, t]) & (b[:, t] < target(hi))
            ok &= good
            # The proof brackets the derivative even at table knots (both one-sided slopes).
            for _ in range(46):
                mid = (lo + hi) * 0.5
                left = target(mid) < b[:, t]
                lo = np.where(left, mid, lo)
                hi = np.where(left, hi, mid)
            clock = np.where(ok, (lo + hi) * 0.5, 0.1)
            z = (clock - 0.1) / 0.07
            ok &= np.abs(z) < 1
            d = np.arctanh(np.where(ok, z, 0.0)) - 4 * prev
            drive.append(d)
            fire = 1 - value(clock, self.s) - sum(born[-2:])
            born.append(np.where(ok, fire, 0.0))
            theta.append(theta[-1] + clock)
            prev = np.where(ok, b[:, t], 0.0)
        answer = np.stack(drive, 1)
        answer[~ok] = np.nan
        return answer, ok


def stats(x, y, ok):
    a = np.abs(x[ok] - y[ok]).max(1)
    return dict(
        valid=int(ok.sum()),
        total=len(x),
        max=float(a.max()) if len(a) else None,
        median=float(np.median(a)) if len(a) else None,
        p95=float(np.quantile(a, 0.95)) if len(a) else None,
    )


@torch.no_grad()
def boundary(d, dtype=torch.double):
    x = torch.as_tensor(d, dtype=dtype)
    return evolve(Table().to(dtype), x[:, :, None])[0].squeeze(-1).double().numpy()


def run():
    torch.set_num_threads(1)
    proof = verify()
    inv = Inverse()
    rng = np.random.default_rng(1741)
    rows = []
    for p in (1, 2, 4, 6):
        d = p * np.concatenate(
            (rng.uniform(-1, 1, (768, 8)), np.array(list(itertools.product([-1.0, 1.0], repeat=8))))
        )
        full = boundary(d)
        recovered, ok = inv.decode(full)
        record = stats(d, recovered, ok)
        if not ok.all() or record["max"] > 2e-5:
            raise ArithmeticError(record)
        record["roundtrip"] = float(np.abs(boundary(recovered) - full).max())
        fp = stats(d, *inv.decode(boundary(d, torch.float32)))
        rows.append(
            dict(
                limit=p,
                fp64=record,
                fp32=fp,
                quantized={
                    str(k): stats(
                        d,
                        *inv.decode(
                            np.rint(full * ((2 ** (k - 1) - 1) / 0.135))
                            * (0.135 / (2 ** (k - 1) - 1))
                        )
                    )
                    for k in [12, 16, 20, 24, 30]
                },
            )
        )
    test = np.zeros((3, 8))
    test[1, 0] = -0.1
    test[2, 0] = 0.1
    if inv.decode(test)[1].any():
        raise ArithmeticError("accepted impossible first value")
    return dict(table=proof["table"], rows=rows, rejected=3)


if __name__ == "__main__":
    print(json.dumps(run(), indent=2, allow_nan=False))
