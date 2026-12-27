"""Sixteen fixed synthetic qualifications; preserve each input and observation."""

import argparse
from dataclasses import asdict
from datetime import datetime, timezone
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import platform
import time

import numpy as np

from transport import (Q, G_SCALE, B_SCALE, AffineAdapter, FeatureContract,
                       LocalStatistics, fit, pool, quantization_bound,
                       transform_rows_q24, transport)

SEEDS = tuple(range(16))


def write(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2, sort_keys=True, allow_nan=False)
        stream.write("\n")


def qualify(seed):
    started = time.perf_counter()
    rng = np.random.default_rng(seed)
    canonical = FeatureContract("canonical", "three-coordinates", "physical",
                                "two-targets", "squared-error", ("a", "b"), 1, 3)
    matrices = (((3*Q//2, Q//4, 0, 0), (0, Q, 0, 0), (0, 0, Q//2, 0), (Q//8, -Q//16, 0, Q)),
                ((Q//2, 0, 0, 0), (-Q//4, 2*Q, 0, 0), (0, Q//8, Q, 0), (0, Q//8, -Q//8, Q)))
    parts, raw, z, y, native_rows = [], [], [], [], []
    for client, matrix in enumerate(matrices):
        source = FeatureContract(f"client-{client}", f"schema-{client}", "physical",
                                 canonical.target_units, canonical.objective, canonical.action_ids, 1, 3)
        adapter = AffineAdapter(source, canonical, matrix, f"declared-map-{client}")
        features = rng.integers(-Q//3, Q//3, size=(24, 3)).tolist()
        targets = rng.integers(-Q, Q, size=(24, 2)).tolist()
        rows = tuple((f"{seed}:{client}:{i}", tuple(x), tuple(v))
                     for i, (x, v) in enumerate(zip(features, targets)))
        parts.append(transport(LocalStatistics.from_rows(source, rows), adapter))
        native_rows.extend(transform_rows_q24(rows, adapter))
        for _, x, v in rows:
            z.append([sum(Fraction(a*matrix[i][j], Q*Q) for i, a in enumerate((*x, Q))) for j in range(4)])
            y.append([Fraction(a, Q) for a in v])
        raw.append(dict(contract=asdict(source), adapter=asdict(adapter), rows=rows))
    merged = pool(parts)
    exact_g = [[sum(row[i]*row[j] for row in z) for j in range(4)] for i in range(4)]
    exact_b = [[sum(row[i]*v[j] for row, v in zip(z, y)) for j in range(2)] for i in range(4)]
    checks = dict(exact_gram=[[Fraction(v, G_SCALE) for v in row] for row in merged.gram] == exact_g,
                  exact_rhs=[[Fraction(v, B_SCALE) for v in row] for row in merged.rhs] == exact_b)
    lam, mean = .3 + .05*seed, rng.normal(scale=.1, size=(4, 2))
    precision, natural = lam*np.eye(4), lam*mean
    fit_start = time.perf_counter()
    weights, diagnostics = fit(merged, precision, natural)
    fit_seconds = time.perf_counter() - fit_start
    reference = np.linalg.solve(np.array(exact_g, dtype=float) + precision,
                                np.array(exact_b, dtype=float) + natural)
    checks["centralized_fit"] = bool(np.allclose(weights, reference, atol=1e-12, rtol=1e-12))
    identity = AffineAdapter(canonical, canonical, tuple(tuple(Q*int(i == j) for j in range(4))
                                                        for i in range(4)), "identity")
    native = transport(LocalStatistics.from_rows(canonical, native_rows), identity)
    quantized, _ = fit(native, precision, natural)
    bound = quantization_bound(merged, weights, minimum_precision=lam)
    errors = dict(gram_frobenius=float(np.linalg.norm(np.array(native.gram, dtype=float)/G_SCALE - np.array(exact_g, dtype=float))),
                  rhs_frobenius=float(np.linalg.norm(np.array(native.rhs, dtype=float)/B_SCALE - np.array(exact_b, dtype=float))),
                  weight_frobenius=float(np.linalg.norm(quantized - weights)),
                  centralized_weight_max=float(np.max(np.abs(weights - reference))))
    checks.update({key: value <= bound[key] + 1e-13 for key, value in errors.items() if key in bound})
    return dict(seed=seed, checks=checks, all_checks_passed=all(checks.values()),
                source_clients=raw, canonical_contract=asdict(canonical),
                prior_precision=precision.tolist(), prior_natural=natural.tolist(),
                coefficients=weights.tolist(), quantized_coefficients=quantized.tolist(),
                errors=errors, bounds=bound, diagnostics=diagnostics,
                timing=dict(fit_seconds=fit_seconds, compute_seconds=time.perf_counter()-started))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=False)
    began = time.perf_counter()
    sources = {p.name: hashlib.sha256(p.read_bytes()).hexdigest()
               for p in sorted(Path(__file__).parent.iterdir()) if p.suffix in (".py", ".md")}
    write(args.output/"SOURCE_MANIFEST.json", dict(source_sha256=sources, seeds=SEEDS,
          started_utc=datetime.now(timezone.utc).isoformat(), python=platform.python_version(), numpy=np.__version__))
    results = []
    for seed in SEEDS:
        result = qualify(seed)
        write(args.output/f"seed_{seed:02d}.json", result)
        results.append(result)
    summary = dict(schema="hepta.cell-learning.transport-qualification.v1", seeds=SEEDS,
                   rows_per_seed=48, all_checks_passed=all(r["all_checks_passed"] for r in results),
                   maximum_errors={key: max(r["errors"][key] for r in results) for key in results[0]["errors"]},
                   compute_and_seed_write_seconds=time.perf_counter()-began,
                   synthetic_numerical_qualification=True, native_executions=0,
                   independent_user_trajectories=0, foundation_model_capability_measured=False,
                   source_sha256=sources)
    write(args.output/"SUMMARY.json", summary)
    print(json.dumps(summary, sort_keys=True))
    if not summary["all_checks_passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
