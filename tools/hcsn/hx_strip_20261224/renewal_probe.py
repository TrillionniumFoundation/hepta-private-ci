"""Check table-free HIA against an independent differentiable evaluator and population counts."""

import argparse
import json
import numpy as np
import torch
import renewal_audio as a
import renewal_hia as h


def compare(lib):
    docs = dict(integer=h.checksum(lib))
    rng = np.random.default_rng(71123)
    b = rng.random(1_000_001)
    u = np.linspace(-24.0, 24.0, len(b))
    b[:2] = 0.0, 1.0
    u[:2] = -24.0, 24.0
    u[2::3] = 0.825 - 0.35 * b[2::3] + rng.uniform(-1.0e-6, 1.0e-6, len(b[2::3]))
    u[3::3] = 0.825 - 0.35 * b[3::3] + rng.uniform(-1.0, 1.0, len(b[3::3]))
    x = torch.from_numpy(0.825 - u - 0.35 * b)
    expected = torch.stack(a.charge(x), dim=-1).numpy()
    actual = h.prices(lib, u, b)
    docs["price"] = dict(points=len(b), peak=np.max(np.abs(expected - actual), axis=0).tolist())
    assert (
        np.all(np.isfinite(actual))
        and np.all(actual >= 0)
        and np.all(actual <= np.array([9.0 / 16, 1.0]))
    )
    trials = []
    d = rng.normal(0.5, 0.5, (4096, 12))
    d[10::41, :] = rng.choice([26.0, -30.0, -120.0, 100.0], size=(len(d[10::41]), 12))
    # Near-stopping drives at every step of a deterministic trajectory.
    d[:, 0] = 0.65
    d[:, 1:3] = 0.65 + rng.uniform(-1e-4, 1e-4, (4096, 2))
    for n in [0, 4, 32, 256]:

        def run(flag):
            out, events, final = h.roll(lib, d, n, flag, 711)
            assert np.all(out >= -2.25) and np.all(out <= 3.75)
            r = n // 2
            if n:
                hits = events.astype(np.int64) >> 16
                free = events.astype(np.int64) & 65535
                after = r + np.cumsum(free - hits, axis=0)
                assert np.all(hits[0] <= r) and np.all(free[0] <= n - r)
                assert np.all(hits[1:] <= after[:-1]) and np.all(free[1:] <= n - after[:-1])
                assert np.array_equal(after[-1], final[1])
            else:
                assert not events.any() and np.all((final[1] >= 0) & (final[1] <= 1))
            left = 0
            carry = None
            for right in [1, 3, 91, 581, 1490, 2923, 4096]:
                o, e, carry = h.roll(lib, d[left:right], n, flag, 711, carry, left)
                assert np.array_equal(o, out[left:right]) and np.array_equal(e, events[left:right])
                left = right
            assert np.array_equal(carry, final)
            return out, events, final

        f0, e0, s0 = run(0)
        f1, e1, s1 = run(1)
        if not n:
            ref = a.path(torch.from_numpy(d.T[:, :, None])).squeeze(-1).numpy().T
            docs["fp64"] = float(np.abs(f0 - ref).max())
        trials.append(
            dict(
                n=n,
                changes=int(np.count_nonzero(e0 != e1)),
                signal=float(np.abs(f0 - f1).max()),
                state=np.abs(s1 - s0).max(axis=1).tolist(),
            )
        )
    for fn, args in [
        (h.prices, ([24.001], [0])),
        (h.prices, ([np.nan], [0])),
        (h.prices, ([0], [1.001])),
        (h.roll, (d, -1, 1, 71)),
        (h.roll, (d, 4, 1, 71, np.full((2, 12), 0.5))),
        (h.roll, (d, 0, 0, 71, np.ones((2, 1)))),
        (h.roll, ([[np.inf]], 0, 1, 71)),
        (h.roll, (d, 8194, 1, 71)),
    ]:
        try:
            fn(lib, *args)
        except ValueError:
            continue
        raise AssertionError("domain accepted")
    docs.update(trials=trials, steps=len(d), width=d.shape[1])
    return docs


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("object")
    args = p.parse_args()
    torch.set_num_threads(1)
    print(
        json.dumps(
            compare(h.setup(h.interface(args.object, True))), sort_keys=True, allow_nan=False
        )
    )
