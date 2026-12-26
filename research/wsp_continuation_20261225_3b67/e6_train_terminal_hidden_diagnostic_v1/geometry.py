"""Exact necessary conditions for an ideal 3x49 delta; no solver or authority."""
from fractions import Fraction as F
import hashlib
import struct


class ContractError(ValueError):
    pass


def need(ok, code):
    if not ok:
        raise ContractError(code)


def finite_words(raw, width):
    need(type(width) is int and 0 < width <= 147 and type(raw) is bytes
         and len(raw) == 8 * width, 'EXACT_F64_EXTENT')
    words = struct.unpack('<' + 'Q' * width, raw)
    values = []
    for word in words:
        exponent, fraction = (word >> 52) & 2047, word & ((1 << 52) - 1)
        need(exponent != 2047, 'FINITE_WORDS_ONLY')
        significand = fraction if exponent == 0 else fraction + (1 << 52)
        power = -1074 if exponent == 0 else exponent - 1075
        value = F(significand << power) if power >= 0 else F(significand, 1 << -power)
        values.append(-value if word >> 63 else value)
    return tuple(values), words


def hidden(raw):
    values, words = finite_words(raw, 49)
    need(values[-1] == 1 and words[-1] == 0x3ff0000000000000
         and all(-1 <= value <= 1 for value in values[:-1]), 'SAVED_TANH_AND_BIAS')
    canonical = b''.join(struct.pack('<Q', 0 if (word & ((1 << 63) - 1)) == 0 else word)
                         for word in words)
    return values, {'byte_sha256': hashlib.sha256(raw).hexdigest(),
                    'exact_value_sha256': hashlib.sha256(canonical).hexdigest(),
                    'canonical_bytes': canonical}


def legal_actions(actions):
    need(type(actions) is list and len(actions) >= 1
         and all(type(a) is int and 0 <= a <= 5 for a in actions)
         and actions == sorted(set(actions)), 'LEGAL_ACTION_LIST')
    return tuple(actions)


def exact_argmax(scores_raw, actions):
    scores, _ = finite_words(scores_raw, 6)
    legal = legal_actions(actions)
    maximum = max(scores[a] for a in legal)
    return min(a for a in legal if scores[a] == maximum)


def necessary_radius_squared(rhs, normal_norm2, strict):
    need(type(rhs) is F and type(normal_norm2) is F and normal_norm2 >= 0
         and type(strict) is bool, 'BOUND_TYPES')
    if normal_norm2 == 0:
        feasible = rhs < 0 if strict else rhs <= 0
        return {'fixed_infeasible': not feasible, 'infimum_norm2': F() if feasible else None,
                'infimum_attained': feasible, 'required_radius_relation': None if not feasible else '>=',
                'decision': None}
    lower = max(rhs, F()) ** 2 / normal_norm2
    unattained = strict and rhs >= 0
    return {'fixed_infeasible': False, 'infimum_norm2': lower,
            'infimum_attained': not unattained, 'required_radius_relation': '>' if unattained else '>=',
            'decision': None}


def target_halfspaces(hidden_raw, scores_raw, actions, target, feature_ref):
    values, identities = hidden(hidden_raw)
    scores, _ = finite_words(scores_raw, 6)
    legal = legal_actions(actions)
    need(type(target) is int and target in (1, 2, 3) and target in legal
         and type(feature_ref) is str and 0 < len(feature_ref) <= 100, 'Q_TARGET_ONLY')
    norm2 = sum((x * x for x in values), F())
    edges = []
    for competitor in legal:
        if competitor == target:
            continue
        blocks = [{'row': target - 1, 'scale': 1}]
        if competitor in (1, 2, 3):
            blocks.append({'row': competitor - 1, 'scale': -1})
        normal_norm2 = len(blocks) * norm2
        rhs, strict = scores[competitor] - scores[target], competitor < target
        edges.append({'target': target, 'competitor': competitor, 'feature_ref': feature_ref,
                      'normal_blocks': blocks, 'normal_norm2': normal_norm2,
                      'rhs': rhs, 'strict': strict,
                      'necessary_radius': necessary_radius_squared(rhs, normal_norm2, strict)})
    return {'feature_ref': feature_ref, 'hidden_norm2': norm2,
            'hidden_byte_sha256': identities['byte_sha256'], 'hidden_exact_value_sha256': identities['exact_value_sha256'],
            'edges': edges, 'coordinate_order': '3 blocks: WAIT, READ, REPAIR; each hidden48 then bias',
            'model': 'actual saved F64 base-score word + exact hidden49 dot ideal real delta',
            'radius_chosen': None, 'joint_solution_verified': False, 'machine_head_verified': False,
            'decision': None, 'production_eligible': False}


def decision_signature(scores_raw, actions):
    _values, words = finite_words(scores_raw, 6)
    legal = legal_actions(actions)
    normalized = b''.join(struct.pack('<Q', 0 if (w & ((1 << 63) - 1)) == 0 else w) for w in words)
    return normalized, legal


def alias_groups(rows):
    """Groups only the frozen changed targets within each individual tick plan."""
    groups = {}
    for row in rows:
        need(type(row['tick']) is int and 0 <= row['tick'] <= 6, 'TICK')
        _values, key = hidden(row['hidden_raw'])
        group_key = row['tick'], key['canonical_bytes']
        groups.setdefault(group_key, []).append(row)
    reports = []
    for (tick, canonical), members in groups.items():
        if len(members) < 2:
            continue
        signatures = {}
        for row in members:
            signature = decision_signature(row['scores_raw'], row['legal'])
            signatures.setdefault(signature, []).append(row)
        conflicts = [[row['row_ref'] for row in same] for same in signatures.values()
                     if len({row['target'] for row in same}) > 1]
        reports.append({'tick': tick, 'exact_hidden_sha256': hashlib.sha256(canonical).hexdigest(),
            'row_refs': [row['row_ref'] for row in members],
            'byte_identical': len({row['hidden_raw'] for row in members}) == 1,
            'different_base_or_mask_groups': len(signatures),
            'identical_anchor_mask_conflicts': conflicts,
            'scope': 'Same hidden alone is not a contradiction when actual anchors or legal masks differ.',
            'decision': None})
    return reports
