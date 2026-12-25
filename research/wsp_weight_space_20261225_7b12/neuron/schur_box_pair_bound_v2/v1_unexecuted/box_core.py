"""Exact L1 and signed-secant action-pair certificates; no model evaluation."""
from fractions import Fraction as F
import math


COUNTS = {}
MAX_BITS = 65536


def count(name, amount=1):
    COUNTS[name] = COUNTS.get(name, 0) + amount


def checked(value):
    if type(value) is not F:
        raise TypeError('Fraction required')
    bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
    COUNTS['maximum_completed_fraction_bits'] = max(COUNTS.get('maximum_completed_fraction_bits', 0), bits)
    if bits > MAX_BITS:
        raise ValueError('frozen scalar bit bound')
    return value


def norm1(vector):
    result = F(0)
    for value in vector:
        result = checked(result + abs(value))
        count('L1_absolute_summation_terms')
    count('L1_forms_completed')
    return result


def root_upper(value):
    if value < 0:
        raise ValueError('nonnegative squared bound required')
    target = value.numerator << 160
    q = math.isqrt(target // value.denominator)
    if q * q * value.denominator < target:
        q += 1
    result = checked(F(q, 1 << 80))
    if result * result < value or (q and F(q - 1, 1 << 80) ** 2 >= value):
        raise AssertionError('outward Q80 root')
    count('Q80_root_bounds_completed')
    return result


def certify(delta, row_upper, old_common):
    n = len(delta[0])
    if len(delta) != 4 or any(len(row) != n for row in delta) or not 1 <= n <= 48:
        raise ValueError('complete four-row head required')
    if len(row_upper) != 4 or any(x < 0 for x in row_upper) or old_common < 0:
        raise ValueError('nonnegative prior certificates required')
    count('complete_head_certificates_started')
    row_l1 = [norm1(row) for row in delta]
    v = [min(row_l1[j], row_upper[j], old_common) for j in range(3)]
    v4 = min(row_l1[3], row_upper[3])
    terminal = min(F(2), v4 / 2, old_common)
    scores = [F(0), *v, terminal, terminal]
    common = max(scores)
    pairs = {}
    linear_forms = {}

    def pair(a, b, bound, reason):
        if not 0 <= a < b < 6 or bound < 0 or bound > scores[a] + scores[b]:
            raise AssertionError('pair domain/triangle consistency')
        pairs[str(a) + ':' + str(b)] = {'a': a, 'b': b, 'bound': checked(bound), 'method': reason}

    for j in range(1, 4):
        pair(0, j, v[j - 1], 'unchanged STOP versus continuation')
    pair(0, 4, terminal, 'unchanged STOP versus negative terminal')
    pair(0, 5, terminal, 'unchanged STOP versus positive terminal')
    for i in range(3):
        for j in range(i + 1, 3):
            form = [checked(x - y) for x, y in zip(delta[i], delta[j])]
            norm = norm1(form)
            linear_forms['continuation_%d_%d' % (i + 1, j + 1)] = norm
            pair(i + 1, j + 1, min(norm, v[i] + v[j]), 'linear difference L1 intersected with row bounds')
    for j in range(3):
        for action, sign in [(4, -1), (5, 1)]:
            endpoint = [checked(x - sign * y / 2) for x, y in zip(delta[j], delta[3])]
            norm = norm1(endpoint)
            linear_forms['continuation_%d_terminal_%d' % (j + 1, action)] = norm
            secant = max(row_l1[j], norm)
            pair(j + 1, action, min(secant, v[j] + terminal), 'monotone sigmoid secant endpoints intersected with row bounds')
    pair(4, 5, min(v4, 2 * terminal), 'shared belief change with opposite terminal signs')
    if len(pairs) != 15 or common > old_common or any(row['bound'] > 2 * common for row in pairs.values()):
        raise AssertionError('complete frozen action-pair inventory')
    count('action_pair_certificates_completed', len(pairs))
    count('complete_head_certificates_completed')
    return {'row_L1': row_l1, 'reused_energy_row_upper_Q80': row_upper,
            'prior_common_score_upper_Q80': old_common,
            'refined_raw_belief_logit_upper': v4, 'per_action_score_upper': scores,
            'refined_common_score_upper': common, 'linear_endpoint_L1': linear_forms,
            'action_pairs': pairs,
            'all_pair_extrema_simultaneously_attainable_claim': False,
            'actual_tanh_reachability_or_state_margin_claim': False,
            'floating_implementation_error_or_NDU_adoption_claim': False}


def from_record(value):
    a = int(value['signed_numerator_hex'], 16)
    b = int(value['denominator_hex'], 16)
    result = F(a, b)
    if b <= 0 or result.numerator != a or result.denominator != b:
        raise ValueError('canonical exact scalar record required')
    return checked(result)


def f64_rows(value):
    if type(value) is not list or len(value) != 4 or any(type(row) is not list or len(row) != 48 for row in value):
        raise ValueError('actual 4x48 head words required')
    out = []
    for row in value:
        if any(type(x) not in (float, int) or not math.isfinite(float(x)) for x in row):
            raise ValueError('finite saved binary64 words')
        out.append([checked(F(float(x))) for x in row])
    return out


def record(value):
    if type(value) is F:
        try:
            display = float(value)
        except OverflowError:
            display = None
        if display is not None and not math.isfinite(display):
            display = None
        return {'signed_numerator_hex': format(value.numerator, 'x'),
                'denominator_hex': format(value.denominator, 'x'), 'display': display,
                'display_is_not_an_outward_bound': True}
    if isinstance(value, dict):
        return {key: record(item) for key, item in value.items()}
    if isinstance(value, list):
        return [record(item) for item in value]
    return value
