"""Exact shared allocation, charged feedback and paired panel evaluation."""
import ctypes
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile

import numpy as np

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
from planner import BITS, MASK, buckets, fit, moment
from evaluate import load, risk

BATCHES = (2, 4, 8, 16, 32)
SENSORS = ("text", "audio", "image", "video")


def build(directory):
    path = Path(directory).resolve() / "inventory.so"
    subprocess.run(["g++", "-std=c++17", "-O3", "-ffp-contract=off", "-shared",
                    "-fPIC", str(HERE/"inventory.cpp"), "-o", str(path)], check=True)
    fn = ctypes.CDLL(str(path)).allocate
    fn.argtypes = [ctypes.c_int]*2 + [ctypes.c_void_p]*4
    fn.restype = ctypes.c_int
    return fn


def allocate(fn, n, counts, cost, forced=None):
    if (type(n) is not int or not 2 <= n <= 32 or len(cost) % n
            or len(cost) < n or len(cost) > 1000000):
        raise ValueError("invalid number of requests")
    cost = np.ascontiguousarray(cost, dtype=np.float64)
    if cost.shape != (len(cost), 16) or not np.isfinite(cost).all():
        raise ValueError("invalid cost table")
    counts = np.asarray(counts)
    if (counts.shape != (4,) or counts.dtype.kind not in "iu"
            or counts.min() < 0 or counts.max() > n):
        raise ValueError("invalid quota")
    counts = np.ascontiguousarray(counts, dtype=np.int32)
    if forced is None:
        forced = np.zeros(len(cost), dtype=np.uint8)
    forced = np.asarray(forced)
    if (forced.shape != (len(cost),) or forced.dtype.kind not in "iu"
            or forced.min() < 0 or forced.max() > 14):
        raise ValueError("invalid prior purchases")
    forced = np.ascontiguousarray(forced, dtype=np.uint8)
    out = np.empty(len(cost), dtype=np.uint8)
    status = fn(len(cost)//n, n, counts.ctypes.data, cost.ctypes.data,
                forced.ctypes.data, out.ctypes.data)
    if status:
        raise ValueError("infeasible inventory")
    used = MASK[out].reshape(-1, n, 4).sum(1)
    if (not (used == counts).all() or not ((out & forced) == forced).all()
            or not ((out > 0) & (out < 15)).all()):
        raise ArithmeticError("allocation mismatch")
    return out


def start(fitted, draft):
    i = buckets(draft, fitted["edge"])
    low = fitted["coarse"][BITS, i]
    q = fitted["posterior"][BITS, i]
    p = fitted["prob"][BITS, i]
    fine = (q*p).sum(-1)
    return low, fine, q


def costs(low, fine):
    return moment(np.where(MASK[None], fine[:, None], low[:, None]), 3.)


def run_arm(fn, model, draft, state, pre, n, quota, observe, feedback):
    idx = np.arange(len(pre))
    out = draft.copy()
    paid = np.zeros(len(pre), dtype=np.uint8)

    def purchase(rows, k):
        if (paid[rows] & (1 << k)).any():
            raise ArithmeticError("duplicate read")
        paid[rows] |= 1 << k
        x = observe(rows, k)
        if x.shape != (len(rows), 4) or not np.isfinite(x).all():
            raise ValueError("invalid observation")
        out[rows, k] = x
        return x

    if feedback:
        low, fine, q = state
        new = fine.copy()
        # Canonical first read: smallest channel in the precommitted mask.
        for k in range(4):
            rows = idx[(pre & ((2 << k)-1)) == (1 << k)]
            scores = purchase(rows, k)
            z = buckets(scores, model["cut"][k])
            new[rows, k] = q[rows, k, z]
        if not np.all(MASK[paid].sum(1) == 1):
            raise ArithmeticError("expected exactly one first read")
        conditional = costs(low, new)
        chosen = allocate(fn, n, quota, conditional, paid)
        saved = (conditional[idx, pre]-conditional[idx, chosen]).reshape(-1, n).sum(1)
        if (saved < -1e-10).any():
            raise ArithmeticError("conditional optimization failed")
    else:
        chosen, saved = pre, None
    for k in range(4):
        purchase(idx[MASK[chosen, k] & ~MASK[paid, k]], k)
    if not np.array_equal(paid, chosen):
        raise ArithmeticError("incorrect total purchases")
    return chosen, out.argmax(-1), saved


def ce(m):
    return float(np.log(m.mean())/3)


def stats(mask, err):
    m = risk(err)
    failed = err.any(-1)
    freq = err.mean(0)
    observed = np.corrcoef(err.T)
    joint = float(np.mean(err.sum(1) >= 2))
    indep = 1-np.prod(1-freq)-sum(freq[j]*np.prod(1-np.delete(freq, j)) for j in range(4))
    both = failed.reshape(-1, 2).all(1).mean()
    return dict(ce=ce(m), exact=int((~failed).sum()), field_error=freq.tolist(),
                multi_error=joint, independent_marginal_multi=float(indep),
                pair_both_error=float(both), independent_pair=float(failed.mean()**2),
                phi_upper=observed[np.triu_indices(4, 1)].tolist(),
                reads=np.bincount(MASK[mask].sum(1), minlength=4).tolist(),
                assignment_sha256=hashlib.sha256(mask.tobytes()).hexdigest())


def paired(a, b, ids):
    aa = a.reshape(-1, 32).mean(1)
    bb = b.reshape(-1, 32).mean(1)
    boot = np.log(aa[ids].mean(1)/bb[ids].mean(1))/3
    return [ce(a)-ce(b), *np.quantile(boot, [.025, .975]).tolist()]


def evaluate(fn, model, x, truth, ref):
    draft = np.ascontiguousarray(x[:, 0])
    state = start(model, draft)
    val = costs(*state[:2])
    idx = np.arange(len(draft))
    rng = np.random.default_rng(458021)
    ids = rng.integers(len(idx)//32, size=(4999, len(idx)//32))
    by_size, marginal, values = {}, {}, {}

    def observe(rows, k):
        return x[rows, 1, k]

    last = None
    for n in BATCHES:
        quota = np.full(4, n//2)
        pre = allocate(fn, n, quota, val)
        base = val[idx, pre]
        if last is not None and ((last-base).reshape(-1, n).sum(1) < -1e-10).any():
            raise ArithmeticError("coarsening invariant")
        last = base
        entry = dict(fitted_ce=ce(base))
        for kind in ("pre", "after"):
            choice, pred, saved = run_arm(fn, model, draft, state, pre,
                                          n, quota, observe, kind == "after")
            err = pred != truth
            entry[kind] = stats(choice, err)
            values[n, kind] = risk(err)
            if saved is not None:
                entry["changed_jobs"] = int((choice != pre).sum())
                entry["conditional_moment_saved_per_job"] = float(saved.mean()/n)
            if n == 2:
                digest = hashlib.sha256(choice[::2].tobytes()).hexdigest()
                key = "static" if kind == "pre" else "reallocate"
                entry[kind]["pair_digest_matches_reference"] = digest == ref[key]["sha256"]
                entry[kind]["ce_delta_from_pair_reference"] = entry[kind]["ce"]-ref[key]["ce"]
            if n > 2:
                entry[kind]["minus_half"] = paired(values[n, kind], values[n//2, kind], ids)
                entry[kind]["minus_2"] = paired(values[n, kind], values[2, kind], ids)
        entry["after_minus_pre"] = paired(values[n,"after"], values[n,"pre"], ids)
        by_size[n] = entry
        if n == 16:
            for k, name in enumerate(SENSORS):
                extra = quota.copy()
                extra[k] += 1
                new = allocate(fn, n, extra, val)
                choice, pred, _ = run_arm(fn, model, draft, state, new, n, extra, observe, False)
                err = pred != truth
                delta = (base-val[idx, choice]).reshape(-1, n).sum(1)
                marginal[name] = dict(ce_change=paired(risk(err), values[n,"pre"], ids),
                                      fitted_moment_saved_per_extra=float(delta.mean()),
                                      exact_change=int((~err.any(1)).sum())-entry["pre"]["exact"],
                                      changed_jobs=int((new != pre).sum()))
    return dict(n=len(x), by_size=by_size, extra_per_16=marginal)


def run(path):
    samples = load(path)
    model = fit(*samples[0])
    ref = json.loads((HERE.parent/"results.json").read_text())
    with tempfile.TemporaryDirectory() as d:
        fn = build(d)
        return {name: evaluate(fn, model, *data, ref[name]["methods"])
                for name, data in zip(("normal", "stress"), samples[1:], strict=True)}


if __name__ == "__main__":
    print(json.dumps(run(Path(sys.argv[1])), indent=2, allow_nan=False))
