"""Small synthetic counterexamples and arithmetic for the independent theory review.

These examples validate the stated boundary cases, not the actual model or a
formal proof of all inputs. No private weights or market observations are read.
"""

from hashlib import sha256
import json
import math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent


def main():
    n = 8
    alpha = .05
    log_term = math.log(2 * 6561 * 12 / alpha)
    hoeffding = {'range': [-4, 4], 'policies': 6561, 'scenarios': 12,
                 'alpha': alpha, 'days': n, 'error_bound': 8 * math.sqrt(log_term / (2 * n)),
                 'threshold_for_error_below_one': 32 * log_term,
                 'smallest_integer_days_for_error_below_one': math.floor(32 * log_term) + 1}
    # Both layer limits pass but the global profile rejects this synthetic case.
    q_output, q_fixed = 1., 1.
    d_fixed = .001 ** 2
    output_displacement = .004
    remaining = .0025 ** 2 * (q_output + q_fixed) - d_fixed
    norm_case = {'synthetic': True, 'output_layer_relative': output_displacement,
                 'fixed_layer_relative': math.sqrt(d_fixed / q_fixed),
                 'global_relative': math.sqrt((d_fixed + output_displacement ** 2) / (q_output + q_fixed)),
                 'remaining_global_radius': math.sqrt(remaining),
                 'layer_limits_pass': True, 'global_limit_passes': False}
    assert output_displacement <= .005 and norm_case['fixed_layer_relative'] <= .005
    assert norm_case['global_relative'] > .0025 and math.sqrt(remaining) < .005
    # X=1, b=2, r=1. The constrained optimum is u*=1, f*=0.5.
    # u=.5 is the exact Lagrangian minimizer for mu=3, but not primal optimal.
    u, mu, radius = .5, 3., 1.
    residual = (u - 2) + mu * u
    gap = .5 * (u - 2) ** 2 - .5
    slack = .5 * mu * (radius ** 2 - u ** 2)
    gap_case = {'synthetic': True, 'residual': residual, 'primal_gap': gap,
                'bound_without_slack': residual ** 2 / (2 * mu),
                'correct_bound': residual ** 2 / (2 * mu) + slack}
    assert residual == 0 and gap > gap_case['bound_without_slack'] and gap <= gap_case['correct_bound']
    # A one-ULP-scale merge illustrates the meaning of the source center.
    base, factor_b, factor_a = 1., 1., 2. ** -25
    real_source = base + factor_b * factor_a
    rounded_source = float(np.float32(real_source))
    direct_a = (rounded_source - base) / factor_b
    corrected_a = factor_a + (rounded_source - real_source) / factor_b
    realization = {'synthetic': True, 'rounded_source': rounded_source,
                   'uncorrected_real_target_error': base + factor_b * factor_a - rounded_source,
                   'corrected_real_target_error': base + factor_b * corrected_a - rounded_source,
                   'corrected_equals_direct_target_formula': corrected_a == direct_a}
    assert realization['uncorrected_real_target_error'] > 0
    assert realization['corrected_real_target_error'] == 0 and corrected_a == direct_a
    # Protection and target equations on an exactly representable toy subspace.
    kp = np.eye(4)[:, :1]
    kt = np.eye(4)[:, 1:3]
    target = np.array([[1., 2.], [0., 1.]])
    projection = np.eye(4) - kp @ np.linalg.pinv(kp)
    projected = projection @ kt
    delta = target @ np.linalg.pinv(projected) @ projection
    protected = {'synthetic': True,
                 'protected_residual': float(np.linalg.norm(delta @ kp)),
                 'target_residual': float(np.linalg.norm(delta @ kt - target)),
                 'minimum_solution_frobenius_squared': float(np.sum(delta * delta))}
    assert protected['protected_residual'] == protected['target_residual'] == 0
    # Rank <=2 is insufficient if B is fixed and the desired column space moves.
    b_fixed = np.eye(3)[:, :2]
    old = np.diag([1., 1., 0.])
    wanted = np.diag([0., 1., 1.])
    change = wanted - old
    fixed_b = {'synthetic': True, 'wanted_rank': int(np.linalg.matrix_rank(wanted)),
               'increment_rank': int(np.linalg.matrix_rank(change)),
               'fixed_b_column_space_residual': float(np.linalg.norm(b_fixed @ np.linalg.pinv(b_fixed) @ change - change))}
    assert fixed_b['wanted_rank'] == fixed_b['increment_rank'] == 2 and fixed_b['fixed_b_column_space_residual'] > 0
    result = {'schema': 'hepta.wsp21.theory-review-checks.v1', 'passed': True,
              'scope': 'Synthetic arithmetic and counterexamples only; not actual profile admission or model quality.',
              'hoeffding': hoeffding, 'global_intersection_counterexample': norm_case,
              'interior_gap_slack_counterexample': gap_case,
              'rounded_source_realization_counterexample': realization,
              'protection_example': protected, 'fixed_b_rank_counterexample': fixed_b,
              'script_sha256': sha256(Path(__file__).read_bytes()).hexdigest()}
    (ROOT / 'math_checks.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
