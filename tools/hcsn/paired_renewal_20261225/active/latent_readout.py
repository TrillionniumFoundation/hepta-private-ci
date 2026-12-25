"""Test analytically marginalized bits and pressure-gated delivery on identical inputs."""

from pathlib import Path
import sys, json
import numpy as np
import torch
from scipy.special import ndtr
from latent import DIM, TAU, metrics, sample, METHODS
from latent_fit import SIZES
from selective import smooth, gain
from fit_quotes import coefficients, Model
from bench import build
from paired import RHO
from quotes import boundary, Q0, DQ


@torch.inference_mode()
def read(inputs, ws, prices):
    x, d, y = inputs
    Y = torch.from_numpy(y)
    p = torch.from_numpy(ndtr(np.einsum("btd,kd->kbt", x, ws) / TAU))
    states = torch.from_numpy(d)
    m = (0.2 * states[:, 0])[None].expand(p.shape[0], -1)
    phase, ac = torch.zeros_like(m), torch.zeros_like(m)
    linear = states[:, 0]
    posterior = linear
    for j in range(p.shape[-1]):
        symbol = states[:, j + 1]
        u = 0.09 * symbol
        prob = p[:, :, j]
        marker = prob - 0.5
        posterior = (1 - prob) * posterior + prob * symbol
        weight = smooth(prob)
        linear = (1 - weight) * linear + weight * symbol
        for _ in range(6):
            k = gain(m, u, marker)
            v = prices.rate(u.expand_as(m), torch.tanh(k * m))
            ac = 0.5 * ac + RHO / torch.pi * torch.sin(torch.pi * v) * torch.cos(
                2 * torch.pi * (phase + 0.5 * v)
            )
            phase = phase + v
            m = 0.5 * m + v - 0.5
    # Read only the tariffs: one expected sign boundary or the two physical wires.
    probs = boundary(Q0 + DQ * posterior)
    b0 = boundary(torch.tensor(Q0, dtype=m.dtype))
    wires = boundary(Q0 + DQ * torch.stack((m + ac, m - ac), -1))
    lo, hi = torch.full_like(wires, -1.0), torch.ones_like(wires)
    for _ in range(42):
        mid = (lo + hi) * 0.5
        flag = boundary(Q0 + DQ * mid) < wires
        lo, hi = torch.where(flag, mid, lo), torch.where(flag, hi, mid)
    decoded = ((lo + hi) * 0.5).mean(-1)

    def correct(a):
        return ((a > 0) == (Y > 0)).sum(1)

    if (decoded - m).abs().max() > 1.0e-10 or not torch.equal(
        correct(probs - b0), correct(posterior)
    ):
        raise ArithmeticError("readout")
    return [
        dict(physical=int(c), linear=int(l), marginal=int(z))
        for c, l, z in zip(
            correct(decoded), correct(linear), correct(probs - b0), strict=True
        )
    ]


def run(raw):
    torch.set_num_threads(1)
    records = json.loads(Path(raw).read_text())
    if len(records) != 30:
        raise ValueError("suite")
    prices = Model(build("hx_bp", 53, "cpu").double(), coefficients(), True)
    for seed in range(10):
        rng = np.random.default_rng(7900 + seed)
        w = rng.normal(size=DIM)
        w /= np.linalg.norm(w)
        train = sample(rng, 1024, 12, w)
        valid = sample(rng, 1024, 12, w)
        test = sample(rng, 2048, 12, w)
        long = sample(rng, 1024, 64, w)
        for n in SIZES:
            row = next(r for r in records if r["seed"] == seed and r["n"] == n)
            assert {r["method"] for r in row["records"]} == set(METHODS)
            fitted = np.array([r["vector"] for r in row["records"]] + [w.tolist()])
            for key, a in [("test", test)] + ([("long", long)] if n == 1024 else []):
                out = read(a, fitted, prices)
                for r, d in zip(row["records"], out[:-1], strict=True):
                    if (
                        d["marginal"] != r[key][1]
                        or abs(metrics(a, np.array(r["vector"]))[0] - r[key][0]) > 1e-11
                    ):
                        raise ArithmeticError(key)
                    r[key + "_readout"] = d
                row[key + "_true"] = out[-1]
            for r in row["records"]:
                weight = np.array(r["vector"])
                assert abs(metrics(valid, weight)[0] - r["hist"][-1][1]) < 1.0e-10
                assert len(train[0]) >= n
            print(
                seed,
                n,
                [(r["method"], r["test_readout"]["physical"]) for r in row["records"]],
                flush=True,
            )
    for n in SIZES:
        Path(f"latent_{n}.json").write_text(
            json.dumps(
                [r for r in records if r["n"] == n],
                allow_nan=False,
                separators=(",", ":"),
            )
            + "\n"
        )


if __name__ == "__main__":
    run(sys.argv[1])
