"""Exact scalar/matrix certificates on saved binary64 words; no neural execution."""
from fractions import Fraction as F
import math


MAX_BITS = 65536
COUNTS = {}


def count(name, amount=1):
    COUNTS[name] = COUNTS.get(name, 0) + amount


def checked(value):
    if type(value) is not F:
        raise TypeError('exact Fraction required')
    bits = max(abs(value.numerator).bit_length(), value.denominator.bit_length())
    COUNTS['maximum_completed_fraction_bits'] = max(COUNTS.get('maximum_completed_fraction_bits', 0), bits)
    if bits > MAX_BITS:
        raise ValueError('frozen fraction bound exceeded')
    return value


def f64_matrix(value, rows, columns):
    if type(value) is not list or len(value) != rows:
        raise ValueError('matrix row count')
    result = []
    for row in value:
        if type(row) is not list or len(row) != columns:
            raise ValueError('matrix column count')
        out = []
        for number in row:
            if type(number) not in (float, int) or not math.isfinite(float(number)):
                raise ValueError('finite binary64 word required')
            out.append(checked(F(float(number))))
        result.append(out)
    return result


def lower_bound_factor(matrix, lower, checkpoint=None):
    """Certify matrix > lower*I by exact unit-lower LDL; do not choose lower."""
    n = len(matrix)
    if not 1 <= n <= 48 or any(len(row) != n for row in matrix):
        raise ValueError('frozen factor dimension')
    if lower <= 0 or any(matrix[i][j] != matrix[j][i] for i in range(n) for j in range(n)):
        raise ValueError('strict positive lower and exact symmetry required')
    count('factorizations_started')
    L = [[F(int(i == j)) for j in range(n)] for i in range(n)]
    pivots = []
    for j in range(n):
        pivot = checked(matrix[j][j] - lower)
        for k in range(j):
            pivot = checked(pivot - checked(checked(L[j][k] * L[j][k]) * pivots[k]))
            count('LDL_summation_terms')
        if pivot <= 0:
            raise ValueError('fixed lower-bound certificate failed; no substitute lower is permitted')
        pivots.append(pivot)
        for i in range(j + 1, n):
            numerator = matrix[i][j]
            for k in range(j):
                numerator = checked(numerator - checked(checked(L[i][k] * L[j][k]) * pivots[k]))
                count('LDL_summation_terms')
            L[i][j] = checked(numerator / pivot)
        count('LDL_pivots_completed')
        if checkpoint is not None:
            checkpoint(j + 1)
    count('factorizations_completed')
    return L, pivots


def verify_factor(matrix, lower, L, pivots):
    """Reconstruct each lower-triangle entry independently from the certificate."""
    n = len(matrix)
    for i in range(n):
        for j in range(i + 1):
            value = F(0)
            for k in range(j + 1):
                value = checked(value + checked(checked(L[i][k] * pivots[k]) * L[j][k]))
                count('factor_reconstruction_terms')
            if value != matrix[i][j] - (lower if i == j else 0):
                raise ValueError('factor reconstruction failed')
    if any(x <= 0 for x in pivots):
        raise ValueError('nonpositive factor pivot')
    count('factor_reconstructions_completed')


def energies(delta, matrix):
    n = len(matrix)
    if len(delta) != 4 or any(len(row) != n for row in delta):
        raise ValueError('four-row head required')
    rows = []
    for row in delta:
        value = F(0)
        for i in range(n):
            for j in range(n):
                value = checked(value + checked(checked(row[i] * matrix[i][j]) * row[j]))
                count('energy_summation_terms')
        if value < 0:
            raise ValueError('negative exact energy after positive certificate')
        rows.append(value)
    count('head_energy_records_completed')
    return rows


def sqrt_ceil(value, bits=80):
    if value < 0 or bits != 80:
        raise ValueError('frozen nonnegative Q80 root required')
    target = value.numerator << (2 * bits)
    root = math.isqrt(target // value.denominator)
    if root * root * value.denominator < target:
        root += 1
    upper = checked(F(root, 1 << bits))
    if upper * upper < value or (root and F(root - 1, 1 << bits) ** 2 >= value):
        raise AssertionError('exact root enclosure')
    count('square_root_enclosures_completed')
    return upper


def full_box_certificate(row_energies, lower, dimension):
    if len(row_energies) != 4 or lower <= 0 or dimension != 48:
        raise ValueError('frozen complete-head bound domain')
    leverage = checked(F(dimension) / lower)
    score_energy = max(*row_energies[:3], checked(row_energies[3] / 4))
    score_sq = checked(score_energy * leverage)
    total_sq = checked(sum(row_energies, F(0)) * leverage)
    return {'exact_row_energies': row_energies,
            'exact_total_energy': checked(sum(row_energies, F(0))),
            'uniform_tanh_box_leverage_upper': leverage,
            'uniform_logit_joint_error_squared_upper': total_sq,
            'uniform_legal_score_error_squared_upper': score_sq,
            'uniform_legal_score_error_upper_Q80': sqrt_ceil(score_sq),
            'uniform_belief_error_squared_upper': checked(row_energies[3] * leverage / 16),
            'actual_per_state_leverage_available': False,
            'actual_per_state_margin_certificate_available': False,
            'floating_dot_or_exp_error_certificate_available': False,
            'policy_quality_or_adoption_proved': False}


def risk(distribution):
    if sum(distribution.values(), F(0)) != 1 or any(p <= 0 for p in distribution.values()):
        raise ValueError('synthetic finite unit probability required')
    remaining, value = F(1, 20), F(0)
    for reward, probability in sorted(distribution.items()):
        take = min(probability, remaining)
        value += -reward * take
        remaining -= take
        if not remaining:
            break
    if remaining:
        raise ValueError('incomplete synthetic tail')
    count('synthetic_tail_queries')
    return 20 * value


def exact_json(value):
    if type(value) is F:
        return {'signed_numerator_hex': format(value.numerator, 'x'),
                'denominator_hex': format(value.denominator, 'x')}
    if isinstance(value, dict):
        return {key: exact_json(item) for key, item in value.items()}
    if isinstance(value, list):
        return [exact_json(item) for item in value]
    return value


def public_json(value):
    if type(value) is F:
        try:
            display = float(value)
        except OverflowError:
            display = None
        if display is not None and not math.isfinite(display):
            display = None
        return {'display': display, 'display_is_not_an_outward_bound': True,
                'signed_numerator_hex': format(value.numerator, 'x'),
                'denominator_hex': format(value.denominator, 'x'),
                'numerator_bits': abs(value.numerator).bit_length(),
                'denominator_bits': value.denominator.bit_length()}
    if isinstance(value, dict):
        return {key: public_json(item) for key, item in value.items()}
    if isinstance(value, list):
        return [public_json(item) for item in value]
    return value
