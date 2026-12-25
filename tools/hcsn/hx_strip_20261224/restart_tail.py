"""Bound relative log loss by keeping each empirical contribution on its own scale."""

import argparse
import ctypes as ct
from pathlib import Path
import json
from time import process_time_ns
import numpy as np
import cdf_validation as core
from cdf_validation import lm as m, SCALE


def library(obj):
    lib = core.interface(obj)
    args = list(lib.prefix_cdf.argtypes)
    args[2] = np.ctypeslib.ndpointer(
        dtype=np.float64, ndim=2, flags="C_CONTIGUOUS,ALIGNED,WRITEABLE"
    )
    lib.prefix_tail.argtypes = args + [ct.c_int]
    lib.prefix_tail.restype = ct.c_int
    return lib


def invoke(lib, x, p, offset, mode, hia=1):
    if mode == 0:
        out = np.empty(p.shape, np.uint64)
        stats, tm = core.invoke(lib, x, p, offset, out, hia)
        q = np.diff(out, axis=1, prepend=np.zeros((len(out), 1), np.uint64))
        return (q.astype(float) + 1) / (SCALE + p.shape[1]), stats, tm
    n, t = x.shape
    assert x.size == len(p) and np.min(x) >= 0 and np.max(x) < p.shape[1]
    x = np.ascontiguousarray(x, dtype=np.uint8)
    p = np.ascontiguousarray(p, dtype=np.float64)
    out = np.empty_like(p)
    stats = np.zeros(4, np.uint64)
    start = process_time_ns()
    status = lib.prefix_tail(x, p, out, stats, n, t, p.shape[1], offset, mode, hia)
    tm = (process_time_ns() - start) * 1.0e-9
    if status:
        raise ValueError(status)
    return out, stats, tm


def bounds(width, d):
    assert -3 <= d <= 13 and 1 <= width <= 1024
    largest = 2.0 ** (d + 2)
    # Upper bound on |relative error| when all inputs besides Q44 rounding are exact.
    D = max(width - 1, 1) + largest
    eps = 1.5 * D / (SCALE - 0.5 * D)
    eta = float(-np.log1p(-eps))
    assert eps < 3.0e-9
    return dict(relative=eps, log=eta, gate=(1 + 4 / (1 - 0.518)) * eta)


def stress(lib):
    x = np.zeros((1, 1024), np.uint8)
    x[0, 1] = 1
    p = np.tile([1.0, 1.0e-60, 1.0e-40], (x.size, 1))
    c, _ = m.counts(x, 3)
    n = c.sum(-1, dtype=np.int64)
    result = []
    for d in (-3, 2, 6, 13):
        b = m.adapt(p, c, n, d)
        rec = dict(offset=d, exact=float(b[-1, 1]), unseen=float(b[-1, 2]))
        for mode, k in enumerate(("floor", "pooled", "separate")):
            q, stats, _ = invoke(lib, x, p, d, mode)
            c_ref, c_stats, _ = invoke(lib, x, p, d, mode, 0)
            assert np.array_equal(c_ref, q) and np.array_equal(c_stats, stats)
            delta = float(np.abs(np.log(q / b)).max())
            if mode == 2:
                assert delta <= bounds(1024, d)["log"] + 1.0e-13
            rec[k] = [float(q[-1, 1]), float(q[-1, 2]), delta]
        result.append(rec)
    return result


def small(lib):
    rng = np.random.default_rng(13236)
    seen = 0
    for t in (1, 8, 67, 1024):
        v = 13
        x = rng.integers(0, v, size=(4, t))
        x[0, :] = 0
        x[1, :] = np.arange(t) % 2
        p = np.exp(-120 * rng.random((x.size, v)))
        p /= p.sum(axis=1, keepdims=True)
        c, _ = m.counts(x, v)
        n = c.sum(-1, dtype=np.int64)
        for d in (-3, 0, 6, 9, 13):
            a = m.adapt(p, c, n, d)
            q, s, _ = invoke(lib, x, p, d, 2)
            other, stats, _ = invoke(lib, x, p, d, 2, 0)
            assert np.array_equal(other, q) and np.array_equal(s, stats)
            assert abs(q.sum(1) - 1).max() < 1.0e-14
            assert abs(q / a - 1).max() < bounds(t, d)["relative"] + 1.0e-13
            assert int(s[1]) == (n > 0).sum() and int(s[2]) == n.sum()
            seen += a.size
    return seen


def compare(x, y, p, b, w, q, spec, ref):
    weights = m.mix_weights(x, p, q, spec)
    scores, gaps = m.evaluate(x, y, p, q, weights)

    def analyze(k):
        a = p * (1.0 - w[k][:, None]) + b * w[k][:, None]
        r = p * (1.0 - weights[k][:, None]) + q * weights[k][:, None]
        first = a.argmax(1)
        second = r.argmax(1)
        log = np.abs(np.log(r / a))
        gap = np.partition(a, -2, axis=1)[:, -2:]
        margin = gap[:, 1] - gap[:, 0]
        delta = np.max(abs(a - r), axis=1)
        prior = ref["results"][k]
        assert m.digest(first.astype(np.uint8).tobytes()) == prior["digest"]
        return dict(
            maximum=float(delta.max()),
            ratio=float(np.max(abs(r / a - 1))),
            log=float(log.max()),
            mix=float(abs(weights[k] - w[k]).max()),
            changes=int((first != second).sum()),
            unlocked=int((margin <= 2 * delta).sum()),
            bpc=scores[k]["bpc"],
            digest=scores[k]["digest"],
            right=scores[k]["right"],
            before=prior["bpc"],
            maxblock=float(np.max(np.abs(np.asarray(scores[k]["by_block"]) - prior["by_block"]))),
        )

    return {k: analyze(k) for k in ("online", "z", "zt", "strong", "posterior", "hedge")}, gaps


def run(lib, root, key):
    vocab, parts = m.load(root, key)
    raw, meta = m.fit(len(vocab), parts)
    doc = json.loads(Path(f"online_{key}.json").read_text())
    assert doc["setup"]["sha"] == meta["sha"]
    rows = []
    for ref in doc["cases"]:
        t = ref["t"]
        x, y = m.cut(parts[2], t)
        spec = ref["validation"]
        d = spec["offset"]
        p, b, w, _ = m.forecast(raw, x, len(vocab), spec)
        row = dict(key=key, t=t, n=x.size, sha=meta["sha"], bound=bounds(t, d), methods={})
        for mode, k in enumerate(("floor", "pooled", "separate")):
            q, s, hia = invoke(lib, x, p, d, mode)
            comp, stats, cpu = invoke(lib, x, p, d, mode, 0)
            assert np.array_equal(q, comp) and np.array_equal(s, stats)
            del comp
            normal = float(abs(q.sum(1) - 1.0).max())
            assert np.min(q) > 0 and normal < 1.0e-12
            scores, gaps = compare(x, y, p, b, w, q, spec, ref)
            if mode == 2:
                assert scores["online"]["log"] <= row["bound"]["log"] + 1e-13
                assert scores["z"]["log"] <= row["bound"]["gate"] + 1e-13
            row["methods"][k] = dict(
                stats=s.tolist(),
                timing=[cpu, hia],
                normal=normal,
                minimum=float(q.min()),
                gaps=gaps,
                scores=scores,
            )
            print(
                key,
                t,
                k,
                s.tolist(),
                [(i, scores[i]["log"], scores[i]["maximum"]) for i in ("online", "z", "hedge")],
                flush=True,
            )
        rows.append(row)
    return rows


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("object", type=Path)
    parser.add_argument("root", type=Path)
    a = parser.parse_args()
    m.torch.set_num_threads(1)
    lib = library(a.object)
    doc = dict(object=core.OBJECT, cells=small(lib), stress=stress(lib))
    print(doc, flush=True)
    doc["runs"] = [z for k in m.HOME for z in run(lib, a.root, k)]
    Path("restart_tail.json").write_text(json.dumps(doc, allow_nan=False, indent=2) + "\n")
