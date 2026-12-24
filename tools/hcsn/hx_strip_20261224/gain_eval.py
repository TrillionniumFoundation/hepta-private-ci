"""Fit the same 64 recordings for all three evaluations, separately at each resolution."""

from hashlib import sha256
import json
from pathlib import Path
import numpy as np
import analog_eval as old
from gain_paths import samples


def collect(root, case):
    x, t = samples(case)
    out = []
    for grp in range(2):
        i = 2 * case + grp
        sl = slice(grp * 32, (grp + 1) * 32)
        r = json.loads((root / f"gain_{i}.json").read_bytes())
        assert r["index"] == i and max(r["compare"]) < 1e-11 and r["error"] < 1e-9
        assert r["inputs"] == [sha256(z[sl].tobytes()).hexdigest() for z in (x, t)]
        out.extend(r["values"])
    y = np.asarray(out)
    assert y.shape == (64, 9) and np.max(abs(y)) <= 0.135
    return x, t, y


def fit(A, Y, penalty, center):
    # Only first 64 rows and their labels affect the result.
    h = A[:64]
    mu = h.mean(0) if center else 0.0
    sd = np.sqrt(((h - mu) ** 2).mean(0)).clip(min=1e-12)
    H = (h - mu) / sd
    b = Y.mean(0) if center else 0.0
    C = H.T @ H / 64 + penalty * np.eye(H.shape[1])
    W = np.linalg.solve(C, H.T @ (Y - b) / 64)
    return W / sd[:, None], b, mu


def decode(y, g, xtrain, bits):
    assert y.shape == (128, 9) and xtrain.shape == (64, 8)
    if bits:
        n = 2 ** (bits - 1) - 1
        y = 0.135 / n * np.rint(y * (n / 0.135))
    b = y[:, :1]
    q = (b - y[:, 1:9]) / (2 * g)
    pred = dict(direct=q)
    z = np.hstack((q, b, q * b))
    W, mean, mu = fit(z, xtrain, 0.005, True)
    pred["product"] = (z - mu) @ W + mean
    B = (b - b[:64].mean(0)) / b[:64].std(0).clip(min=1e-12)
    base = np.hstack((np.ones_like(B), B, B**2))
    for m in ("quadratic", "extended"):
        a = []
        for j in range(8):
            v = q[:, j : j + 1]
            c = base
            if m == "extended":
                c = np.column_stack((base, v**2, q.mean(1), (q**2).mean(1)))
            w, _, _ = fit(v * c, xtrain[:, j : j + 1], 0.0005, False)
            a.append(c @ w)
        gain = np.hstack(a)
        pred[m] = q * gain.clip(min=0.05)
        assert np.all(np.sign(pred[m]) == np.sign(q))
    return {key: v[64:] for key, v in pred.items()}


def evaluate(root):
    x0, _, t0, y0, g = old.collect(root)
    result = {}
    for k, (x, t, y) in zip(
        ("original", "repeat", "reverse"),
        [(x0[64:], t0[64:], y0[64:, :9]), collect(root, 0), collect(root, 1)],
        strict=True,
    ):
        result[k] = {}
        for model, rho in (("hcsn", None), ("sum", 1.0), ("slow", np.exp(-1 / 4096))):
            if rho is None:
                a, s = np.vstack((y0[:64, :9], y)), g
            else:
                a, s = old.elementary(np.vstack((x0[:64], x)), np.vstack((t0[:64], t)), rho)
            r = {}
            for bits in (0, 12):
                pred = decode(a[:, :9], s, x0[:64], bits)
                r[str(bits)] = {tag: old.measure(p, x) for tag, p in pred.items()}
            result[k][model] = r
    return result


if __name__ == "__main__":
    print(json.dumps(evaluate(Path.cwd()), separators=(",", ":"), allow_nan=False))
