"""Purely synthetic tests and measured allocation profile for the numeric comparator."""
import argparse
import hashlib
import json
import math
from pathlib import Path
import statistics
import time
import tracemalloc

import numpy as np
import transformer as model


HERE = Path(__file__).resolve().parent
LOCK = {
    "transformer.py": "517977736fc17a999d437a7dfe6301178b155af8c291c67e5e84657b2311c99f",
    "WEIGHTS.json": "32f7f149a847a3db992c4aa422d3c9de47562d006bb752fd700041aad1175bda",
}
LENGTHS = (1, 8, 16, 32, 64, 128, 256, 512)


def check(ok, message):
    if not ok:
        raise ValueError(message)


def identity():
    for file, expected in LOCK.items():
        check(hashlib.sha256((HERE/file).read_bytes()).hexdigest() == expected, file)
    return {**LOCK, "verify.py": hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}


def independent(input_rows, positioned=True):
    """Evaluate an algebraically reduced reference using scalar Python operations."""
    if not len(input_rows):
        return np.zeros(7)
    rows = input_rows.tolist()
    pos = [(3/(3+i) if positioned else 0.) for i in range(len(rows))]
    def factor(row, p):
        return math.sqrt(2048/(2048 + 2*p*p + 2*math.fsum(s*s for s in row) + 24e-6))
    scales = [factor(x, p) for x, p in zip(rows, pos)]
    z = [[u*s for s in r] for u, r in zip(scales, rows)]
    out = []
    for i, row in enumerate(rows):
        h = row.copy()
        for c, m, a, w in ((1/16, 0., .14, .20), (1/64, .18, .10, .35), (1/32, .55, .18, .45)):
            dots = [math.fsum(x*y for x,y in zip(z[i], zr)) for zr in z]
            logits = [c*dot + m*math.fsum(zr) + a*p*s
                      for dot, zr, p, s in zip(dots, z, pos, scales)]
            maximum = max(logits)
            val = [math.exp(v-maximum) for v in logits]
            den = math.fsum(val)
            for j in range(7):
                h[j] += w * math.fsum(v*zr[j] for v, zr in zip(val, z))/den
        amp = factor(h, pos[i])
        out.append([x+.20*max(0, amp*x-1)+.40*max(0, amp*x-3)+.75*max(0, amp*x-6) for x in h])
    return np.array([math.fsum(v)/len(rows) for v in zip(*out)])


def synthetic(n):
    i, j = np.indices((n, 7))
    return (((11*i + 17*j + 3*i*j) % 65) / 4.) * ((5*i+7*j) % 9 < 4)


def ledger(n):
    record = {}
    model._forward(synthetic(n), model.parameters(), record)
    total = {k: sum(row[k] for row in record.values()) for k in next(iter(record.values()))}
    check(total == {"basic": 108*n*n + 7556*n + 343, "exp": 3*n*n, "sqrt": 2*n,
                    "comparisons": 3*n*(n-1)+21*n}, "arithmetic count")
    return {**total, "attention_bytes": 24*n*n}


def check_model():
    ids = identity()
    w = model.parameters()
    compiled = model.compile_weights()
    check(set(w) == set(compiled) and all(np.array_equal(w[k], compiled[k]) for k in w), "weights")
    test_cases = [synthetic(n) for n in (0, 1, 2, 3, 5, 8, 11, 17, 31, 64)]
    test_cases += [np.ones((11, 7))*16, np.eye(7)*16, np.zeros((10, 7))]
    perm = np.array([4, 6, 0, 1, 3, 5, 2])
    for a in test_cases:
        frozen = a.copy()
        y = model.transformer(a)
        check(np.array_equal(frozen, a), "input mutation")
        check(y.shape == (7,) and y.dtype == np.float64 and np.isfinite(y).all(), "score format")
        check(np.max(abs(y-independent(a))) < 1e-11, "scalar disagreement")
        check(np.max(abs(model.transformer(a[:, perm])-y[perm])) < 1e-11, "class permutation")
    for n in (0, 1, 512):
        check(np.array_equal(model.transformer(np.zeros((n, 7))), np.zeros(7)), "neutral output")
    for bad in (np.zeros(7), np.zeros((1, 6)), np.zeros((513, 7)), np.ones((1, 7))*16.01,
                np.ones((1, 7))*(-1), np.ones((1, 7))*math.inf, np.full((1, 7), math.nan),
                np.full((1, 7), "x"), np.zeros((1, 7), dtype=object), np.ones((1, 7), dtype=bool)):
        try:
            model.transformer(bad)
        except ValueError:
            continue
        raise ValueError("invalid matrix accepted")
    x = np.zeros((8, 7))
    x[0, 1], x[-1, 2] = 4, 4
    y = model.transformer(x)
    no_pos = {**w, "position": np.zeros_like(w["position"])}
    y0 = model._forward(x, no_pos)
    check(abs(y0[1]-y0[2]) < 1e-12 and 1 < y[1]/y[2] < 1.15, "early bias")
    check(abs(y0-independent(x, False)).max() < 1e-12, "position ablation")
    x[-1, 2] += 1
    z = model.transformer(x)
    check(z[2] > z[1], "stronger last token")
    probe = np.zeros((8, 7))
    probe[:7, 0], probe[7, 1] = 1, 4
    q = model.transformer(probe)
    check(q[1] > q[0], "concentrated evidence")
    many = np.zeros((128, 7))
    many[:-1, 0], many[-1, 1] = 1, 4
    check(model.transformer(many)[0] > model.transformer(many)[1], "repetition limit")
    a = synthetic(9)
    deltas = {}
    for target in ("out", "second", "position"):
        ablated = {**w, target: np.zeros_like(w[target])}
        d = float(abs(model._forward(a, ablated)-model.transformer(a)).max())
        check(d > 1e-6, "inactive component "+target)
        deltas[target] = round(d, 9)
    for i in range(3):
        altered = w["out"].copy()
        altered[8*i:8*(i+1)] = 0.
        d = float(abs(model._forward(a, {**w, "out": altered})-model.transformer(a)).max())
        check(d > 1e-6, "inactive head")
        deltas[f"head_{i}"] = round(d, 9)
    # An update to a remote token must change the first row's attention output.
    def first_mixed(a):
        n = len(a)
        u = a @ w["input"] + w["input_bias"] + w["position"][:n]
        packed = model._normalize(u, w, "attention") @ w["qkv"] + w["qkv_bias"]
        qk, kk, vv = packed.reshape(n, 3, 3, 8).transpose(1, 2, 0, 3)
        logits = (qk[:, :1] @ kk.swapaxes(-1, -2))/math.sqrt(8)
        e = np.exp(logits-logits.max(axis=-1, keepdims=True))
        return ((e/e.sum(axis=-1, keepdims=True)) @ vv).reshape(24) @ w["out"]
    zero, remote = np.zeros((512, 7)), np.zeros((512, 7))
    remote[-1, 3] = 8
    check(first_mixed(remote)[3] > first_mixed(zero)[3], "long range")
    entries = sum(a.size for a in w.values())
    return {"frozen": ids, "inputs": "numeric synthetic matrices only",
            "scalar_cases": len(test_cases), "scalar_tolerance": 1e-11,
            "rejections": 10, "parameter_slots": entries,
            "nonzero": sum(int(np.count_nonzero(a)) for a in w.values()),
            "dense_bytes": sum(a.nbytes for a in w.values()),
            "fixed_position_slots": w["position"].size,
            "equal_4_4": y[1:3].round(9).tolist(), "equal_no_position": y0[1:3].round(9).tolist(),
            "early_4_late_5": z[1:3].round(9).tolist(),
            "seven_weak_one_strong": q[:2].round(9).tolist(),
            "many_weak_one_strong": model.transformer(many)[:2].round(9).tolist(),
            "largest_deltas": deltas, "ledger": {str(n): ledger(n) for n in LENGTHS}}


def measure():
    values = {}
    for n in LENGTHS:
        x = synthetic(n)
        model.transformer(x)  # load dense arrays and warm the numeric path
        times = []
        peaks = []
        for _ in range(7):
            start = time.perf_counter_ns()
            model.transformer(x)
            times.append(time.perf_counter_ns()-start)
        for _ in range(3):
            tracemalloc.start()
            before = tracemalloc.get_traced_memory()[0]
            tracemalloc.reset_peak()
            model.transformer(x)
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            peaks.append(peak-before)
        values[str(n)] = {"median_ns": int(statistics.median(times)), "runs_ns": times,
                          "traced_peak_bytes": peaks, "input_bytes": x.nbytes,
                          "attention_bytes": 24*n*n}
    return {"source": identity(), "numpy": np.__version__, "synthetic_only": True,
            "scope": "warm forward; allocation peak excludes pinned model and prepared input",
            "runs": values}


def encoded(x):
    return (json.dumps(x, sort_keys=True, indent=2, allow_nan=False)+"\n").encode()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--new-dir", type=Path)
    parser.add_argument("--profile", type=Path)
    args = parser.parse_args()
    verified = check_model()
    if args.new_dir:
        args.new_dir.mkdir()
        (args.new_dir/"CHECK.json").write_bytes(encoded(verified))
        (args.new_dir/"PROFILE.json").write_bytes(encoded(measure()))
    else:
        check(encoded(verified) == (HERE/"CHECK.json").read_bytes(), "check record mismatch")
        check(json.loads((HERE/"PROFILE.json").read_text())["source"] == identity(), "profile identity")
    if args.profile:
        with args.profile.open("xb") as f:
            f.write(encoded(measure()))
    print("Verified frozen tensors, independent scalar outputs, three heads and arithmetic counts.")
