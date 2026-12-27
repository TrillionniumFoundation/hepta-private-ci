"""Once-only rational evaluation of a new-profile domain, not a model run."""
from fractions import Fraction as F
from pathlib import Path
import hashlib
import json


ROOT = Path(__file__).resolve().parents[1]
RESULT = ROOT.parent / 'hepta-private-ci/experiments/multimodal_output_portfolio/four_modal_training_20261227/recovery_actual_v2r2/RESULT.original.json'
RESULT_SHA = '1087489704c9458949bfd828160d1c575c705ce95582bd3bec87ab4aa653604a'


def exact(value):
    return F(int(value['numerator']), int(value['denominator']))


def project(value):
    if type(value) is F:
        return {'numerator': str(value.numerator), 'denominator': str(value.denominator)}
    if isinstance(value, (tuple, list)):
        return [project(x) for x in value]
    if type(value) is dict:
        return {key: project(item) for key, item in value.items()}
    if value is None or type(value) in (str, int, bool):
        return value
    raise TypeError(type(value).__name__)


def main():
    out = ROOT / 'actual_v1'
    out.mkdir(exist_ok=False)
    raw = RESULT.read_bytes()
    identity = hashlib.sha256(raw).hexdigest()
    if identity != RESULT_SHA:
        raise ValueError('Original B2 result identity changed')
    study = json.loads(raw)['study']
    policy = study['fee_policy']
    p, r, e, extra = F(1, 2000), exact(policy['refine']), exact(policy['emit']), exact(policy['extra'])
    rho, lam, b, k, amplitude = F(1, 20), F(20, 21), F(2, 5), F(49, 60), F(1, 4)
    # Exact real interpretation of the declared binary64 word bfd999999999999a.
    # This is a separate mathematical boundary, not a native-profile execution.
    binary64_radius = F(3602879701896397, 9007199254740992)
    limit = (1 - lam) * b
    score_margin = k - 2 * amplitude * (1 + b)
    constant_cost = r + 12 * p + F(1, 1024) + extra
    scaled_cap = (limit - constant_cost) * (1 << 24)
    visible_cap = scaled_cap.numerator // scaled_cap.denominator
    rows = []
    for index, row in enumerate(study['fee_records']):
        visible = row['visible_count']
        if type(visible) is not int or visible < 0:
            raise ValueError('Original integer visible_count')
        common = F(1, 1024) + F(visible, 1 << 24) + extra
        c = r + 12 * p + common
        stop_cost = e + 11 * p + common
        terminal_cost = e + p
        rows.append({'row': index, 'visible_count': visible,
            'continuation_post_cost': c, 'stop_negative_bound': stop_cost,
            'terminal_negative_bound': terminal_cost,
            'new_box_fee_margin': limit - c,
            'old_box_uniform_fee_gate': c <= F(1, 60),
            'new_box_uniform_fee_gate': c <= limit,
            'Stop_terminal_fee_lower_bounds_fit_assuming_gross_in_0_1':
                max(stop_cost, terminal_cost) <= b,
            'Stop_terminal_full_value_domain_verified': False,
            'binary64_boundary_fee_margin': (1 - lam) * binary64_radius - c,
            'radius_fixed_point_bound': c / (1 - lam),
            'reference_fees_match_saved':
                exact(row['fees']['dynamic_root']) + exact(row['fees']['critic'])
                + exact(row['fees']['current'][0]) == c})
    result = {'schema': 'ndu.b2.new-profile-rational-domain.v2',
        'original_result_sha256': identity, 'original_fee_policy_identity': policy['identity'],
        'new_declared_real_box': (-b, F(1)), 'rho_lower': rho,
        'uniform_sensitivity': lam, 'raw_law_lower_K': k,
        'uniform_A_upper': amplitude, 'strict_score_margin': score_margin,
        'continuation_cost_limit': limit, 'visible_count_integer_cap': visible_cap,
        'binary64_boundary_reference': {
            'declared_lower_word': 'bfd999999999999a',
            'exact_real_box': (-binary64_radius, F(1)),
            'radius_minus_nominal': binary64_radius - b,
            'strict_score_margin': k - 2 * amplitude * (1 + binary64_radius),
            'continuation_cost_limit': (1 - lam) * binary64_radius,
            'actual_native_admission_implemented': False},
        'cost_at_cap': constant_cost + F(visible_cap, 1 << 24),
        'cost_at_cap_plus_one': constant_cost + F(visible_cap + 1, 1 << 24),
        'cap_passes_and_next_integer_fails': constant_cost + F(visible_cap, 1 << 24)
            <= limit < constant_cost + F(visible_cap + 1, 1 << 24),
        'rows': rows, 'prices_changed': False, 'old_profile_modified': False,
        'new_profile_implemented_or_executed': False,
        'raw_mass_or_machine_error_allowance_included': False,
        'raw_or_machine_upward_allowance_and_Stop_headroom_verified': False,
        'future_node_law_and_coefficient_checks_still_required': True,
        'new_models_native_or_target_releases': 0}
    encoded = (json.dumps(project(result), ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()
    with (out / 'RESULT.json').open('xb') as file:
        file.write(encoded)
    valid = (score_margin == F(7, 60) and limit == F(2, 105)
        and result['cap_passes_and_next_integer_fails']
        and k - 2 * amplitude * (1 + binary64_radius) > 0
        and all(row['new_box_uniform_fee_gate']
                and row['Stop_terminal_fee_lower_bounds_fit_assuming_gross_in_0_1']
                and row['binary64_boundary_fee_margin'] >= 0
                and row['reference_fees_match_saved'] for row in rows))
    with (out / 'STATUS.json').open('x') as file:
        json.dump({'fixed_rational_conditions_passed': valid,
                   'not_a_production_or_future_state_qualification': True}, file, sort_keys=True)
        file.write('\n')
    if not valid:
        raise ValueError('Fixed rational conditions did not hold; retained result is original')
    print(json.dumps({'fixed_rational_conditions_passed': valid,
                      'visible_count_integer_cap': visible_cap,
                      'new_profile_implemented_or_executed': False}, sort_keys=True))


if __name__ == '__main__':
    main()
