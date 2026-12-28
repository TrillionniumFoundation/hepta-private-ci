"""Verify the two capped LSQR comparisons using a bounded in-place dual solve."""
import os
import resource

LIMIT = 3*1024**3
if __name__ == "__main__":
    for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                     "BLIS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[variable] = "1"
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    if any(bound >= 0 and bound < LIMIT for bound in (soft, hard)):
        raise RuntimeError("address space budget unavailable")
    resource.setrlimit(resource.RLIMIT_AS, (LIMIT, hard))

import argparse
import gc
import json
from pathlib import Path
from time import perf_counter_ns

import numpy as np
from scipy.linalg.lapack import dpotrf, dpotrs
from scipy.sparse.linalg import lsqr
from threadpoolctl import threadpool_info, threadpool_limits

import hybrid as h
from . import class_stream as s, clinc as c, sparse_core as sc, sparse_full as original
from . import representation as r

HERE = Path(__file__).parent
BLOCK = 128


def peak():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss


def lower_gram(x, tile=BLOCK):
    n = x.shape[0]
    if not 1 <= tile <= BLOCK or not 1 <= n <= 12000:
        raise ValueError("matrix outside declared bounds")
    # LAPACK reads only the lower triangle. The upper triangle is not a second copy.
    gram = np.zeros((n, n), dtype=np.float64, order="F")
    temporary = 0
    for start in range(0, n, tile):
        stop = min(start+tile, n)
        cols = x[start:stop]
        block = x[start:] @ cols.T
        values = block.toarray(order="F")
        gram[start:, start:stop] = values
        temporary = max(temporary, values.nbytes+sc.csr_bytes(block))
        del block, values
    gram.flat[::n+1] += h.RIDGE
    return gram, temporary


def solve(x, y, tile=BLOCK):
    if len(y) != x.shape[0] or y.ndim != 2 or y.shape[1] > 120:
        raise ValueError("wrong target shape")
    rss0 = peak()
    start = perf_counter_ns()
    gram, temporary = lower_gram(x, tile)
    build = s.elapsed(start)
    rss1 = peak()
    start = perf_counter_ns()
    factor, info = dpotrf(gram, lower=1, clean=0, overwrite_a=1)
    factor_ms = s.elapsed(start)
    if info != 0 or not np.shares_memory(factor, gram):
        raise ArithmeticError("in-place Cholesky failed")
    rss2 = peak()
    size = gram.nbytes
    start = perf_counter_ns()
    coeff, info = dpotrs(factor, np.asfortranarray(y), lower=1, overwrite_b=1)
    triangular = s.elapsed(start)
    if info != 0:
        raise ArithmeticError("triangular solve failed")
    del factor, gram
    start = perf_counter_ns()
    weights = x.T @ coeff
    recover = s.elapsed(start)
    residual = x @ weights-y
    primal = float(np.linalg.norm(x.T @ residual+h.RIDGE*weights)/np.linalg.norm(x.T @ y))
    dual = float(np.linalg.norm(residual+h.RIDGE*coeff)/np.linalg.norm(y))
    if (not np.isfinite(weights).all() or not np.isfinite(primal+dual)
            or max(primal, dual) >= 1e-8):
        raise ArithmeticError("reference residual failed")
    return weights, dict(primal=primal, dual=dual, build_ms=build, factor_ms=factor_ms,
                         triangular_ms=triangular, recover_ms=recover,
                         model_ms=build+factor_ms+triangular+recover,
                         gram_bytes=size, tile_output_bytes=temporary, in_place=True,
                         high_water_kib=[rss0, rss1, rss2, peak()])


def capped(x, targets):
    start = perf_counter_ns()
    w = np.empty((x.shape[1], targets.shape[1]), order="F")
    exits, steps = [], []
    for index in range(targets.shape[1]):
        vector = np.ascontiguousarray(targets[:, index])
        out = lsqr(x, vector, damp=np.sqrt(h.RIDGE), atol=1e-6, btol=1e-6, iter_lim=256, conlim=0.)
        w[:, index] = out[0]
        exits.append(int(out[1]))
        steps.append(int(out[2]))
    elapsed = s.elapsed(start)
    grad = x.T @ (x @ w-targets)+h.RIDGE*w
    return w, dict(exits=exits, steps=steps, model_ms=elapsed,
                   normal_relative=float(np.linalg.norm(grad)/np.linalg.norm(x.T @ targets)))


def comparison(x, y, z, truth, saved):
    target = np.eye(120)[y]
    ids = np.arange(target.shape[1])
    out = {}
    reference, stats = solve(x, target)
    approx, estimate = capped(x, target)
    a, b = z @ reference, z @ approx
    if not np.isfinite(a).all() or not np.isfinite(b).all():
        raise ArithmeticError("nonfinite scores")
    full = r.per_class(a, truth, ids)
    limited = r.per_class(b, truth, ids)
    if (estimate["exits"] != saved["exits"] or estimate["steps"] != saved["steps"]
            or limited.tolist() != saved["classes"]):
        raise ArithmeticError("capped LSQR replay mismatch")
    def objective(weights):
        return float((np.sum((x @ weights-target)**2)+h.RIDGE*np.sum(weights**2))/(2*len(y)))
    optimum = objective(reference)
    fit = objective(approx)
    delta = approx-reference
    gap = float((np.sum((x @ delta)**2)+h.RIDGE*np.sum(delta**2))/(2*len(y)))
    if abs(fit-optimum-gap) >= 1e-10 or abs(fit-saved["objective"]) >= 1e-10:
        raise ArithmeticError("objective drift")
    mismatch = int(np.sum(a.argmax(axis=1) != b.argmax(axis=1)))
    out["reference"] = dict(**stats, objective=optimum, accuracy=r.summary(full, ids), classes=full.tolist())
    out["lsqr"] = dict(**estimate, objective=fit, accuracy=r.summary(limited, ids), classes=limited.tolist())
    out["comparison"] = dict(objective_gap=gap, max_weight_error=float(np.abs(delta).max()),
                             max_score_error=float(np.abs(a-b).max()), changed=mismatch,
                             decisions_equal=mismatch == 0,
                             macro_close=bool(abs(full.mean()-limited.mean()) <= .001))
    return out


def run(root):
    workers = [{k: p[k] for k in ("internal_api", "version", "num_threads")}
               for p in threadpool_info()]
    if any(p["num_threads"] != 1 for p in workers) or resource.getrlimit(resource.RLIMIT_AS)[0] != LIMIT:
        raise RuntimeError("execution budget not applied")
    previous = json.loads((HERE/"sparse_full_results.json").read_bytes())
    chunks, test, _, setup = original.panel(root)
    texts = [line for rows, _ in chunks for line in rows]
    y = np.concatenate([v for _, v in chunks])
    records = {}
    for mode, width in (("large", sc.LARGE), ("lexical", 0)):
        start = perf_counter_ns()
        vectors = sc.vectorizer(width)
        x = sc.augmented(sc.features(vectors, texts, fit=True))
        z = sc.augmented(sc.features(vectors, test[0]))
        extraction = s.elapsed(start)
        records[mode] = dict(input_ms=extraction, input_shape=x.shape, **comparison(
            x, y, z, test[1], previous["results"][mode]["full"]))
        del x, z, vectors
        gc.collect()
    paths = [__file__, h.__file__, s.__file__, c.__file__, sc.__file__, original.__file__,
             r.__file__, HERE/"sparse_full_results.json"]
    return dict(results=records, setup=setup, threads=workers, block_columns=BLOCK, as_limit=LIMIT,
                process_peak_kib=peak(), sources={Path(p).name: c.digest(Path(p).read_bytes()) for p in paths})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(c.canonical(run(args.root)).decode())
