"""Independent finite numerical controls for the policy/NDU transport proofs."""
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path
import platform
import time
import numpy as np


def softmax(z):
    a = np.exp(z - np.max(z, axis=-1, keepdims=True))
    return a / a.sum(axis=-1, keepdims=True)


def main():
    started = time.perf_counter()
    rng = np.random.default_rng(20261230)
    checks, details = [], {}

    def check(name, condition, **values):
        checks.append({'name': name, 'passed': bool(condition), **values})
        if not condition:
            raise AssertionError(name)

    worst = 0.
    for width in (2, 7, 16):
        for magnitude in (1e-8, .01, 1., 20.):
            z = rng.normal(size=(100, width)) * 3
            delta = rng.normal(size=(100, width)) * magnitude
            p, q = softmax(z), softmax(z + delta)
            tv = .5 * np.abs(p - q).sum(axis=-1)
            oscillation = np.ptp(delta, axis=-1)
            upper = np.tanh(oscillation / 4)
            violation = float(np.max(tv - upper))
            worst = max(worst, violation)
            check(f'grouped_softmax_{width}_{magnitude}', violation <= 1e-13,
                  groups=100, maximum_violation=violation)
            check(f'linear_envelope_{width}_{magnitude}',
                  bool(np.all(upper <= np.minimum(1, oscillation / 4) + 1e-14)))
    details['random_softmax'] = {'groups': 1200, 'maximum_violation': worst}
    for s in (0., 1e-8, .001, .1, 1., 10., 100.):
        p, q = softmax(np.array([s / 2, 0.])), softmax(np.array([s / 2, s]))
        tv, upper = .5 * np.abs(p - q).sum(), math.tanh(s / 4)
        check(f'sharp_two_action_{s}', abs(tv - upper) <= 3e-16,
              actual=float(tv), upper=upper)

    z, delta = rng.normal(size=7), rng.normal(size=7)
    error = rng.uniform(0, .1, 7)
    actual = delta + rng.uniform(-1, 1, 7) * error
    enclosed = float(np.max(delta + error) - np.min(delta - error))
    check('signed_interval_oscillation', np.ptp(actual) <= enclosed)
    check('common_shift_invariance',
          np.max(np.abs(softmax(z + delta) - softmax(z + delta + 17))) <= 1e-15)
    p, q = softmax(z), softmax(z + delta)
    kernel = rng.dirichlet(np.ones(11), size=7)
    action_tv = float(.5 * np.abs(p - q).sum())
    successor_tv = float(.5 * np.abs(p @ kernel - q @ kernel).sum())
    check('common_kernel_TV_contraction', successor_tv <= action_tv + 1e-14,
          action_tv=action_tv, successor_tv=successor_tv)

    m, beta, rho, lam, dt, rc = 1., .4, 1., .2, .25, .4
    contraction = 1 / (1 + dt * (rho - lam))
    coefficient = contraction * (m + beta * m * m / 2 + dt * rc)
    check('stable_cost_box', rc <= rho * m - lam * np.log(np.cosh(m)))

    def h(u):
        return (1 + rho * dt) * u + lam * dt * np.log(np.cosh(u))

    def backup(v, policy, k, costs):
        prob = np.einsum('sa,saj->sj', policy, k)
        mean = prob @ v
        var = prob @ (v * v) - mean * mean
        check('nonnegative_finite_law_variance', np.min(var) >= -1e-15)
        rhs = mean - beta * dt * (np.sqrt(1 + np.maximum(var, 0) / dt) - 1)
        rhs -= dt * np.sum(policy * costs, axis=1)
        lo, hi = np.full(len(v), -m), np.zeros(len(v))
        check('NDU_rhs_in_box', np.all(rhs >= h(lo) - 1e-14) and np.all(rhs <= h(hi) + 1e-14))
        for _ in range(64):
            mid = (lo + hi) / 2
            above = h(mid) >= rhs
            hi = np.where(above, mid, hi)
            lo = np.where(above, lo, mid)
        result = (lo + hi) / 2
        check('NDU_numerical_root_residual', np.max(np.abs(h(result) - rhs)) <= 1e-14)
        return result

    horizon, states, actions = 5, 4, 3
    kernels = rng.dirichlet(np.ones(states), size=(horizon, states, actions))
    costs = rng.uniform(0, rc, (horizon, states, actions))
    logits = rng.normal(size=(horizon, states, actions))
    changes = rng.normal(size=logits.shape) * .4
    p, q = softmax(logits), softmax(logits + changes)
    tau = np.max(np.tanh(np.ptp(changes, axis=-1) / 4), axis=-1)
    vp = rng.uniform(-m, 0, states)
    vq = vp.copy()
    upper, stage_records = 0., []
    for k in reversed(range(horizon)):
        same_p = backup(vq, p[k], kernels[k], costs[k])
        same_q = backup(vq, q[k], kernels[k], costs[k])
        one = float(np.max(np.abs(same_p - same_q)))
        check(f'policy_one_step_{k}', one <= coefficient * tau[k] + 1e-13)
        vp = backup(vp, p[k], kernels[k], costs[k])
        vq = same_q
        upper = contraction * upper + coefficient * tau[k]
        actual_error = float(np.max(np.abs(vp - vq)))
        check(f'finite_NDU_policy_propagation_{k}', actual_error <= upper + 1e-12)
        stage_records.append({'stage': k, 'measured_value_change': actual_error,
                              'conditional_upper': float(upper), 'tau': float(tau[k])})
    details['finite_NDU'] = {'states': states, 'actions': actions, 'horizon': horizon,
                             'contraction': contraction, 'coefficient': coefficient,
                             'all_state_action_combinations_enumerated': True,
                             'stages_reverse_order': stage_records}

    tiny = 1e-8
    before, after = np.array([0., -tiny]), np.array([0., tiny])
    check('argmax_small_change_can_switch', np.argmax(before) != np.argmax(after))
    check('softmax_is_not_argmax_TV', .5 * np.abs(softmax(before) - softmax(after)).sum() < 1e-7)
    mix = np.array([.5, .5]); future = np.array([-.2, -.2]); fees = np.array([0., .8])
    inside = future - fees
    mean = float(mix @ inside)
    var = float(mix @ (inside * inside) - mean * mean)
    risk_inside = mean - beta * dt * (math.sqrt(1 + var / dt) - 1)
    outside = float(mix @ future - mix @ fees)
    check('random_cost_placement_changes_operator', risk_inside < outside - .01,
          joint_outcome_risk=risk_inside, external_mean_cost=outside)
    result = {'schema': 'hepta.policy_ndu_bridge.checks.v1',
              'created_utc': datetime.now(timezone.utc).isoformat(),
              'source_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
              'python': platform.python_version(), 'numpy': np.__version__,
              'seed': 20261230, 'checks_total': len(checks), 'checks_passed': len(checks),
              'checks': checks, 'details': details,
              'production_or_private_inputs': False, 'main_source_only_code_executed': False,
              'interval_rounding_verified': False, 'population_model_calibrated': False,
              'elapsed_seconds': time.perf_counter() - started}
    target = Path(__file__).with_name('policy_ndu_bridge_checks_results.json')
    if target.exists():
        raise ValueError('Preserve existing execution record')
    target.write_text(json.dumps(result, indent=2, allow_nan=False) + '\n')
    print(json.dumps({'checks_passed': len(checks), 'final_NDU_value_change': actual_error,
                      'conditional_upper': float(upper), 'elapsed_seconds': result['elapsed_seconds']}))


if __name__ == '__main__':
    main()
