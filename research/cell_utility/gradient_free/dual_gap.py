"""Decompose the difference of the same two solvers without changing the primary run."""
import os
import resource

BUDGET = 3*1024**3
if __name__ == "__main__":
    for variable in ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS",
                     "BLIS_NUM_THREADS", "NUMEXPR_NUM_THREADS"):
        os.environ[variable] = "1"
    soft, hard = resource.getrlimit(resource.RLIMIT_AS)
    if any(bound >= 0 and bound < BUDGET for bound in (soft, hard)):
        raise RuntimeError("address space budget unavailable")
    resource.setrlimit(resource.RLIMIT_AS, (BUDGET, hard))

import argparse
import gc
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_info, threadpool_limits

import hybrid as h
from . import clinc as c, dual_check as d, representation as r, sparse_core as sc, sparse_full

HERE = Path(__file__).parent


def audit(x, y, z, ref, candidate):
    n = len(y)
    delta = candidate-ref
    residual = x.T @ (x @ ref-y)+h.RIDGE*ref
    limited = x.T @ (x @ candidate-y)+h.RIDGE*candidate
    reference_norm = float(np.linalg.norm(residual))
    truncated_norm = float(np.linalg.norm(limited))
    predicted = float(np.sum((x @ delta)**2)/(2*n))
    regularization = float(h.RIDGE*np.sum(delta**2)/(2*n))
    cross = float(np.sum(residual*delta)/n)

    def loss(w):
        return float((np.sum((x @ w-y)**2)+h.RIDGE*np.sum(w**2))/(2*n))

    base, approx = loss(ref), loss(candidate)
    difference = abs(approx-base-predicted-regularization-cross)
    if difference > 1e-10 or not np.isfinite(difference):
        raise ArithmeticError("quadratic gap")
    a, b = z @ ref, z @ candidate
    row = np.arange(len(a))
    winner = a.argmax(axis=1)
    margin = a[row, winner]-np.partition(a, -2, axis=1)[:, -2]
    row_delta = np.max(np.abs(a-b), axis=1)
    y_norm = np.sqrt(np.asarray(z.multiply(z).sum(axis=1)).ravel())
    exact_bound = reference_norm*y_norm/h.RIDGE
    # The margin test is a numerical check, with a fixed safety margin for rounding.
    covered = margin > 2*row_delta+1e-12
    changed = winner != b.argmax(axis=1)
    if np.any(covered & changed):
        raise ArithmeticError("perturbation guarantee")
    empty = float(np.sum(y*y)/(2*n))
    theta = float(1.+x.multiply(x).sum()/h.RIDGE)
    ratio = (np.sqrt(theta)-1.)/(np.sqrt(theta)+1.)
    return dict(reference=base, capped=approx, train_term=predicted, penalty_term=regularization,
                cross_term=cross, identity_error=difference, normal_ref=reference_norm,
                normal_capped=truncated_norm, rhs_norm=float(np.linalg.norm(x.T @ y)),
                ref_gap_bound=reference_norm**2/(2*n*h.RIDGE),
                ref_weight_bound=reference_norm/h.RIDGE,
                ref_query_bound=float(np.max(exact_bound)),
                ref_query_protected=int(np.sum(margin > 2*exact_bound+1e-12)),
                comparison_protected=int(covered.sum()), changed=int(changed.sum()), wrong=int(np.sum(covered & changed)),
                test_rows=len(a), min_margin=float(margin.min()),
                energy_ratio_to_ref=float(np.sqrt((predicted+regularization)/(empty-base))),
                condition_trace_bound=theta, chebyshev_256=float(2*ratio**256))


def trial(x, y, z, truth, saved):
    ref, _ = d.solve(x, y)
    limited, status = d.capped(x, y)
    if status["steps"] != saved["lsqr"]["steps"] or status["exits"] != saved["lsqr"]["exits"]:
        raise ArithmeticError("LSQR stopping drift")
    result = audit(x, y, z, ref, limited)
    for name, metric, w in (("reference", "reference", ref), ("lsqr", "capped", limited)):
        acc = r.per_class(z @ w, truth, np.arange(y.shape[1]))
        if (acc.tolist() != saved[name]["classes"]
                or abs(result[metric]-saved[name]["objective"]) > 1e-10):
            raise ArithmeticError("primary replay drift")
    if result["changed"] != saved["comparison"]["changed"]:
        raise ArithmeticError("decision drift")
    return result


def run(root):
    if (resource.getrlimit(resource.RLIMIT_AS)[0] != BUDGET or BUDGET != d.LIMIT
            or any(p["num_threads"] != 1 for p in threadpool_info())):
        raise RuntimeError("resource limits")
    primary = json.loads((HERE/"dual_check_results.json").read_bytes())["results"]
    chunks, test, _, _ = sparse_full.panel(root)
    texts = [text for rows, _ in chunks for text in rows]
    target = np.eye(120)[np.concatenate([labels for _, labels in chunks])]
    outputs = {}
    for mode, width in (("large", sc.LARGE), ("lexical", 0)):
        mapping = sc.vectorizer(width)
        x = sc.augmented(sc.features(mapping, texts, fit=True))
        z = sc.augmented(sc.features(mapping, test[0]))
        outputs[mode] = trial(x, target, z, test[1], primary[mode])
        del mapping, x, z
        gc.collect()
    inputs = [__file__, d.__file__, sparse_full.__file__, sc.__file__, c.__file__, r.__file__,
              h.__file__, HERE/"dual_check_results.json"]
    return dict(results=outputs, sources={Path(p).name: c.digest(Path(p).read_bytes()) for p in inputs},
                process_peak_kib=d.peak(), as_limit=BUDGET)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    with threadpool_limits(limits=1):
        print(c.canonical(run(args.root)).decode())
