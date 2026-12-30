"""Probability-head qualification with independent Decimal and linear oracles."""
import argparse
import copy
import decimal
import hashlib
import importlib.util
import json
import math
from pathlib import Path
import platform
import sys
import time

import numpy as np

from probability import ProbabilityRidge, amplitude_edit, probabilities, select_validation, simplex_projection

HERE = Path(__file__).resolve().parent


def active_set_oracle(row):
    with decimal.localcontext() as context:
        context.prec = 70
        values = [decimal.Decimal.from_float(float(v)) for v in row]
        candidates = []
        for mask in range(1, 1 << len(values)):
            support = [i for i in range(len(values)) if mask & (1 << i)]
            threshold = (sum(values[i] for i in support)-1)/len(support)
            if all(values[i] >= threshold for i in support) and all(
                    values[i] <= threshold for i in range(len(values)) if i not in support):
                q = [values[i]-threshold if i in support else decimal.Decimal(0) for i in range(len(values))]
                candidates.append((sum((x-y)**2 for x, y in zip(values, q)), q))
        if not candidates:
            raise AssertionError("independent active-set oracle found no solution")
        return np.array([float(v) for v in min(candidates, key=lambda v: v[0])[1]])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    path = Path(args.output)
    if path.exists():
        raise FileExistsError("qualification evidence must not be overwritten")
    started = time.perf_counter()
    rng = np.random.default_rng(30400)
    checks = []

    def check(name, value, bound, **details):
        checks.append(dict(name=name, measured=float(value), bound=bound,
            passed=bool(np.isfinite(value) and value <= bound), **details))

    for classes in (3, 4):
        scores = np.vstack((rng.normal(size=(20, classes)), np.zeros((1, classes)),
            np.arange(classes)[None, :]/8+2**40))
        projected = simplex_projection(scores)
        reference = np.stack([active_set_oracle(row) for row in scores])
        check(f"decimal_active_set_{classes}", np.max(np.abs(projected-reference)), 3e-12, rows=len(scores))
        check(f"simplex_mass_{classes}", np.max(np.abs(projected.sum(1)-1)), 1e-12)
        check(f"simplex_nonnegative_{classes}", max(0., -float(projected.min())), 0.)
        binary = np.arange(classes)[None, :]/8
        check(f"large_exact_common_offset_{classes}", np.max(np.abs(
            simplex_projection(binary)-simplex_projection(binary+2**40))), 1e-12)
        scores = scores[:20]
        projected = projected[:20]
        targets = rng.dirichlet(np.ones(classes), size=20)
        inequality = ((projected-targets)**2).sum(1)-((scores-targets)**2).sum(1)+((scores-projected)**2).sum(1)
        check(f"projection_variational_bound_{classes}", max(0., float(inequality.max())), 2e-12)
        labels = np.eye(classes)[np.arange(20) % classes]
        for alpha in (1e-4, .001, .01, .1):
            p = probabilities(scores, alpha)
            check(f"strict_probability_mass_{classes}_{alpha}", np.max(np.abs(p.sum(1)-1)), 1e-12)
            checks.append(dict(name=f"strict_probability_floor_{classes}_{alpha}",
                minimum=float(p.min()), passed=bool(p.min() >= alpha/classes*(1-1e-12))))
            excess = ((p-labels)**2).sum(1)-((projected-labels)**2).sum(1)-alpha*(1-1/classes)
            check(f"smoothing_brier_bound_{classes}_{alpha}", max(0., float(excess.max())), 2e-12)
    wrong = np.array([[0., .3, .4]])/.7
    difference = float(np.max(np.abs(wrong-simplex_projection([[-.2, .3, .4]]))))
    checks.append(dict(name="naive_clip_normalize_negative_control", difference=difference, passed=difference > .01))

    hidden = np.c_[rng.normal(size=(23, 5)), np.ones(23)]
    labels = rng.integers(4, size=23)
    targets = np.eye(4)[labels]
    inverse = ProbabilityRidge(hidden, labels, classes=4)
    for ridge in (0., 1e-4, .01, 1.):
        field, _ = inverse.field(ridge)
        penalty = np.diag([1.]*5+[0.])
        oracle = np.linalg.solve(hidden.T@hidden+len(hidden)*ridge*penalty, hidden.T@targets).T
        heldout = np.c_[rng.normal(size=(17, 5)), np.ones(17)]
        check(f"independent_normal_equations_{ridge}", np.max(np.abs(field-oracle)), 2e-12)
        check(f"heldout_linear_oracle_{ridge}", np.max(np.abs(heldout@(field-oracle).T)), 3e-12)
        check(f"affine_probability_mass_{ridge}", np.max(np.abs((heldout@field.T).sum(1)-1)), 3e-12)
    deficient = hidden.copy()
    deficient[:, 1] = deficient[:, 0]
    field, _ = ProbabilityRidge(deficient, labels, classes=4).field(0.)
    reference = np.linalg.lstsq(deficient, targets, rcond=1e-6)[0].T
    check("rank_deficient_training_predictions", np.max(np.abs(deficient@(field-reference).T)), 3e-12)

    readout_path = HERE.parents[3]/"tools/parameter_field/observable_readout.py"
    raw = readout_path.read_bytes()
    assert hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest() == "da657b41854b7a69cb48e432234a4a27bd949eca"
    spec = importlib.util.spec_from_file_location("probability_qualified_legacy_readout", readout_path)
    old = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = old
    spec.loader.exec_module(old)
    lp = np.log(.9*targets+.1/4)
    legacy = old.solve_observable_readout(hidden, lp, require_consistent=False).field
    unregularized, _ = inverse.field(0.)
    check("analytic_amplitude_field_oracle", np.max(np.abs(amplitude_edit(legacy)-unregularized)), 3e-12)

    counts = np.array([[7, 2, 1], [1, 6, 3], [2, 2, 6]])
    context = np.repeat(np.eye(3), 10, axis=0)
    y = np.concatenate([np.repeat(np.arange(3), row) for row in counts])
    h = np.c_[context, np.ones(30)]
    field, _ = ProbabilityRidge(h, y, classes=3).field(0.)
    query = np.c_[np.eye(3), np.ones(3)]
    truth = counts/10
    recovered = query@field.T
    check("known_conditional_probability_oracle", np.max(np.abs(recovered-truth)), 3e-12)
    p = probabilities(recovered, .01)
    check("known_smoothed_probability_oracle", np.max(np.abs(p-(.99*truth+.01/3))), 3e-12)
    expected_risk = np.sum(truth[:, :, None]*(truth[:, None, :]-np.eye(3)[None, :, :])**2, axis=(1, 2))
    check("proper_brier_bayes_risk", np.max(np.abs(expected_risk-(1-(truth**2).sum(1)))), 3e-12)
    wrong_logits = math.log(28)*(truth-1/3)
    wrong_prob = np.exp(wrong_logits-wrong_logits.max(1, keepdims=True))
    wrong_prob /= wrong_prob.sum(1, keepdims=True)
    gap = float(np.max(np.abs(wrong_prob-truth)))
    checks.append(dict(name="wrong_log_target_link_control", probability_error=gap, passed=gap > .03))
    candidates = [dict(validation=dict(multiclass_brier=.2, nll_nats_per_byte=.7), test=dict(nll=9)),
                  dict(validation=dict(multiclass_brier=.3, nll_nats_per_byte=.6), test=dict(nll=1))]
    changed = copy.deepcopy(candidates)
    changed[0]["test"]["nll"], changed[1]["test"]["nll"] = -100, 100
    checks.append(dict(name="test_decoy_cannot_select", passed=all(select_validation(candidates, key) ==
        select_validation(changed, key) for key in ("multiclass_brier", "nll_nats_per_byte"))))
    rejections = 0
    for operation in (lambda: probabilities([[0, 1]], 0.), lambda: simplex_projection([[float("nan"), 0]]),
        lambda: simplex_projection([[0, 2e6]]), lambda: simplex_projection([[1j, 0]]),
        lambda: inverse.field(-1), lambda: ProbabilityRidge(hidden, labels+.1, classes=4)):
        try:
            operation()
        except ValueError:
            rejections += 1
    checks.append(dict(name="invalid_profile_inputs_rejected", rejected=rejections, passed=rejections == 6))
    report = dict(schema="hepta.probability-readout.qualification.v1", checks=checks,
        passed=all(row["passed"] for row in checks), elapsed_seconds=time.perf_counter()-started,
        environment=dict(python=platform.python_version(), numpy=np.__version__),
        source_sha256={name: hashlib.sha256((HERE/name).read_bytes()).hexdigest()
            for name in ("PROTOCOL.json", "probability.py", "external.py", "qualify.py")},
        legacy_readout_git_blob="da657b41854b7a69cb48e432234a4a27bd949eca",
        scope="Synthetic mathematical/numerical qualification. No corpus fitting or semantic evaluation.")
    path.write_text(json.dumps(report, indent=2, allow_nan=False)+"\n")
    print(json.dumps(dict(passed=report["passed"], checks=len(checks), elapsed_seconds=report["elapsed_seconds"])))
    if not report["passed"]:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
