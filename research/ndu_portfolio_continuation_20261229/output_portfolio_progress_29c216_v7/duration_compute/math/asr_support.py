"""Independent pairwise-C checks of already saved complete prefix certificates."""
from fractions import Fraction as F
import asr_exact as E

PREFIX_KEYS = ('group_count', 'active_indices', 'raw_moments', 'constants',
               'centered', 'support_checks', 'admissible', 'rejection_codes')


def moments(indices, p, v, h, beta, path):
    mass = E.total((p[i] for i in indices), path)
    first = E.total((E.mul(p[i], v[i], path) for i in indices), path)
    E.need(mass > 0, 'PREFIX_POSITIVE_MASS', path, 'Positive mass of a nonempty support')
    mean = E.div(first, mass, path)
    pair_terms = []
    for position, i in enumerate(indices):
        for j in indices[position + 1:]:
            pair_terms.append(E.mul(E.mul(p[i], p[j], path),
                                    E.square(E.sub(v[i], v[j], path), path), path))
    variance = E.div(E.total(pair_terms, path), mass, path)
    centered = [E.sub(x, mean, path) for x in v]
    second = E.total((E.mul(p[i], E.square(v[i], path), path) for i in indices), path)
    E.need(variance >= 0 and
           E.total((E.mul(p[i], centered[i], path) for i in indices), path) == 0 and
           E.total((E.mul(p[i], E.square(centered[i], path), path) for i in indices), path) == variance and
           E.sub(second, E.div(E.square(first, path), mass, path), path) == variance,
           'PAIRWISE_RAW_CENTERED_IDENTITY', path,
           'Pairwise C independently agrees with all raw and centered moment relations')
    radius_offset = E.div(E.sub(F(1), mass, path), mass, path)
    remainder = E.sub(E.mul(h, E.square(beta, path), path), radius_offset, path)
    denom = E.add(h, variance, path)
    product = E.mul(remainder, denom, path)
    raw = {'S0': mass, 'S1': first, 'S2': second}
    constants = {'P': mass, 'm': mean, 'C': variance, 'r': radius_offset,
                 'M': remainder, 'H': denom, 'Z': product}
    E.need(denom > 0, 'PREFIX_POSITIVE_H', path, 'Positive h plus nonnegative pairwise C')
    return raw, constants, centered


def conditions(indices, centered, constants, beta, dimension, path):
    mass, remainder, denom = constants['P'], constants['M'], constants['H']
    square_mass = E.square(mass, path)
    checks, reasons = [], []
    if beta == 0:
        if len(indices) != dimension:
            reasons.append('BETA_ZERO_NONFULL_SUPPORT')
    elif remainder <= 0:
        reasons.append('M_NONPOSITIVE')
    for i, value in enumerate(centered):
        active = i in indices
        left = E.mul(E.mul(remainder, square_mass, path), E.square(value, path), path)
        if beta == 0:
            relation, passed = 'BETA_ZERO_SINGLETON_NOT_KKT', None
        elif remainder <= 0:
            relation, passed = 'M_NONPOSITIVE_NOT_APPLIED', None
        elif active and value <= 0:
            relation, passed = 'ACTIVE_NONPOSITIVE', True
        elif active:
            relation, passed = 'ACTIVE_STRICT_LT', left < denom
            if not passed:
                reasons.append('ACTIVE_NOT_STRICTLY_POSITIVE:' + str(i))
        else:
            relation, passed = 'INACTIVE_WEAK_GE', value >= 0 and left >= denom
            if not passed:
                reasons.append('INACTIVE_KKT_FAILED:' + str(i))
        checks.append({'index': i, 'active': active, 'c': E.wire(value, path),
                       'lhs': E.wire(left, path), 'rhs': E.wire(denom, path),
                       'relation': relation, 'passed': passed})
    return checks, reasons


def verify_saved_prefixes(saved, selected, groups, p, v, h, beta, path):
    E.need(type(saved) is list and len(saved) == len(groups), 'PREFIX_INVENTORY', path,
           'Every saved nonempty whole tie-group prefix, no generated extra candidate')
    E.integer(selected, 0, len(groups) - 1, path + '.selected_prefix_index')
    verified, accepted, accumulated = [], [], []
    for ordinal, item in enumerate(saved):
        here = path + '[' + str(ordinal) + ']'
        E.fields(item, PREFIX_KEYS, here)
        E.integer(item['group_count'], ordinal + 1, ordinal + 1, here + '.group_count')
        accumulated.extend(groups[ordinal])
        indices = sorted(accumulated)
        E.need(type(item['active_indices']) is list and
               all(type(i) is int for i in item['active_indices']) and
               item['active_indices'] == indices, 'PREFIX_WHOLE_GROUPS', here,
               'The saved support is exactly this complete lowest-value prefix')
        raw, constants, centered = moments(indices, p, v, h, beta, here)
        checks, reasons = conditions(indices, centered, constants, beta, len(p), here)
        expected = {
            'group_count': ordinal + 1, 'active_indices': indices,
            'raw_moments': {k: E.wire(x, here) for k, x in raw.items()},
            'constants': {k: E.wire(x, here) for k, x in constants.items()},
            'centered': [E.wire(x, here) for x in centered],
            'support_checks': checks, 'admissible': not reasons, 'rejection_codes': reasons,
        }
        E.need(E.same(item, expected), 'PREFIX_COMPLETE_RELATIONS', here,
               'All saved raw/pairwise moments, signed-safe KKT conditions and rejection reasons')
        if not reasons:
            accepted.append(ordinal)
        verified.append({'wire': expected, 'raw': raw, 'constants': constants,
                         'centered': centered, 'indices': indices})
    E.need(accepted == [selected], 'SUPPORT_UNIQUE_CERTIFICATE', path,
           'Exactly one saved prefix satisfies the complete strict-positive/weak-inactive certificate')
    if beta == 0:
        E.need(selected == len(groups) - 1 and verified[selected]['indices'] == list(range(len(p))),
               'BETA_ZERO_FULL_SUPPORT', path, 'The singleton feasible law is the original positive p')
    else:
        E.need(verified[selected]['constants']['M'] > 0, 'SELECTED_POSITIVE_M', path,
               'The selected positive-beta certificate has positive tau squared')
    return verified[selected], len(saved), sum(len(x['support_checks']) for x in saved)
