"""Measure the crossover for a reusable triangular factor without ever forming its inverse."""
import argparse
from pathlib import Path
import platform
import resource
import subprocess

import numpy as np
import scipy
import sklearn
from threadpoolctl import threadpool_limits, threadpool_info

from ... import clinc as c
from .. import algebra as a, study as base
from . import triangular as t

HERE = Path(__file__).parent
BATCH = (1, 2, 4, 8, 16, 32, 64, 100, 128, 256, 512)
ROUNDS = (1, 2, 4, 8, 16, 32, 64, 128)
METHODS = ("cached", "onsite", "reassemble", "rank", "once")
POOL_SEED, SEED = 150512, 150513


def candidates(original_mask):
    first = np.flatnonzero(original_mask)
    remaining = np.random.default_rng(POOL_SEED).permutation(np.flatnonzero(~original_mask))
    indices = np.r_[first, remaining[:412]]
    if len(first) != 100 or len(indices) != 512:
        raise ValueError("unexpected source pool")
    return indices


def measure(paths, rng):
    if tuple(paths) != METHODS:
        raise ValueError("wrong methods")
    results = {name: [] for name in paths}
    orders = []
    for fn in paths.values():
        fn()
    for i in range(11):
        order = rng.permutation(METHODS).tolist()
        orders.append(order)
        for name in order:
            result, elapsed = base.timed(paths[name])
            results[name].append(elapsed)
            del result
    return dict(samples_ms=results, orders=orders,
                summary_ms={name: a.extrema(times) for name, times in results.items()})


def comparison(batches):
    out = {}
    for method in METHODS:
        if method == "rank":
            continue
        previous = None
        cross, wins = [], []
        for row in batches:
            tms = row["times"]
            a_ms, b_ms = tms["samples_ms"]["rank"], tms["samples_ms"][method]
            wins.append(sum(x < y for x, y in zip(a_ms, b_ms, strict=True)))
            faster = tms["summary_ms"]["rank"]["median"] < tms["summary_ms"][method]["median"]
            if previous is not None and previous[1] != faster:
                cross.append([previous[0], row["size"]])
            previous = row["size"], faster
        out[method] = dict(rank_wins=wins, changes=cross)
    return out


def reference(x, y, remove):
    keep = np.ones(x.shape[0], dtype=bool)
    keep[remove] = False
    gram, rhs = a.moments(x[keep], y[keep], 1.)
    return t.solve(gram, rhs), gram, rhs


def evaluate(state, expected, z):
    ref, gram, rhs = expected
    scores, target = z @ state.w, z @ ref.w
    if not np.isfinite(scores).all() or not np.isfinite(target).all():
        raise ArithmeticError("invalid scores")
    normal = float(np.linalg.norm(gram @ state.w-rhs)/np.linalg.norm(rhs))
    err_w = float(np.max(np.abs(state.w-ref.w)))
    err_z = float(np.max(np.abs(scores-target)))
    changed = int((scores.argmax(axis=1) != target.argmax(axis=1)).sum())
    valid = err_w < 1e-7 and err_z < 1e-7 and normal < 1e-8 and changed == 0
    out = dict(normal_relative=normal, max_weight_error=err_w, max_score_error=err_z,
               different=changed)
    if state.r is not None:
        residual = float(np.linalg.norm(state.r.T @ state.r-gram)/np.linalg.norm(gram))
        if np.any(np.tril(state.r, k=-1) != 0.):
            raise ValueError("non-triangular state")
        out.update(factor_relative=residual, max_factor_error=float(np.max(np.abs(state.r-ref.r))))
        valid = valid and residual < 1e-8
    out["passes"] = valid
    return out


def batch_measure(fn, full, x, y, z, pool):
    head, gram, rhs = full
    out = []
    rng = np.random.default_rng(SEED)
    for count in BATCH:
        ids = pool[:count]
        u, v = x[ids].toarray(), y[ids]
        delta, delta_ms = base.timed(a.moments, u, v)
        paths = dict(cached=lambda: t.subtract(gram, rhs, delta),
                     onsite=lambda: t.onsite(gram, rhs, u, v),
                     reassemble=lambda: t.reassemble(head, u, v),
                     rank=lambda: t.edit(fn, head, u, v),
                     once=lambda: t.once(head, u, v))
        times = measure(paths, rng)
        expected = reference(x, y, ids)
        checks = {name: evaluate(path(), expected, z) for name, path in paths.items()}
        out.append(dict(size=count, source_bytes=u.nbytes+v.nbytes,
                        source_moments_bytes=sum(mat.nbytes for mat in delta),
                        source_moments_ms=delta_ms, times=times, checks=checks))
    return out


def continuous(fn, full, x, y, z, pool):
    head = full[0]
    singles, cycles = [], []
    u, v = x[pool].toarray(), y[pool]
    wall = 0.
    for n in range(1, len(u)+1):
        head, elapsed = base.timed(t.edit, fn, head, u[n-1:n], v[n-1:n])
        wall += elapsed
        if n in BATCH:
            singles.append(dict(steps=n, elapsed_ms=wall,
                                check=evaluate(head, reference(x, y, pool[:n]), z)))
    head = full[0]
    wall = 0.
    for n in range(1, max(ROUNDS)+1):
        start = 8*((n-1) % 64)
        block = slice(start, start+8)
        head, elapsed = base.timed(t.edit, fn, head, u[block], v[block])
        wall += elapsed
        if n in ROUNDS:
            removed = evaluate(head, reference(x, y, pool[block]), z)
        head, elapsed = base.timed(t.edit, fn, head, u[block], v[block], 1)
        wall += elapsed
        if n in ROUNDS:
            cycles.append(dict(round=n, elapsed_ms=wall, removed=removed,
                               restored=evaluate(head, full, z)))
    return dict(singles=singles, cycles=cycles)


def run(root, fn):
    release, train, y, mask, test, _ = base.data(root)
    pool = candidates(mask)
    frozen = np.zeros(len(train), dtype=bool)
    frozen[pool] = True
    (x, z, fingerprint), features_ms = base.timed(base.representation, train, frozen, test)
    if x.shape != (15000, 769) or z.shape != (4500, 769):
        raise ValueError("unexpected shape")
    target = np.eye(150)[y]
    (gram, rhs), gram_ms = base.timed(a.moments, x, target, 1.)
    head, fit_ms = base.timed(t.solve, gram, rhs)
    full = head, gram, rhs
    batches = batch_measure(fn, full, x, target, z, pool)
    stream = continuous(fn, full, x, target, z, pool)
    threads = [{k: t[k] for k in ("internal_api", "num_threads", "version")}
               for t in threadpool_info()]
    if any(t["num_threads"] != 1 for t in threads):
        raise RuntimeError("multi-thread library")
    sources = ("PLAN.md", "rank_one.c", "study.py", "triangular.py", "../study.py",
               "../algebra.py", "../../clinc.py", "../../sparse_core.py", "../../clinc_freeze.json")
    return dict(release=release, features=fingerprint, train=len(train), basis=int((~frozen).sum()),
                width=x.shape[1], test=len(test), classes=target.shape[1],
                pool_seed=POOL_SEED, seed=SEED, batches=batches, comparison=comparison(batches),
                continuous=stream, state_bytes=dict(factor=head.r.nbytes, weights=head.w.nbytes,
                                                    gram=gram.nbytes, rhs=rhs.nbytes),
                preparation_ms=dict(features=features_ms, gram=gram_ms, old_solve=fit_ms),
                environment=dict(python=platform.python_version(), os=platform.system(),
                                 numpy=np.__version__, scipy=scipy.__version__,
                                 sklearn=sklearn.__version__, threads=threads, flags=t.FLAGS,
                                 compiler=subprocess.check_output(["cc", "--version"],
                                                                  text=True).splitlines()[0]),
                sources={file: c.digest((HERE/file).read_bytes()) for file in sources},
                peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clinc_repo")
    args = parser.parse_args()
    with threadpool_limits(limits=1), t.kernel() as operation:
        print(c.canonical(run(args.clinc_repo, operation)).decode())
