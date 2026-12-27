"""Exact-real admission predicates; no C0/CE evaluation or native execution.

This is a NEW profile. It neither edits nor admits the original F64 adapter.
All four continuations and every Stop/terminal bound are supplied explicitly.
Raw policy mass and implementation-error allowances remain unknown in V1.
"""
from dataclasses import dataclass, fields
from fractions import Fraction as F
import hashlib
import json

PROFILE = 'ndu.b2.recursive-domain.normalized-exact-real.v1'
NOMINAL = 'nominal-rational-minus-two-fifths'
WORD_REAL = 'exact-real-of-binary64-bfd999999999999a'
INTERPRETATIONS = (NOMINAL, WORD_REAL)
LOWER_WORD = 'bfd999999999999a'
POLICY_SHA = '166a9a7558d579d5fd271e2f97d7e94e55287217724d624b0310424d29553414'
OLD_FEE_SHA = '97874c58a535bdd13387c059d999890aa46bd91b86d94f5bd779d422084d3be4'
VISIBLE_CAP = 26357
LAMBDA = F(20, 21)
LAW_K = F(49, 60)
PRICE = F(1, 2000)
EMIT = F(1297036692682703, 288230376151711744)
REFINE = F(1297036692682703, 144115188075855872)
EXTRA = F(3458764513820541, 2305843009213693952)
MAX_BITS = 4096


@dataclass(frozen=True)
class FeeSchedule:
    static_total: tuple
    terminal: tuple
    current: tuple
    dynamic_root: F
    critic: F
    resource_policy_sha256: str
    old_fee_record_sha256: str
    hardware_time_calibrated: bool


@dataclass(frozen=True)
class ActionWords:
    modality: int
    raw_weight_words: tuple
    increment_words: tuple
    child_words: tuple
    coefficient_words: tuple
    coefficient_origin: str


@dataclass(frozen=True)
class NodeContract:
    node_identity: str
    source_sha256: str
    visible_count: int
    fees: FeeSchedule
    stop_gross_range: tuple
    terminal_gross_ranges: tuple
    actions: tuple
    action_log_words: tuple
    gross_provenance: str


def rational(value):
    if type(value) is not F:
        raise TypeError('Explicit Fraction required')
    if max(abs(value.numerator).bit_length(), value.denominator.bit_length()) > MAX_BITS:
        raise ValueError('Bounded rational operand required')
    return value


def identity(value):
    if (type(value) is not str or len(value) != 64 or value == '0' * 64
            or any(c not in '0123456789abcdef' for c in value)):
        raise ValueError('Explicit nonzero SHA256 identity required')
    return value


def word_real(word):
    if (type(word) is not str or len(word) != 16
            or any(c not in '0123456789abcdef' for c in word)):
        raise ValueError('Canonical finite binary64 word required')
    bits = int(word, 16)
    exponent = (bits >> 52) & 2047
    if exponent == 2047:
        raise ValueError('Canonical finite binary64 word required')
    fraction = bits & ((1 << 52) - 1)
    mantissa = fraction if exponent == 0 else (1 << 52) + fraction
    power = -1074 if exponent == 0 else exponent - 1075
    value = F(mantissa << power) if power >= 0 else F(mantissa, 1 << -power)
    return -value if bits >> 63 else value


def exact_tuple(value, length, name):
    if type(value) is not tuple or len(value) != length:
        raise TypeError(name + ': complete fixed tuple required')
    return value


def interval(value):
    lo, hi = exact_tuple(value, 2, 'gross interval')
    rational(lo); rational(hi)
    if lo > hi:
        raise ValueError('Ordered gross interval required')
    return lo, hi


def original_fees(visible):
    """Frozen original normative tariff, not a hardware measurement.

    The construction domain intentionally includes cap+1 so rejection can
    preserve a complete over-cap request. Admission applies VISIBLE_CAP.
    """
    if type(visible) is not int or not 0 <= visible <= (1 << 24):
        raise ValueError('Bounded nonnegative integer visible_count required')
    common = F(1, 1024) + F(visible, 1 << 24) + EXTRA
    return FeeSchedule(tuple(6 * PRICE + EMIT + common + m.bit_count() * PRICE
                             for m in range(16)),
        (EMIT + PRICE,) * 4, (REFINE,) * 4, 11 * PRICE + common, PRICE,
        POLICY_SHA, OLD_FEE_SHA, False)


def project(value):
    if type(value) is F:
        return {'$fraction': [str(value.numerator), str(value.denominator)]}
    if type(value) in (FeeSchedule, ActionWords, NodeContract):
        return {'$type': type(value).__name__, 'fields':
                {f.name: project(getattr(value, f.name)) for f in fields(value)}}
    if type(value) is tuple:
        return {'$tuple': [project(x) for x in value]}
    if type(value) is bytes:
        if len(value) > 2 * 1024 * 1024:
            raise ValueError('Bounded retained original byte argument required')
        return {'$bytes_hex': value.hex(), 'bytes': len(value),
                'sha256': hashlib.sha256(value).hexdigest()}
    if type(value) is list:
        return [project(x) for x in value]
    if type(value) is dict and all(type(k) is str for k in value):
        return {k: project(x) for k, x in value.items()}
    if value is None or type(value) in (str, bool, int):
        return value
    raise TypeError('Unregistered exact-real contract/return type')


def contract_digest(node):
    raw = json.dumps(project(node), sort_keys=True, separators=(',', ':'),
                     ensure_ascii=True, allow_nan=False).encode()
    return hashlib.sha256(raw).hexdigest()


def _shape(node):
    if type(node) is not NodeContract or type(node.fees) is not FeeSchedule:
        raise TypeError('Exact new-profile NodeContract and FeeSchedule required')
    identity(node.node_identity); identity(node.source_sha256)
    if type(node.visible_count) is not int or not 0 <= node.visible_count <= (1 << 24):
        raise ValueError('Bounded nonnegative integer visible_count required')
    for name, n in (('static_total', 16), ('terminal', 4), ('current', 4)):
        for value in exact_tuple(getattr(node.fees, name), n, name):
            rational(value)
    rational(node.fees.dynamic_root); rational(node.fees.critic)
    identity(node.fees.resource_policy_sha256); identity(node.fees.old_fee_record_sha256)
    if type(node.fees.hardware_time_calibrated) is not bool:
        raise TypeError('Explicit fee calibration scope')
    interval(node.stop_gross_range)
    for row in exact_tuple(node.terminal_gross_ranges, 4, 'terminal modalities'):
        for bounds in exact_tuple(row, 2, 'minus/plus terminal ranges'):
            interval(bounds)
    for i, action in enumerate(exact_tuple(node.actions, 4, 'continuation modalities')):
        if type(action) is not ActionWords or type(action.modality) is not int or action.modality != i:
            raise ValueError('Complete ordered modalities 0,1,2,3 required')
        for seq, n in ((action.raw_weight_words, 2), (action.increment_words, 2), (action.child_words, 2),
                       (action.coefficient_words, 3)):
            for word in exact_tuple(seq, n, 'original numerical words'):
                word_real(word)
        if action.coefficient_origin not in ('fixed-binary64-words', 'public-json-f64-projection'):
            raise ValueError('Explicit coefficient word provenance required')
    for word in exact_tuple(node.action_log_words, 5, 'five fixed finite action log words'):
        word_real(word)
    if node.gross_provenance not in ('saved-hard-exact-points', 'declared-mathematical-intervals'):
        raise ValueError('Explicit gross-bound scope required')


def admit_node(node, *, interpretation):
    """Return all gates for a well-formed node, not merely the first failure.

    Malformed/unsupported input raises. Mathematical gate failure returns
    admitted=False with the complete exact request and individual margins.
    Fixed log words define normalized EXPONENTIALS as reals; no exp is run.
    Normalized context has no extra fee; it is nonexpansive, not a new C0.
    """
    if interpretation not in INTERPRETATIONS:
        raise ValueError('Explicit supported real box interpretation required')
    _shape(node)
    b = F(2, 5) if interpretation == NOMINAL else -word_real(LOWER_WORD)
    lower, upper = -b, F(1)
    gates = {
        'visible_count_cap': node.visible_count <= VISIBLE_CAP,
        'all_original_fees_and_positions': node.fees == original_fees(node.visible_count),
        'uniform_score_margin_positive': LAW_K - (1 + b) / 2 > 0,
    }
    stop_gross = interval(node.stop_gross_range)
    stop_cost = node.fees.static_total[15] + node.fees.critic
    stop_net = tuple(x - stop_cost for x in stop_gross)
    gates['complete_Stop_gross_range'] = 0 <= stop_gross[0] <= stop_gross[1] <= 1
    gates['complete_Stop_net_range'] = lower <= stop_net[0] <= stop_net[1] <= upper
    terminals, actions = [], []
    for i, action in enumerate(node.actions):
        terminal_rows = []
        for sign_index, gross in enumerate(node.terminal_gross_ranges[i]):
            net = tuple(x - node.fees.terminal[i] for x in gross)
            gates['terminal_%d_%d_gross' % (i, sign_index)] = 0 <= gross[0] <= gross[1] <= 1
            gates['terminal_%d_%d_net' % (i, sign_index)] = lower <= net[0] <= net[1] <= upper
            terminal_rows.append({'gross_range': gross, 'terminal_fee_before_C0': node.fees.terminal[i],
                                  'net_child_range': net})
        terminals.append(tuple(terminal_rows))
        wm, wp = tuple(word_real(x) for x in action.raw_weight_words)
        xm, xp = tuple(word_real(x) for x in action.increment_words)
        child_words_real = tuple(word_real(x) for x in action.child_words)
        rho, kappa, amplitude = tuple(word_real(x) for x in action.coefficient_words)
        positive_law = wm > 0 and wp > 0 and xm < 0 < xp
        local = {'positive_raw_law_and_signed_increments': positive_law,
            'actual_child_words_in_box': all(lower <= x <= upper for x in child_words_real),
            'original_coefficient_box': F(1, 20) <= rho <= F(1, 8)
                and F(1, 50) <= kappa <= F(1, 16) and F(1, 10) <= amplitude <= F(1, 4)}
        # No division by an invalid/zero mass is performed after a failed shape/domain gate.
        p = q = dx = actual_K = margin = None
        if positive_law:
            q, p = wm / (wm + wp), wp / (wm + wp)
            dx = xp - xm
            actual_K = min(q, p) * dx * dx
            margin = actual_K - 2 * amplitude * (1 + b)
            local.update(normalized_mass_range=F(1, 16) <= min(q, p) <= max(q, p) <= F(15, 16),
                minus_increment_scale=64 * wm * xm * xm >= 49 * wp,
                plus_increment_scale=64 * wp * xp * xp >= 49 * wm,
                derived_K_lower=actual_K >= LAW_K, actual_whole_box_margin=margin > 0)
        else:
            local.update(normalized_mass_range=False, minus_increment_scale=False,
                plus_increment_scale=False, derived_K_lower=False, actual_whole_box_margin=False)
        post_cost = node.fees.current[i] + node.fees.dynamic_root + node.fees.critic
        low_bound, high_bound = -LAMBDA * b - post_cost, LAMBDA - post_cost
        local.update(complete_post_cost_nonnegative=post_cost >= 0,
            complete_post_cost_cap=post_cost <= b / 21,
            continuation_lower_in_box=low_bound >= lower,
            continuation_upper_in_box=high_bound <= upper)
        for name, passed in local.items():
            gates['action_%d_%s' % (i, name)] = passed
        actions.append({'modality': i, 'words': action, 'exact_raw_weights': (wm, wp),
            'normalized_weights': None if q is None else (q, p), 'increments': (xm, xp),
            'actual_child_words_as_reals': child_words_real,
            'canonical_terminal_ranges_and_child_words_not_declared_identical': True,
            'coefficients': (rho, kappa, amplitude), 'dx': dx, 'actual_K': actual_K,
            'whole_box_margin': margin, 'post_cost': post_cost,
            'post_cost_components': {'current_after_C0': node.fees.current[i],
                'dynamic_after_C0': node.fees.dynamic_root, 'critic_after_action_CE': node.fees.critic},
            'uniform_post_cost_limit': b / 21, 'fee_slack': b / 21 - post_cost,
            'uniform_continuation_range_after_common_critic': (low_bound, high_bound),
            'gates': local})
    admitted = all(gates.values())
    return {'schema': 'ndu.b2.recursive-domain.admission.v1', 'profile': PROFILE,
        'interpretation': interpretation, 'contract': node, 'contract_sha256': contract_digest(node),
        'admitted': admitted, 'gates': gates, 'failed_gates': tuple(k for k, v in gates.items() if not v),
        'box': (lower, upper), 'nominal_box': (F(-2, 5), F(1)),
        'declared_binary64_lower_word': LOWER_WORD,
        'binary64_word_real_box': (word_real(LOWER_WORD), F(1)),
        'nominal_radius_and_word_radius_are_equal': False,
        'uniform_score_margin': LAW_K - (1 + b) / 2,
        'uniform_child_sup_norm_sensitivity': LAMBDA,
        'model_reference_h': F(1),
        'clock_scope': 'original unit-reference increment words; not QVI or wall elapsed time',
        'all_current_modalities_checked': (0, 1, 2, 3), 'visible_count_cap': VISIBLE_CAP,
        'Stop': {'gross_range': stop_gross, 'static_fee_before_action_CE': node.fees.static_total[15],
                 'critic_after_action_CE': node.fees.critic, 'net_range': stop_net},
        'terminals': tuple(terminals), 'continuations': tuple(actions),
        'aggregation': {'action': 'normalized exact-real CE eta4 with fixed supplied finite log words',
            'common_critic_paid_once_after_action_CE': True,
            'range_proof_moves_common_critic_only_across_cash_additive_CE_not_C0': True,
            'context': 'fixed normalized exact-real mixture with zero additional context fee',
            'context_sup_norm_factor': F(1), 'new_context_C0_discount': False},
        'gross_premise_scope': node.gross_provenance,
        'normalized_exact_real_admitted': admitted,
        'raw_mass_admission': {'admitted': False, 'independent_downward_allowance': None,
            'independent_upward_allowance': None, 'reason': 'No independent raw-mass two-sided allowance supplied or evaluated in this profile'},
        'IEEE_admission': {'admitted': False, 'independent_downward_allowance': None,
            'independent_upward_allowance': None, 'reason': 'No implementation-error enclosure supplied or evaluated in this profile'},
        'actual_native_or_production_admitted': False, 'entire_recursive_graph_coverage_verified': False,
        'future_nodes_require_separate_complete_contracts': True,
        'old_adapter_or_price_changed': False, 'C0_CE_model_or_target_evaluated': False}
