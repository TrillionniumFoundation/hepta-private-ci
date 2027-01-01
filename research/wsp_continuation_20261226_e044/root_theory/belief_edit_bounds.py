"""Exact scalar-logit edit bounds and shallow tanh structural checks.

Real arithmetic only. No inference engine, learned data, or deployment gate.
The caller must establish the domain and the supplied first-order bound.
"""
from fractions import Fraction as F


def protected_counts(inputs, hidden, outputs):
    if not all(type(n) is int and n > 0 for n in (inputs, hidden, outputs)):
        raise ValueError('positive integer dimensions required')
    protected = hidden * inputs + hidden + hidden + 1
    other_heads = (outputs - 1) * (hidden + 1)
    return {'belief_parameters': protected, 'other_head_parameters': other_heads,
            'total_parameters': protected + other_heads}


def error_bound(weights, delta_weights, delta_z_abs_bounds, linear_abs_bound):
    v, dv, t = (tuple(map(F, values)) for values in
                (weights, delta_weights, delta_z_abs_bounds))
    ell = F(linear_abs_bound)
    if not (len(v) == len(dv) == len(t)) or ell < 0 or any(q < 0 for q in t):
        raise ValueError('matching lengths and nonnegative absolute bounds required')
    curvature = F(2, 5) * sum((abs(a) * z * z for a, z in zip(v, t)), F(0))
    cross = sum((abs(a) * z for a, z in zip(dv, t)), F(0))
    total = ell + curvature + cross
    return {'curvature': curvature, 'cross': cross, 'logit_abs_upper': total,
            'probability_abs_upper': min(F(1), total / 4),
            'scope': 'real scalar logit and 1/4-Lipschitz output; input bounds assumed valid'}


def structure(incoming, bias, outgoing):
    w = tuple(tuple(map(F, row)) for row in incoming)
    b, v = tuple(map(F, bias)), tuple(map(F, outgoing))
    if not w or not w[0] or len(w) != len(b) or len(w) != len(v):
        raise ValueError('nonempty matched shallow scalar network required')
    if any(len(row) != len(w[0]) for row in w):
        raise ValueError('ragged incoming matrix')
    constants, zero_outputs, canonical, clones = [], [], [], []
    seen = {}
    for i, (row, shift, readout) in enumerate(zip(w, b, v)):
        if not any(row): constants.append(i)
        if not readout: zero_outputs.append(i)
        affine = row + (shift,)
        first = next((x for x in affine if x), F(1))
        sign = 1 if first > 0 else -1
        key = tuple(sign * x for x in affine)
        if key in seen: clones.append((seen[key], i))
        else: seen[key] = i
        canonical.append((key, sign * readout))
    return {'irreducible': not constants and not zero_outputs and not clones,
            'constant_hidden_indices': constants, 'zero_readout_indices': zero_outputs,
            'equal_or_opposite_pairs': clones, 'canonical_units': tuple(sorted(canonical)),
            'zero_input_columns': tuple(j for j in range(len(w[0])) if all(not row[j] for row in w)),
            'scope': 'parameter predicates; functional equality and input-domain assumptions not inferred'}
