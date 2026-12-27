"""Focused independent numerical checks; synthetic arrays, no model/data access."""
from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import sys
import time

import numpy as np

EXPECTED_SOURCE_SHA256 = '2758886e1d1c403178b28127e491dbb2a21af4ca944b102ac50b6e7941f9a2dd'


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check_candidate(candidate, expected, atol=2e-11):
    assert candidate.accepted and candidate.delta is not None
    assert candidate.delta.dtype == np.float64 and not candidate.delta.flags.writeable
    np.testing.assert_allclose(candidate.delta, expected, atol=atol, rtol=2e-11)
    return float(np.max(np.abs(candidate.delta - expected)))


def objective(delta, keys, residual, ridge):
    return float(.5 * np.sum((delta @ keys - residual) ** 2) + .5 * ridge * np.sum(delta ** 2))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--candidate-source', default=str(Path(__file__).resolve().parents[1] / 'anchored_edit_candidate'))
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    source = Path(args.candidate_source) / 'anchored_edit.py'
    assert sha(source) == EXPECTED_SOURCE_SHA256
    output = Path(args.output)
    if output.exists():
        raise FileExistsError('Preserve the existing review receipt')
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(source.parent))
    from anchored_edit import Tolerances, hard_edit, ridge_edit

    started = time.perf_counter()
    cases = []
    rng = np.random.default_rng(498780629)
    h0 = rng.normal(size=(7, 2))
    h0[:, 1] *= 7.
    q = np.linalg.qr(h0, mode='complete')[0]
    complement = q[:, 2:]
    h1 = rng.normal(size=(7, 3))
    feasible_delta = rng.normal(size=(3, 5)) @ complement.T
    residual = feasible_delta @ h1
    stacked = np.vstack((h0.T, h1.T))
    rhs = np.vstack((np.zeros((2, 3)), residual.T))
    oracle_t, unused, rank, unused_s = np.linalg.lstsq(stacked, rhs, rcond=None)
    assert rank == 5
    hard = hard_edit(h0, h1, residual)
    err = check_candidate(hard, oracle_t.T)
    stack_null = np.linalg.qr(stacked.T, mode='complete')[0][:, rank:]
    perturb = np.arange(6, dtype=np.float64).reshape(3, 2) / 10. @ stack_null.T
    np.testing.assert_allclose(perturb @ h0, 0., atol=3e-14)
    np.testing.assert_allclose(perturb @ h1, 0., atol=3e-14)
    gap = float(np.sum((hard.delta + perturb) ** 2) - np.sum(hard.delta ** 2))
    expected_gap = float(np.sum(perturb ** 2))
    np.testing.assert_allclose(gap, expected_gap, atol=3e-13, rtol=3e-13)
    cases.append(dict(name='rotated_multioutput_hard_stacked_system_oracle', passed=True,
                      oracle='One stacked constraint least-squares solve, not the candidate projected pseudoinverse',
                      stacked_rank=int(rank), maximum_delta_error=err,
                      feasible_null_perturbation_squared_norm_gap=gap, expected_gap=expected_gap,
                      diagnostics=hard.diagnostics))

    h1_ridge = rng.normal(size=(7, 5))
    residual_ridge = rng.normal(size=(3, 5))
    lam = .7
    hessian = h1_ridge @ h1_ridge.T + lam * np.eye(7)
    kkt = np.block([[hessian, h0], [h0.T, np.zeros((2, 2))]])
    kkt_rhs = np.vstack((h1_ridge @ residual_ridge.T, np.zeros((2, 3))))
    kkt_solution = np.linalg.solve(kkt, kkt_rhs)
    soft = ridge_edit(h0, h1_ridge, residual_ridge, lam)
    err = check_candidate(soft, kkt_solution[:7].T)
    grad = (soft.delta @ h1_ridge - residual_ridge) @ h1_ridge.T + lam * soft.delta
    projected_grad = grad @ complement
    np.testing.assert_allclose(projected_grad, 0., atol=2e-12)
    measured_objective = objective(soft.delta, h1_ridge, residual_ridge, lam)
    np.testing.assert_allclose(measured_objective, soft.diagnostics['objective']['total'], atol=2e-13)
    cases.append(dict(name='ridge_dense_saddle_point_oracle', passed=True,
                      oracle='Direct 9x9 constrained KKT solve; no projected-feature SVD in this oracle',
                      maximum_delta_error=err,
                      projected_gradient_frobenius=float(np.linalg.norm(projected_grad)),
                      measured_objective=measured_objective, diagnostics=soft.diagnostics))

    augmented = ridge_edit(np.array([[1.], [1.]]), np.array([[2.], [1.]]),
                           np.array([[3.]]), 2., bias_mode='last_row_one')
    # Old-anchor preservation forces [a,-a]; 0.5*(a-3)^2 + 2*a^2 has a=3/5.
    err = check_candidate(augmented, np.array([[.6, -.6]]))
    np.testing.assert_allclose(augmented.diagnostics['objective']['total'], 3.6, atol=3e-14)
    assert augmented.diagnostics['bias_penalized'] is True
    cases.append(dict(name='ridge_augmented_bias_is_penalized', passed=True,
                      closed_form_delta=[[.6, -.6]], maximum_delta_error=err,
                      closed_form_objective=3.6, diagnostics=augmented.diagnostics))

    near_old = np.diag([1., 1e-14])
    key = np.array([[0.], [1.]])
    target = np.ones((1, 1))
    numerical = hard_edit(near_old, key, target, tolerances=Tolerances(rank_rtol=1e-12))
    check_candidate(numerical, np.array([[0., 1.]]))
    assert numerical.diagnostics['old_anchor_rank']['rank'] == 1
    assert numerical.diagnostics['actual_anchor_change']['frobenius'] == 1e-14
    strict = hard_edit(near_old, key, target, tolerances=Tolerances(rank_rtol=1e-12, anchor_atol=1e-16))
    assert not strict.accepted and strict.delta is None
    assert strict.diagnostics['status'] == 'rejected_original_anchor_preservation'
    cases.append(dict(name='numerical_feasibility_is_not_symbolic_exact_feasibility', passed=True,
                      exact_algebra='H0 has two nonzero diagonal entries, so exact preservation would force zero delta.',
                      interpretation='The declared rank drops 1e-14; loose anchor tolerance accepts the explicitly reported 1e-14 change. Tight original-anchor tolerance rejects without exposing a delta.',
                      loose=numerical.diagnostics, strict=strict.diagnostics))

    collinear = np.array([[1.], [2.], [-3.]])
    unstable = ridge_edit(collinear, 3. * collinear, np.ones((1, 1)), 1e-60)
    # Exact constrained optimum is zero. Platform arithmetic may either produce
    # that tiny solution or reject cancellation amplification; a large accepted
    # edit is not treated as a successful exact-optimum check.
    if unstable.accepted:
        assert np.linalg.norm(unstable.delta) <= 1e-10
        outcome = 'accepted_near_exact_zero_optimum'
    else:
        assert unstable.delta is None
        assert unstable.diagnostics['status'] in (
            'rejected_original_anchor_preservation', 'rejected_projected_stationarity', 'rejected_numerical_failure')
        outcome = unstable.diagnostics['status']
    cases.append(dict(name='ridge_cancellation_amplification_fails_closed', passed=True,
                      exact_algebra='H1=3H0 and delta H0=0 imply delta H1=0; positive ridge uniquely prefers delta=0.',
                      ridge=1e-60, observed_outcome=outcome, diagnostics=unstable.diagnostics))

    assert sha(source) == EXPECTED_SOURCE_SHA256
    report = dict(schema='hepta.hcsn.anchored-edit-independent-numerical-review.v1',
                  candidate_source_sha256=EXPECTED_SOURCE_SHA256,
                  review_source_sha256=sha(__file__), passed=True, focused_cases=cases,
                  runtime=dict(python=sys.version.split()[0], numpy=np.__version__, device='cpu', dtype='float64'),
                  elapsed_seconds=time.perf_counter() - started,
                  findings=['No blocking formula, shape, bias or original-anchor acceptance defect found in the checked source.',
                            'Hard feasibility is a declared numerical-rank/tolerance statement; it does not certify symbolic feasibility for the original full-rank matrices.',
                            'Ridge keeps all projected new singular values; very small positive ridge can amplify projector roundoff and be rejected by the original-anchor gate.',
                            'Projected first-order residual with a fixed tolerance is not a uniform parameter-error guarantee as ridge approaches zero.'],
                  scope='Focused independent synthetic numerical review, not another execution of the author qualification or real-model training.',
                  candidate_or_frozen_sources_modified=False, real_weights_or_records_read=False,
                  TEST_or_future_metrics_read=False, GPU_used=False,
                  retention_outside_finite_anchors_or_general_quality_established=False)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open('x') as f:
        f.write(json.dumps(report, indent=2, allow_nan=False) + '\n')
    print(json.dumps(dict(passed=True, receipt=str(output), sha256=sha(output),
                          source_sha256=EXPECTED_SOURCE_SHA256, focused_cases=len(cases))))


if __name__ == '__main__':
    main()
