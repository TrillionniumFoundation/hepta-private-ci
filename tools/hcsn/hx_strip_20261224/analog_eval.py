"""Recover continuous messages under unseen per-example continuations, without a class dictionary."""

from hashlib import sha256
import json
from pathlib import Path
import numpy as np
from analog_paths import MASK, samples


def measure(actual, truth):
    error = actual - truth
    return dict(
        rmse=float(np.sqrt((error**2).mean())),
        worst=float(np.abs(error).max()),
        correct=int(((actual * truth) > 0).sum()),
        tied=int((actual == 0).sum()),
    )


def summarize(y, slopes, value):
    raw = []
    for tag in ("flip", "single"):
        for bits in (0, 12):
            a = y
            if bits:
                n = 2 ** (bits - 1) - 1
                a = 0.135 / n * np.rint(y * (n / 0.135))
            if tag == "flip":
                base = a[:, :1]
                u = (base - a[:, 1:9]) / (2 * slopes)
            else:
                base = a[:, 17:]
                u = (a[:, 9:17] - base) / slopes
            row = dict(tag=tag, bits=bits, methods={})

            def assess(name, x):
                row["methods"][name] = measure(x[64:], value[64:])

            assess("direct", u)
            for pred, z in (
                ("linear", np.hstack([u, base])),
                ("product", np.hstack([u, base, base * u])),
            ):
                Z = z[:64]
                sd = Z.std(0).clip(min=1e-12)
                Z = (z - Z.mean(0)) / sd
                H = Z[:64]
                G = H.T @ H / 64
                G.flat[:: len(G) + 1] += 0.005
                mu = value[:64].mean(0)
                W = np.linalg.solve(G, H.T @ (value[:64] - mu) / 64)
                assess(pred, Z @ W + mu)
            if tag == "flip" and bits == 0:
                for k in (3, 4):
                    limit = 2 ** (k - 1) - 1
                    compact = u / np.sqrt(u * u + 0.05**2)
                    ratio = np.rint(limit * compact) / limit
                    decoded = 0.05 * ratio / np.sqrt(np.maximum(1e-15, 1 - ratio**2))
                    assess(f"bounded{k}", np.clip(decoded, -0.2, 0.2))
            raw.append(row)
    return raw


def elementary(values, tails, rho):
    t = np.arange(2048)
    if rho == 1:
        gains = np.full(2048, 0.135 / 4096)
        drift = np.tanh(tails).sum(1) * 0.135 / 4096
    else:
        gains = 0.135 * (1 - rho) * rho ** (4095 - t)
        drift = (0.135 * (1 - rho)) * np.tanh(tails) @ (rho ** (2047 - t))
    slopes = gains.reshape(8, 256).sum(1)
    return (np.tanh(values) * slopes) @ MASK.T + drift[:, None], slopes


def collect(root):
    x, c, t = samples()
    slopes = np.asarray(json.loads((root / "carrier_deriv.json").read_bytes())["last"][-1])
    stored = []
    for i in range(8):
        row = json.loads((root / f"analog_{i}.json").read_bytes())
        sl = slice(16 * i, 16 * i + 16)
        assert row["index"] == i and max(row["compare"]) < 1e-11 and row["error"] < 1e-9
        assert row["inputs"] == [sha256(z.tobytes()).hexdigest() for z in (x[sl], t[sl])]
        stored.extend(row["values"])
    y = np.array(stored)
    assert y.shape == (128, 18) and np.max(abs(y)) <= 0.135
    return x, c, t, y, slopes


def evaluate(root):
    x, c, t, y, g = collect(root)
    result = dict(hcsn=summarize(y, g, x))
    for k, rho in (("sum", 1.0), ("slow", np.exp(-1 / 4096))):
        a, s = elementary(x, t, rho)
        result[k] = summarize(a, s, x)
    return result


if __name__ == "__main__":
    print(json.dumps(evaluate(Path.cwd()), separators=(",", ":"), allow_nan=False))
