"""Independent QP/LP, degeneracy, tie, real-target and complete-solver checks."""
import argparse
import hashlib
import json
from pathlib import Path
import sys
from time import perf_counter

import numpy as np
from scipy.optimize import Bounds, LinearConstraint, linprog, minimize

from batch_domain import BatchPairedTargets, paired
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from check import BinaryIntervals
from domains import PairedTargets
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from mf_logit import MatrixFreeLogit


def compare(lo, hi, value, cost):
    old, batch = PairedTargets(lo, hi), BatchPairedTargets(lo, hi)
    projection, linear = batch.project(value), batch.linear(cost)
    expected, expected_linear = old.project(value), old.linear(cost)
    projection_error = float(np.max(abs(projection-expected)))
    linear_error = float(np.max(abs(linear-expected_linear)))
    objective_error = float(np.max(abs(np.sum((linear-expected_linear)*cost, axis=1))))
    assert projection_error < 2e-11 and linear_error < 2e-11 and objective_error < 2e-10
    residual = max(old.check(projection), old.check(linear), batch.check(expected), batch.check(expected_linear))
    assert np.max(abs(batch.project(projection)-projection)) < 2e-11
    assert np.max(abs(batch.project(value+3.)-projection)) < 2e-11
    alternative = batch.project(value+.4*np.sin(value))
    difference = projection-alternative
    firm_error = float(np.max(np.sum(difference*difference, axis=1)-np.sum(difference*(-.4*np.sin(value)), axis=1)))
    assert firm_error < 2e-10
    zero = np.zeros_like(value)
    assert np.max(abs(batch.linear(zero)-old.linear(zero))) < 2e-11
    assert np.array_equal(batch.linear(zero), batch.linear(zero))
    return dict(rows=len(value), classes=value.shape[1], projection_error=projection_error,
                linear_coordinate_error=linear_error, linear_objective_error=objective_error,
                constraint_error=residual, firm_nonexpansive_error=firm_error)


def run(data):
    started = perf_counter()
    rng = np.random.default_rng(20261225092)
    random_records = []
    for classes in (2, 4, 6, 10, 20, 64):
        target = rng.dirichlet(np.ones(classes), size=64)
        center = paired(target)
        lo, hi = center-rng.uniform(.001, .4, center.shape), center+rng.uniform(.001, .4, center.shape)
        random_records.append(compare(lo, hi, rng.normal(size=center.shape), rng.normal(size=center.shape)))
        # Whole simplex, fixed vertices, and extremely redundant finite bounds.
        for kind, lower, upper in (
            ("simplex", np.full((3, classes), -2.), np.full((3, classes), 2.)),
            ("fixed", paired(np.eye(classes)[:min(3, classes)]), paired(np.eye(classes)[:min(3, classes)])),
            ("redundant", np.full((3, classes), -1e100), np.full((3, classes), 1e100)),
        ):
            row = compare(lower, upper, rng.normal(size=lower.shape), rng.normal(size=lower.shape))
            row["kind"] = kind; random_records.append(row)
    independent = []
    for case in range(32):
        classes = (2, 4, 6, 10)[case % 4]
        target = rng.dirichlet(np.ones(classes))
        transform = paired(np.eye(classes))
        center = transform @ target
        lo, hi = center-rng.uniform(.02, .3, classes), center+rng.uniform(.02, .3, classes)
        value, cost = rng.normal(size=classes), rng.normal(size=classes)
        batch = BatchPairedTargets(lo[None, :], hi[None, :])
        projection, linear = batch.project(value[None, :])[0], batch.linear(cost[None, :])[0]
        constraints = [LinearConstraint(np.ones((1, classes)), 1., 1.), LinearConstraint(transform, lo, hi)]
        reference = minimize(lambda x: .5*np.sum((x-value)**2), target, jac=lambda x: x-value,
                             bounds=Bounds(0., np.inf), constraints=constraints, method="SLSQP",
                             options=dict(ftol=1e-12, maxiter=1000))
        lp = linprog(cost, A_ub=np.vstack((transform, -transform)), b_ub=np.r_[hi, -lo],
                     A_eq=np.ones((1, classes)), b_eq=[1.], bounds=(0., None), method="highs")
        assert reference.success and lp.success
        projection_error = float(np.max(abs(projection-reference.x)))
        qp_error = abs(.5*np.sum((projection-value)**2)-reference.fun)
        lp_error = abs(cost @ linear-lp.fun)
        assert projection_error < 2e-6 and qp_error < 2e-9 and lp_error < 2e-9
        independent.append(dict(case=case, classes=classes, maximum_projection_error=projection_error,
                                projection_objective_error=float(qp_error), linear_objective_error=float(lp_error)))
    invalid = 0
    for lo, hi in (([[1., 0.]], [[2., 0.]]), ([[0., 2.]], [[1., 3.]]),
                   ([[0., 1., 0.]], [[1., 2., 1.]]), ([[float("nan"), 0.]], [[1., 1.]])):
        try: BatchPairedTargets(lo, hi)
        except ValueError: invalid += 1
        else: raise AssertionError("invalid target accepted")
    complete = []
    rng = np.random.default_rng(2026122587)
    for case in range(8):
        n, d = 2+case % 4, 3+case % 3
        x = rng.normal(size=(n, d))/np.sqrt(d)
        w0 = rng.normal(size=(d, 2))*.3
        columns = np.eye(d)[:, :case % 2]
        if case % 2:
            lower, upper = rng.uniform(.1, .25, n), rng.uniform(.7, .9, n)
        else:
            lower = rng.uniform(.55, .7, n); upper = np.minimum(lower+.15, .95)
        mass = np.full(n, 1/np.sqrt(2.))
        batch = BatchPairedTargets(np.stack((mass, (2*lower-1)/np.sqrt(2.)), axis=1),
                                   np.stack((mass, (2*upper-1)/np.sqrt(2.)), axis=1))
        results = []
        for domain in (BinaryIntervals(lower, upper), batch):
            solver = MatrixFreeLogit(x, w0, columns, lam=.5)
            results.append(solver.solve(domain, max_outer=1024, max_seconds=15., tol=1e-9))
        error = float(np.max(abs(results[0][0]-results[1][0])))
        assert error < 2e-5 and abs(results[0][1]["upper"]-results[1][1]["upper"]) < 2e-8
        complete.append(dict(case=case, maximum_delta_error=error, old_gap=results[0][1]["gap"],
                             batch_gap=results[1][1]["gap"], converged=results[1][1]["converged"]))
    real = []
    for speaker in (11, 4, 5):
        task = np.load(Path(data)/f"speaker{speaker}_shots20.npz", allow_pickle=False)
        for level in ("physical12", "direct12"):
            lo, hi = task["lo_"+level], task["hi_"+level]
            row = compare(lo, hi, rng.normal(size=lo.shape), rng.normal(size=lo.shape))
            row.update(speaker=speaker, level=level); real.append(row)
    return dict(schema="hcsn.batch-targets.checks.v1", status="passed", random_and_degenerate=random_records,
                independent_qp_lp=independent, invalid_rejected=invalid, complete_solver=complete,
                real_targets=real, elapsed_seconds=perf_counter()-started,
                source_sha256=hashlib.sha256((Path(__file__).parent/"batch_domain.py").read_bytes()).hexdigest(),
                longdouble_precision_bits=np.finfo(np.longdouble).nmant+1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(); parser.add_argument("--data", required=True); parser.add_argument("--out", required=True)
    args = parser.parse_args(); result = run(args.data)
    Path(args.out).write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps(dict(status=result["status"], independent_cases=len(result["independent_qp_lp"]),
                         real_rows=sum(row["rows"] for row in result["real_targets"]), seconds=result["elapsed_seconds"])))
