"""Supplement the frozen mathematical gate with singular-design ridge oracles."""
import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from probability import ProbabilityRidge


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    path = Path(args.output)
    if path.exists():
        raise FileExistsError("qualification evidence may not be overwritten")
    first = np.array([-1., -1., 1., 1., -1., -1., 1., 1.])
    second = np.array([-1., 1., -1., 1., -1., 1., -1., 1.])
    h = np.c_[first, first, second, np.ones(8)]
    y = np.array([0, 1, 2, 3, 0, 0, 1, 2])
    targets = np.eye(4)[y]
    solver = ProbabilityRidge(h, y, classes=4)
    checks = []
    for ridge in (1e-4, .01, 1.):
        field, _ = solver.field(ridge)
        oracle = np.linalg.solve(h.T@h+len(h)*ridge*np.diag([1., 1., 1., 0.]), h.T@targets).T
        error = float(np.max(np.abs(field-oracle)))
        checks.append(dict(name="singular_design_ridge_"+str(ridge), max_field_error=error,
                           bound=3e-12, passed=error <= 3e-12))
    field, diagnostics = solver.field(0.)
    null_direction = np.array([1., -1., 0., 0.])
    changed = field+np.arange(1, 5)[:, None]*.37*null_direction
    prediction_error = float(np.max(np.abs(h@(field-changed).T)))
    norm_increase = float(np.sum(changed[:, :-1]**2)-np.sum(field[:, :-1]**2))
    checks.append(dict(name="centered_coefficient_minimum_norm", rank=diagnostics["centered_rank"],
        max_prediction_change=prediction_error, nonbias_squared_norm_increase=norm_increase,
        passed=diagnostics["centered_rank"] == 2 and prediction_error <= 3e-12 and norm_increase > 0))
    constant = np.c_[np.zeros((8, 3)), np.ones(8)]
    degenerate = ProbabilityRidge(constant, y, classes=4)
    for ridge in (0., 1e-4, .01, 1.):
        value, _ = degenerate.field(ridge)
        error = float(np.max(np.abs(constant@value.T-targets.mean(0))))
        checks.append(dict(name="zero_feature_prior_"+str(ridge), max_prediction_error=error,
                           bound=3e-12, passed=bool(error <= 3e-12 and np.all(value[:, :-1] == 0))))
    report = dict(schema="hepta.probability-readout.singular-qualification.v1",
        passed=bool(all(v["passed"] for v in checks)), checks=checks, numpy=np.__version__,
        probability_sha256=hashlib.sha256(Path(__file__).with_name("probability.py").read_bytes()).hexdigest(),
        qualifier_sha256=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        scope="Required singular-design oracle coverage; no natural data or model selection. Original gate and tolerances remain unchanged.")
    path.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps(report))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
