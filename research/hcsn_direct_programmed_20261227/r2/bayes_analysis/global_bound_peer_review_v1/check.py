"""Independent exact certificate check; never imports or edits global_bound.py."""

from fractions import Fraction
import hashlib
import json
from pathlib import Path
import numpy as np


def require(condition, description):
    if not condition:
        raise ValueError(description)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    root = Path(__file__).resolve().parents[5]
    destination = Path(__file__).resolve().parent
    bundle = root / 'research/hcsn_direct_programmed_20261227/r2/dynamics/hia_bayes/bundle_v1'
    weights_path = root / 'research/hcsn_direct_programmed_20261227/r2/dynamics/qualification_v1/model_base/state_weights.npz'
    proof_path = root / 'tools/hcsn/direct_programmed_stem_20261227/r2/bayes_analysis/global_bound.py'
    report_path = destination / 'reviewed_report.json'
    report = json.loads(report_path.read_text())
    require(sha(proof_path) == report['proof_program_sha256'], 'reviewed program identity')
    profile = json.loads((bundle / 'profile.json').read_text())
    require(sha(weights_path) == report['state_weights_sha256'] == profile['source_state_weights_sha256'], 'weight identity')
    require(sha(bundle / 'profile.json') == report['profile_sha256'], 'profile identity')
    require(sha(bundle / 'source_bounds.json') == report['source_bounds_sha256'], 'local bound identity')
    with np.load(weights_path, allow_pickle=False) as archive:
        values = archive['event_weights'].copy()
    require(values.shape == (2, 2, 2, 2) and values.dtype == np.dtype('float64'), 'four FP64 matrices')
    matrices = [[Fraction.from_float(float(x)) for x in event.flat]
                for action in values for event in action]
    require(all(x > 0 for matrix in matrices for x in matrix), 'strict positivity')
    scale = profile['scale']
    require(type(scale) is int and scale == 1 << 24, 'fixed quantization scale')
    quantized = [x for action in profile['event_weights_q24'] for event in action for row in event for x in row]
    require(len(quantized) == 16 and all(type(x) is int and 0 <= x <= scale for x in quantized), 'quantized weights')

    def fraction(name):
        value = report[name]
        result = Fraction(int(value['numerator']), int(value['denominator']))
        require(float(result) == value['display'], name + ' display')
        return result

    eta = min(a + b for m in matrices for a, b in (m[:2], m[2:]))
    coefficient_error = max(abs(Fraction(q, scale) - real)
                            for q, real in zip(quantized, [x for m in matrices for x in m]))
    joint_error = coefficient_error + Fraction(1, 2 * scale)
    require(eta > 2 * joint_error, 'strictly positive perturbed denominator')
    epsilon = joint_error / (eta - 2 * joint_error) + Fraction(1, 2 * scale)
    require(epsilon == fraction('single_step_epsilon'), 'one-step bound')

    # Check the stated dyadic certificates by exact squared inequalities.
    # No square-root approximation or the original binary search is used here.
    rhos = []
    contraction_checks = []
    grid = 1 << 40
    for matrix, stated in zip(matrices, report['contraction_upper_bounds']):
        a, b, c, d = matrix
        large, small = max(a * d, b * c), min(a * d, b * c)
        rho = Fraction(int(stated['numerator']), int(stated['denominator']))
        require(0 <= rho < 1 and (rho * grid).denominator == 1, 'dyadic contraction grid')
        slack = small * (1 + rho) ** 2 - large * (1 - rho) ** 2
        require(slack >= 0, 'contraction upper certificate')
        previous = rho - Fraction(1, grid)
        require(rho == 0 or large * (1 - previous) ** 2 > small * (1 + previous) ** 2,
                'least dyadic upper certificate')
        rhos.append(rho)
        contraction_checks.append(dict(upper=float(rho), exact_squared_certificate=True, least_grid_upper=True))
    require(len(rhos) == 4 and max(rhos) == fraction('contraction_upper'), 'uniform contraction')
    rho = max(rhos)

    endpoint_outputs = [b / (a + b) for m in matrices for a, b in (m[:2], m[2:])]
    lower, upper = min(endpoint_outputs), max(endpoint_outputs)
    left, right = lower - epsilon, upper + epsilon
    require(0 < left <= right < 1, 'post-update strict interior including rounded states')
    def listed(name):
        return [Fraction(int(x['numerator']), int(x['denominator'])) for x in report[name]]
    require(listed('ideal_output_interval') == [lower, upper], 'ideal endpoint image')
    require(listed('quantized_output_interval') == [left, right], 'rounded endpoint image')
    minimum_product = min(left * (1 - left), right * (1 - right))
    require(minimum_product == fraction('logit_derivative_denominator_lower'), 'logit derivative interval')
    delta = epsilon / minimum_product
    require(delta == fraction('additive_logit_error'), 'local logit discrepancy')
    uniform = delta / (4 * (1 - rho))
    require(uniform == fraction('uniform_probability_error_shared_q24_initial'), 'shared-initial uniform bound')

    lipschitz = max(abs(a * d - b * c) / min(a + b, c + d) ** 2 for a, b, c, d in matrices)
    require(lipschitz == fraction('initial_probability_lipschitz'), 'first-step ordinary derivative bound')
    first_error = (epsilon + lipschitz / (2 * scale)) / minimum_product
    nearest = max(first_error, delta / (1 - rho)) / 4
    require(nearest == fraction('uniform_probability_error_nearest_q24_initial'), 'rounded-initial uniform bound')
    require(nearest >= Fraction(1, 2 * scale), 'also covers nearest-rounding discrepancy at t=0')

    result = dict(schema='hcsn.bayes.global-bound-independent-review.v1', passed=True,
        report_sha256=sha(report_path), report_program_sha256=report['proof_program_sha256'],
        current_program_sha256=sha(proof_path), checker_sha256=sha(Path(__file__)),
        state_weights_sha256=sha(weights_path), contraction_checks=contraction_checks,
        eta=float(eta), joint_error=float(joint_error), epsilon=float(epsilon),
        ideal_interval=[float(lower), float(upper)], rounded_interval=[float(left), float(right)],
        rho=float(rho), additive_logit_error=float(delta), first_step_nearest_logit_bound=float(first_error),
        shared_initial_uniform_probability_bound=float(uniform), nearest_initial_uniform_probability_bound=float(nearest),
        endpoint_initials_handled_by_first_step=True,
        same_realized_sequence_required=True, fixed_positive_matrices_required=True,
        source_semantics_only=True, installed_safe_core_refinement=False)
    (destination / 'REVIEW.json').write_text(json.dumps(result, indent=2) + '\n')
    (destination / 'reviewed_report.json').write_bytes(report_path.read_bytes())
    (destination / 'reviewed_program.py.txt').write_bytes(proof_path.read_bytes())
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
