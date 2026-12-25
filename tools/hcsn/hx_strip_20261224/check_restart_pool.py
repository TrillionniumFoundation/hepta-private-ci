"""Recompute constants and paired, recording-level and speaker-level metrics."""

import json
from pathlib import Path
from math import sqrt
import numpy as np

BETA = (1.0, 0.25, 0.1, 0.03, 0.01, 0.0)
ALPHA = 0.573835
R = 0.57


def geometry():
    tau = (1 - sqrt(1 - R * R)) / (1 + sqrt(1 - R * R))
    assert 0.09790894 < tau < 0.09790895 and R * 1.1 / (2 * sqrt(0.1)) < 0.991375
    for b in (1.0, 0.25, 0.1, 0.03, 0.01):
        v = np.sqrt([[b], [1.0]]) / sqrt(1 + b)
        m = np.diag([1.0, b])
        pi = v @ np.linalg.solve(v.T @ m @ v, v.T @ m)
        u, s, vt = np.linalg.svd(pi)
        assert np.isclose(s[0], (1 + b) / (2 * sqrt(b))) and np.isclose(s[1], 0.0)
        c = R * vt[:1].T @ v.T
        assert abs(np.linalg.norm(pi @ c @ v) - R * s[0]) < 1e-10
        print("sharp", b, s[0] * R, (b + tau) / (b - tau) if b > tau else None)
    # Check the spectrum on a second, genuinely multidimensional design.
    rng = np.random.default_rng(411)
    for _ in range(12):
        u = np.linalg.qr(rng.normal(size=(45, 7)))[0]
        r = np.kron(np.eye(9), np.ones((1, 5)) / sqrt(5))
        c = r @ u
        z = np.linalg.eigvalsh(c.T @ c)
        for b in BETA:
            m = b * np.eye(len(u)) + (1 - b) * r.T @ r
            a = u @ np.linalg.solve(u.T @ m @ u, u.T @ m)
            assert np.abs(a @ u - u).max() < 1e-10
            assert abs(np.linalg.norm(a, 2) - norm(b, z)) < 1e-9


def norm(b, lam):
    return np.max(np.sqrt(b * b + (1 - b * b) * lam) / (b + (1 - b) * lam))


def read(i):
    d = json.loads(Path(f"restart_pool_{i}.json").read_text())
    old = json.loads(Path(f"restart_trial_{i}.json").read_text())
    assert d["index"] == i and all(d[k] == old[k] for k in ("train", "test", "counts"))
    assert d["prep"] > 0 and d["warm"] > 0
    x = np.array(d["eigen"])
    assert x.shape == (561,) and np.all(np.diff(x) >= 0) and x[0] > 0 and abs(x[-1] - 1.0) < 1e-10
    rows = {(r["beta"], r["method"]): r for r in d["rows"]}
    assert len(rows) == len(d["rows"]) == 21
    for b in BETA:
        cap = norm(b, x)
        assert abs(d["meta"][str(b)]["norm"] - cap) < 1e-10 and d["meta"][str(b)]["cost"] > 0
        for m in (("linear", "bp", "forward", "guard") if b < 0.1 else ("linear", "bp", "forward")):
            r = rows[b, m]
            eta = min(1.0, 0.9 / (R * cap)) if m == "guard" else (0.0 if m == "linear" else 1.0)
            assert abs(eta - r["eta"]) < 1e-10 and abs(r["rate"] - eta * cap * R) < 1e-9
            assert not r["diverged"]
            assert list(r["progress"]) == (["1"] if m == "linear" else ["1", "4", "12", "24"])
            assert len(r["steps"]) == (24 if m == "bp" else 0)
            if m == "bp":
                assert r["probes"] >= 24 and 0 < min(r["steps"]) <= max(r["steps"]) <= 0.23
            elif m != "linear":
                assert max(r["ratios"]) < r["rate"] + 1e-4
                assert r["probes"] == 24 and r["progress"]["24"]["residual"] < 1e-6
            clock = 0.0
            prev = 1.0
            for v in r["progress"].values():
                loss, pool, raw = v["stat"]
                assert abs(loss - (1 - b) * pool - b * raw) < 1e-9 and 0 < pool <= raw + 1e-9
                assert v["right"] == sum(v["speaker"]) and all(
                    0 <= c <= n for c, n in zip(v["speaker"], d["counts"], strict=True)
                )
                assert clock < v["cpu"] and v["query"] > 0 and v["loss"] > 0 and v["drive"] > 0
                if m == "bp":
                    assert loss <= prev + 1e-10
                clock = v["cpu"]
                prev = loss
    assert rows[1.0, "linear"]["progress"]["1"]["pred"] == old["local"]["rows"]["linear"]["pred"]
    return d, rows


def summary(items):
    for b, m in sorted(items[0][1]):
        for j in (["1"] if m == "linear" else ["1", "4", "12", "24"]):
            person = []
            err = []
            times = []
            rates = []
            res = []
            for d, rows in items:
                v = rows[b, m]["progress"][j]
                if d["index"] == -1:
                    a = 100 * v["right"] / d["test"]
                else:
                    person.extend(100 * s / n for s, n in zip(v["speaker"], d["counts"]) if n)
                    times.append(d["prep"] + d["meta"][str(b)]["cost"] + v["cpu"])
                err.append(v["stat"][1])
                rates.append(rows[b, m]["rate"])
                res.append(v["residual"])
            assert len(person) == 10
            print(
                b,
                m,
                j,
                *np.round(
                    [a, np.mean(person), np.mean(err), np.median(times), max(rates), max(res)], 7
                ),
            )


if __name__ == "__main__":
    geometry()
    summary([read(i) for i in range(-1, 5)])
