"""Fixed support1/support2 tests of authenticated stored B49 proxy words.

No optimizer, candidate, transcendental function, model evaluation or DP.
All binary64 values use exact integer units of 2**-1074. Squared norms use
2**-2148; this avoids repeated Fraction gcd work for the 49 terms per H row.
"""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import struct

MAX_BITS = 16384
MAX_ROWS = 19060
H_WIDTH = 49
SIGN_BIT = 1 << 63
MAG_MASK = SIGN_BIT - 1
ONE_WORD = 0x3FF0000000000000
TERMINAL = (0, 4, 5)


class Refused(ArithmeticError):
    """Incomplete bounded calculation; never a feasibility conclusion."""


def count(work, key, amount=1):
    work[key] = work.get(key, 0) + amount


def checked(value, work):
    bits = abs(value).bit_length()
    work['maximum_integer_bits'] = max(work.get('maximum_integer_bits', 0), bits)
    if bits > MAX_BITS:
        raise Refused('fixed exact integer bit cap')
    return value


def add(a, b, work):
    if max(abs(a).bit_length(), abs(b).bit_length()) + 1 > MAX_BITS:
        raise Refused('addition preallocation bit cap')
    answer = checked(a + b, work)
    count(work, 'exact_integer_additions')
    return answer


def mul(a, b, work):
    if abs(a).bit_length() + abs(b).bit_length() > MAX_BITS:
        raise Refused('product preallocation bit cap')
    answer = checked(a * b, work)
    count(work, 'exact_integer_products')
    return answer


def shift(a, amount, work):
    if amount < 0 or abs(a).bit_length() + amount > MAX_BITS:
        raise Refused('shift preallocation bit cap')
    answer = checked(a << amount, work)
    count(work, 'exact_integer_shifts')
    return answer


def parts(word):
    if type(word) is not int or not 0 <= word < 1 << 64:
        raise ValueError('one exact binary64 word required')
    exponent = (word >> 52) & 2047
    if exponent == 2047:
        raise ValueError('finite original binary64 word required')
    significand = word & ((1 << 52) - 1)
    if exponent:
        significand |= 1 << 52
    return significand, max(0, exponent - 1)


def units(word, work):
    significand, amount = parts(word)
    answer = shift(significand, amount, work)
    count(work, 'binary64_word_decodes')
    return -answer if word & SIGN_BIT else answer


def squared_units(words, work, hidden=False):
    answer = 0
    for word in words:
        if hidden and (word & MAG_MASK) > ONE_WORD:
            raise ValueError('original H components must lie in [-1,1]')
        significand, amount = parts(word)
        term = shift(mul(significand, significand, work), 2 * amount, work)
        answer = add(answer, term, work)
        count(work, 'exact_square_terms')
    return answer


def ratio(numerator, denominator=1):
    if denominator <= 0:
        raise ValueError('positive exact denominator')
    value = Fraction(numerator, denominator)
    return {'numerator_hex': format(value.numerator, 'x'),
            'denominator_hex': format(value.denominator, 'x')}


@dataclass(frozen=True)
class Row:
    index: int
    ordinal: int
    node: int
    kind: str
    sign: int
    hidden: bytes
    rhs_word: int


@dataclass(frozen=True)
class SemanticLabel:
    ordinal: int
    node: int
    world_index: int
    hidden: bytes
    old_action: int
    masks: tuple
    reward5_word: int


def row_record(row):
    return {'row_index': row.index, 'ordinal': row.ordinal, 'node': row.node,
            'kind': row.kind, 'sign': row.sign,
            'hidden_sha256': hashlib.sha256(row.hidden).hexdigest(),
            'hidden_f64_le_hex': row.hidden.hex(),
            'rhs_f64_word_hex': format(row.rhs_word, '016x')}


def label_record(label):
    return {'ordinal': label.ordinal, 'node': label.node,
            'world_index': label.world_index, 'old_action': label.old_action,
            'masks': list(label.masks),
            'reward5_f64_word_hex': format(label.reward5_word, '016x'),
            'required_submit_action': 4 if label.reward5_word & SIGN_BIT else 5,
            'hidden_sha256': hashlib.sha256(label.hidden).hexdigest(),
            'hidden_f64_le_hex': label.hidden.hex()}


def screen(rows, q_words, labels, work, budget, checkpoint, prefix=None):
    """Caller must authenticate all input bytes/identities before this call.

    Public toy calls supply synthetic words and confer no source authority.
    A cached H norm is reused across signs, constraints and duplicate states.
    """
    if not 0 < len(rows) <= MAX_ROWS or len(q_words) != 147:
        raise ValueError('fixed bounded row family and Q147 required')
    if prefix is None:
        prefix = {}
    budget()
    count(work, 'screen_calls_attempted')
    q_squared = squared_units(q_words, work)
    count(work, 'Q147_radius_completed')
    radius = ratio(q_squared, 1 << 2150)
    prefix['radius_squared'] = radius
    cache, groups = {}, {}
    strongest = None
    single_exclusions = 0

    def single_record(candidate):
        if candidate is None:
            return None
        b_squared, norm, row = candidate
        return {'row': row_record(row), 'lambda': [{'row_index': row.index, 'value': 1}],
                'necessary_radius_squared': ratio(b_squared, norm),
                'row_norm_squared': ratio(norm, 1 << 2148)}

    for expected_index, row in enumerate(rows):
        budget()
        count(work, 'single_rows_attempted')
        if (row.index != expected_index or row.sign not in (-1, 1)
                or len(row.hidden) != H_WIDTH * 8):
            raise ValueError('original complete ordered row identity')
        if row.hidden not in cache:
            words = tuple(x[0] for x in struct.iter_unpack('<Q', row.hidden))
            if words[-1] != ONE_WORD:
                raise ValueError('original exact +1 bias required')
            norm = squared_units(words, work, hidden=True)
            if norm <= 0:
                raise ValueError('positive original H norm')
            cache[row.hidden] = norm
            count(work, 'unique_H_norms_completed')
        else:
            norm = cache[row.hidden]
            count(work, 'H_norm_cache_hits')
        b = units(row.rhs_word, work)
        if b > 0:
            b_squared = mul(b, b, work)
            if (strongest is None or
                    mul(b_squared, strongest[1], work) > mul(strongest[0], norm, work)):
                strongest = (b_squared, norm, row)
                prefix['strongest_single_so_far'] = single_record(strongest)
            # b^2/2^2148 > (Qunits/2^2150)*(Hunits/2^2148).
            if shift(b_squared, 2150, work) > mul(q_squared, norm, work):
                single_exclusions += 1
            count(work, 'positive_single_rows_completed')
        group = groups.setdefault(row.hidden, {})
        old = group.get(row.sign)
        # The first original index wins a tie, since rows are traversed in order.
        if old is None or b > old[0]:
            group[row.sign] = (b, row)
        count(work, 'single_rows_completed')
        prefix['single_rows_completed'] = expected_index + 1
        prefix['single_ball_exclusion_count_so_far'] = single_exclusions
        if (expected_index + 1) % 256 == 0 or expected_index + 1 == len(rows):
            checkpoint('single_prefix', {'rows_completed': expected_index + 1,
                'single_ball_exclusion_count': single_exclusions,
                'strongest_single': single_record(strongest), 'work': dict(work)})

    first_pair = None
    pair_exclusions = 0
    for group in groups.values():
        budget()
        count(work, 'same_H_groups_attempted')
        if 1 in group and -1 in group:
            b_pos, pos = group[1]
            b_neg, neg = group[-1]
            alpha = add(b_pos, b_neg, work)
            count(work, 'opposite_sign_pairs_completed')
            if alpha > 0:
                pair_exclusions += 1
                key = tuple(sorted((pos.index, neg.index)))
                if first_pair is None or key < first_pair[0]:
                    first_pair = (key, alpha, pos, neg)
                    prefix['first_pair_found_so_far'] = {
                        'lexicographic_row_pair': list(key),
                        'rows': [row_record(pos), row_record(neg)],
                        'lambda': [{'row_index': i, 'value': 1} for i in key],
                        'A_transpose_lambda_is_exactly_zero': True,
                        'alpha': ratio(alpha, 1 << 1074),
                        'scope': 'saved hard-margin affine proxy only'}
        count(work, 'same_H_groups_completed')
        prefix['same_H_groups_completed'] = work['same_H_groups_completed']
        prefix['pair_Farkas_count_so_far'] = pair_exclusions
    pair = None
    if first_pair is not None:
        key, alpha, pos, neg = first_pair
        pair = {'lexicographic_row_pair': list(key), 'rows': [row_record(pos), row_record(neg)],
                'lambda': [{'row_index': i, 'value': 1} for i in key],
                'A_transpose_lambda_is_exactly_zero': True,
                'alpha': ratio(alpha, 1 << 1074), 'scope': 'saved hard-margin affine proxy only'}
    checkpoint('pair_complete', {'groups_completed': len(groups),
        'pair_Farkas_count': pair_exclusions, 'first_pair': pair, 'work': dict(work)})

    semantic_groups, semantic_first = {}, None
    for label in labels:
        budget()
        if (label.old_action not in TERMINAL or len(label.hidden) != 392
                or len(label.masks) != 6 or any(type(v) is not bool for v in label.masks)
                or not all(label.masks[a] for a in TERMINAL)):
            raise ValueError('authenticated old terminal class and mask required')
        parts(label.reward5_word)
        if not label.reward5_word & MAG_MASK:
            raise ValueError('zero truth is not an oracle-required direction')
        side = -1 if label.reward5_word & SIGN_BIT else 1
        group = semantic_groups.setdefault(label.hidden, {})
        old = group.get(side)
        if old is None or (label.ordinal, label.node) < (old.ordinal, old.node):
            group[side] = label
        count(work, 'semantic_terminal_labels_completed')
    for group in semantic_groups.values():
        budget()
        if -1 not in group or 1 not in group:
            continue
        labels_pair = sorted(group.values(), key=lambda v: (v.ordinal, v.node))
        key = tuple((v.ordinal, v.node) for v in labels_pair)
        if semantic_first is None or key < semantic_first[0]:
            semantic_first = (key, labels_pair)
            prefix['semantic_alias_found_so_far'] = {
                'states': [label_record(v) for v in labels_pair],
                'scope': 'all-old-terminal-oracle specification under the fixed deterministic shared score source',
                'does_not_exclude_partial_safe_improvement': True}
    semantic = None if semantic_first is None else {
        'states': [label_record(v) for v in semantic_first[1]],
        'scope': 'all-old-terminal-oracle specification under the fixed deterministic shared score source',
        'does_not_exclude_partial_safe_improvement': True}
    result = {'schema': 'hepta-fit53-b49-finite-screen-v1', 'status': 'COMPLETE',
        'radius_squared': radius, 'strongest_single': single_record(strongest),
        'single_ball_exclusion_count': single_exclusions,
        'first_same_H_pair': pair, 'pair_Farkas_count': pair_exclusions,
        'semantic_opposite_target_alias': semantic,
        'no_exclusion_in_fixed_proxy_family': single_exclusions == 0 and pair is None,
        'proxy_feasible': None, 'complete_feasibility_algorithm': False,
        'new_model_candidate': False, 'source_authority': False,
        'whole_F64_policy_family_excluded': False,
        'fixed_family': ['single_rows', 'same_H_opposite_sign_extreme_pairs']}
    result['work'] = dict(work)
    checkpoint('screen_result_retained', result)
    count(work, 'screen_calls_completed')
    prefix['complete_fixed_family'] = True
    result['work'] = dict(work)
    return result
