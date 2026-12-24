"""Per-sequence two-probe calibration for a delayed real-valued signal."""

import json
from pathlib import Path
from hashlib import sha256
import numpy as np
from pilot_paths import samples, inputs
import analog_eval as old
import gain_eval as more

NAMES = ("original", "repeat", "reverse", "four", "late")


def load(root, case):
    stored = []
    for index in ((0,), (1,), (2,), (3, 4), (5, 6))[case]:
        r = json.loads((root / f"pilot_{index}.json").read_bytes())
        raw, tail = inputs(index)
        assert index == r["index"] and max(r["compare"]) < 1e-11 and r["error"] < 1e-9
        assert r["inputs"] == [sha256(z.tobytes()).hexdigest() for z in (raw, tail)]
        assert np.shape(r["values"]) == raw.shape[:2]
        stored.extend(r["values"])
    x, t = samples(case)
    y = np.asarray(stored)
    if case < 3:
        if case == 0:
            a, _, b, f, _ = old.collect(root)
        else:
            a, b, f = more.collect(root, case - 1)
        assert np.array_equal(x, a) and np.array_equal(t, b)
        y = np.column_stack([f[:, :9], y])
    assert y.shape == (len(x), 11) and np.max(abs(y)) <= 0.135
    return x, t, y


def elementary(x, t, rho):
    a, g = old.elementary(x, t, rho)
    probe = np.tanh(0.1) * g.sum()
    return np.column_stack([a[:, :9], a[:, 17] + probe, a[:, 17] - probe]), g


def adjust(v, b, x):
    z = (b - b[:64].mean()) / max(b[:64].std(), 1e-12)
    out = []
    for j in range(8):
        q = v[:, j : j + 1]
        f = np.column_stack([np.ones(len(z)), z, z**2, q**2, v.mean(1), (v**2).mean(1)])
        w, _, _ = more.fit(q * f, x[:, j : j + 1], 0.0005, False)
        out.append(q * (f @ w).clip(min=0.05))
    return np.hstack(out)


def inverse(v):
    return np.arctanh(np.clip(v * (np.tanh(0.1) / 0.1), -0.999, 0.999))


def decode(y, g, xtrain, bits):
    if bits:
        n = 2 ** (bits - 1) - 1
        y = 0.135 / n * np.rint(y * (n / 0.135))
    q = (y[:, :1] - y[:, 1:9]) / (2 * g)
    scale = (y[:, 9:10] - y[:, 10:11]) / (0.2 * g.sum())
    v = q / scale.clip(min=0.05)
    est = dict(
        direct=q, pilot=v, saturation=inverse(v), trained=adjust(v, y[:, 9:].mean(1), xtrain)
    )
    assert np.all(np.sign(est["trained"]) == np.sign(q))
    s = scale[64:]
    stats = dict(low=float(s.min()), high=float(s.max()), floor=int((s <= 0.05).sum()))
    if not bits:
        # Symmetric v codes. The optional 12-bit scale word is observed for diagnostics only.
        code = np.rint(v.clip(-0.3, 0.3) * (2047 / 0.3))
        decoded = code * (0.3 / 2047)
        est.update(packet=decoded, compact=inverse(decoded))
        stats.update(
            v_clip=int((abs(v[64:]) > 0.3).sum()),
            s_clip=int(((s < 0) | (s > 4)).sum()),
            scale_error=float(abs(np.rint(s.clip(0, 4) * (4095 / 4)) * (4 / 4095) - s).max()),
        )
    return {k: p[64:] for k, p in est.items()}, stats


def evaluate(root):
    g = np.asarray(json.loads((root / "carrier_deriv.json").read_bytes())["last"][-1])
    x0, t0, y0 = load(root, 0)
    result = {}
    for i, tag in enumerate(NAMES):
        x, t, y = load(root, i)
        if i:
            x, t, y = [np.vstack([a[:64], b]) for a, b in ((x0, x), (t0, t), (y0, y))]
        result[tag] = {}
        for model, rho in (("hcsn", None), ("sum", 1.0), ("slow", np.exp(-1 / 4096))):
            a, r = (y, g) if rho is None else elementary(x, t, rho)
            rows = {}
            for bits in (0, 12):
                est, stats = decode(a, r, x[:64], bits)
                rows[str(bits)] = dict(
                    stats=stats, results={k: old.measure(v, x[64:]) for k, v in est.items()}
                )
            result[tag][model] = rows
    return result


if __name__ == "__main__":
    print(json.dumps(evaluate(Path.cwd()), separators=(",", ":"), allow_nan=False))
