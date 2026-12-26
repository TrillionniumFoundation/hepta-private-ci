"""80-digit check of loss differences below absolute-loss FP64 resolution."""
import json
from pathlib import Path

import mpmath as mp
import numpy as np

from check import BinaryIntervals
from logit_edit import ProtectedLogit


def run():
    rng = np.random.default_rng(2026122588)
    model = ProtectedLogit(rng.normal(size=(4, 3)), rng.normal(size=(3, 2)) * .2, lam=.4)
    first = np.array([.2, .4, .7, .8], dtype=np.float64)
    domain = BinaryIntervals(first, first)
    delta, audit = model.solve(domain, tol=1e-12, inner_tol=1e-12)
    coefficients = model.v.T @ delta
    targets = np.column_stack((first, 1 - first))
    evaluation = model.fixed_target(coefficients, targets)
    direction = rng.normal(size=coefficients.shape)
    direction /= np.linalg.norm(direction)
    mp.mp.dps = 80
    a = [[mp.mpf(float(value)) for value in row] for row in coefficients]
    z = [[mp.mpf(float(value)) for value in row] for row in model.z]
    base = [[mp.mpf(float(value)) for value in row] for row in model.base]
    target = [[mp.mpf(float(value)) for value in row] for row in targets]
    lam = mp.mpf(model.lam)

    def objective(weight):
        value = lam / 2 * sum(entry**2 for row in weight for entry in row)
        for i, row in enumerate(base):
            logits = [row[j] + sum(z[i][k] * weight[k][j] for k in range(len(weight))) for j in range(2)]
            value += mp.log(sum(mp.exp(item) for item in logits)) - sum(target[i][j] * logits[j] for j in range(2))
        return value

    original = objective(a)
    rows = []
    for scale in (1e-3, 1e-6, 1e-9, 1e-12):
        increment = scale * direction
        # Compare the exact real sum of the binary64 base and increment, as
        # represented by the analytic difference formula, not rounded a+step.
        changed = [[a[i][j] + mp.mpf(float(increment[i, j])) for j in range(2)] for i in range(len(a))]
        reference = objective(changed) - original
        stable = model.loss_change(coefficients, targets, increment, evaluation)
        naive = model.fixed_target(coefficients + increment, targets)["value"] - evaluation["value"]
        stable_error = abs(mp.mpf(stable) - reference)
        bound = mp.mpf(5e-14) * np.linalg.norm(increment)
        assert stable_error < bound
        rows.append(dict(step_norm=float(np.linalg.norm(increment)), stable_difference=stable,
                         naive_difference=naive, reference=mp.nstr(reference, 40),
                         stable_absolute_error=float(stable_error),
                         naive_absolute_error=float(abs(mp.mpf(naive) - reference)),
                         declared_error_bound=float(bound)))
    assert rows[-1]["naive_absolute_error"] > 100 * rows[-1]["stable_absolute_error"]
    return dict(status="passed", precision_digits=80, rows=rows,
                inner_stationarity_max=float(np.max(abs(evaluation["gradient"]))),
                optimizer_gap=audit["gap"],
                development_note="Initial test incorrectly required the inexact stationary point to have a positive change and naive subtraction to be exactly zero; the independent high-precision error comparison is the relevant check.")


if __name__ == "__main__":
    result = run()
    (Path(__file__).parent / "STABLE_CHECKS.json").write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(json.dumps(result, indent=2))
