"""Finite independent qualification of interval cases,49-axis words and oracle."""
from decimal import Decimal, localcontext
from fractions import Fraction as F
import math
import struct
import numpy as np
from interval_math import interval, first
from interval_oracle import IntervalOracle
from body_words import emit, delta, MUTABLE, PROTECTED
from dyadic_exact import Dyadic, fraction
from dual_projection import propose, Limits


def need(condition, message):
    if not condition:
        raise AssertionError(message)


def ideal_choice(score, z, mask):
    with localcontext() as context:
        context.prec = 100
        z = Decimal(z.numerator)/Decimal(z.denominator)
        z = min(Decimal(700), max(Decimal(-700), z))
        p = 1/(1+(-z).exp())
        q = [Decimal(0), Decimal.from_float(score), Decimal('-.25'), Decimal('-.5'), 1-2*p, 2*p-1]
        valid = [i for i in range(6) if mask[i]]
        best = valid[0]
        for a in valid[1:]:
            if q[a] > q[best]:
                best = a
        return best


def interval_cases():
    counts = dict(cases=0, parent_feasible_rows=0, ideal_interior_checks=0,
                  adjusted_parent_centers=0, locked_components=0, score_ge_one=0)
    kinds = set()
    for score in (0., .125, .5, .9, math.nextafter(1., 0.), 1., 1.5):
        for z in (-6., -2., -.125, 0., .125, 2., 6.):
            p = 1/(1+math.exp(-z))
            q = [0., score, -.25, -.5, 1-2*p, 2*p-1]
            for terminal_mask in ((False, False), (False, True), (True, False), (True, True)):
                mask = [True, True, True, True, *terminal_mask]
                parent = first(q, mask)
                fixed = 0 if score == 0 else 1
                for safe_bits in range(8):
                    safety = {fixed: bool(safe_bits & 1), 4: bool(safe_bits & 2), 5: bool(safe_bits & 4)}
                    if not safety[parent]:
                        continue
                    advantages = [None if not legal else ('1' if safety.get(a, False) else '-1')
                                  for a, legal in enumerate(mask)]
                    advantages[parent] = '0'
                    result = interval(q, z, mask, advantages, parent)
                    kinds.add(result['kind'])
                    counts['cases'] += 1
                    counts['adjusted_parent_centers'] += result['parent_center_adjusted']
                    counts['locked_components'] += result['locked_parent_terminal_branch']
                    counts['score_ge_one'] += result['kind'] == 'FIXED_SCORE_AT_LEAST_ONE'
                    low = None if result['lower'] is None else F(result['lower'])
                    high = None if result['upper'] is None else F(result['upper'])
                    need((low is None or low <= F(z)) and (high is None or F(z) <= high), 'parent interval inclusion')
                    for row in result['rows']:
                        need(F(row['bound']) <= 0, 'exact zero delta feasible')
                        counts['parent_feasible_rows'] += 1
                    if result['parent_center_adjusted']:
                        continue
                    probes = [F(z)]
                    probes.append((low+F(z))/2 if low is not None else F(z)-2)
                    probes.append((high+F(z))/2 if high is not None else F(z)+2)
                    if low is not None and high is not None:
                        probes.append((low+high)/2)
                    for probe in probes:
                        if low is not None and probe == low and low != high:
                            continue
                        if high is not None and probe == high and low != high:
                            continue
                        chosen = ideal_choice(score, probe, mask)
                        need(F(advantages[chosen]) >= 0, 'independent high-precision interior safety')
                        counts['ideal_interior_checks'] += 1
    need(kinds == {'FIXED_SCORE_AT_LEAST_ONE', 'SAFE_FIXED_ACTION', 'PARENT_TERMINAL_COMPONENT'}, 'all structural cases')
    # Explicit real-F64 plateau may disagree with ideal sign; parent anchoring must remain feasible.
    plateau = interval([0., -.5, -.5, -.5, 0., 0.], 2.**-55,
                       [True]*6, ['0', '-1', '-1', '-1', '-1', '-1'], 0)
    need(plateau['parent_center_adjusted'] and plateau['upper'] == str(F(2.**-55)), 'positive plateau parent clamp')
    return dict(counts=counts, explicit_plateau_parent_clamp=True,
                floating_sigmoid_global_monotonicity_proven=False, threshold_rounding_proven=False)


def word_and_oracle_cases():
    arithmetic = Dyadic(operation_cap=100000, bit_cap=8192)
    values = [0.]*196
    values[0] = -0.
    for j, index in enumerate(MUTABLE):
        values[index] = (j+1)/128
    parent = struct.pack('<196d', *values)
    point = [(-1 if j % 2 else 1)*2.**(-5-j % 7) for j in range(49)]
    point[0] = 2.**-60
    body = emit(parent, point, 1.)
    actual = struct.unpack('<196d', body)
    exact = delta(parent, body, arithmetic)
    need(all(fraction(exact[j]) == F(actual[index])-F(values[index]) for j, index in enumerate(MUTABLE)),
         'all49 actual word differences versus independent Fraction')
    need(exact[0] == (0, 0) and point[0] != 0, 'nonrepresentable proposed edit is not an actual delta')
    need(all(body[8*i:8*i+8] == parent[8*i:8*i+8] for i in PROTECTED), 'all147 protected words')
    need(emit(parent, point, 0.) == parent and body[:8] == struct.pack('<d', -0.), 'zero fallback and protected signed zero')
    features = np.zeros((3, 49))
    features[0, 0], features[1, 1], features[2, 0] = 1., 1., 1.
    oracle = IntervalOracle(features, [0, 1, 2], [1, 1, -1], [0., 0., -3.])
    matrix = np.zeros((3, 49)); matrix[0, 0] = matrix[1, 1] = 1.; matrix[2, 0] = -1.
    oracle_checks = 0
    for pair in ((-1., -2.), (1., -2.), (4., 1.), (0., 0.)):
        probe = np.zeros(49); probe[:2] = pair
        violation = np.array([0., 0., -3.])-matrix@probe
        index, value = oracle.worst(probe)
        need(index == int(np.argmax(violation)) and value == float(violation[index]), 'sparse versus independent dense oracle')
        row, bound = oracle.row(index)
        need(np.array_equal(row, matrix[index]) and bound == [0., 0., -3.][index], 'signed original row')
        oracle_checks += 1
    target = np.zeros(49); target[:2] = [-1., -2.]
    solved = propose(target, oracle, Limits(max_dimension=49, max_constraints=153968))
    need(all(float.fromhex(x) == 0. for x in solved['point']), 'closed-form two active rows projection')
    lambdas = dict(zip(solved['active_indices'], map(float.fromhex, solved['multipliers'])))
    need(lambdas == {0: 1., 1: 2.}, 'independent known nonnegative dual solution')
    return dict(actual_word_differences_checked=49, protected_words_checked=147,
                oracle_dense_comparisons=oracle_checks, projection=solved, exact_work=arithmetic.summary())


def rejection_cases():
    base = ([0., -.5, -.5, -.5, 0., 0.], 0., [True]*6, ['0']*6, 0)
    cases = []
    q = base[0].copy(); q[1] = math.nan
    cases.append((q, *base[1:]))
    mask = base[2].copy(); mask[0] = False
    cases.append((base[0], base[1], mask, base[3], base[4]))
    adv = base[3].copy(); adv[0] = '-1'
    cases.append((base[0], base[1], base[2], adv, base[4]))
    adv = base[3].copy(); adv[1] = '2/4'
    cases.append((base[0], base[1], base[2], adv, base[4]))
    cases.append((base[0], math.inf, *base[2:]))
    rejected = 0
    for args in cases:
        try:
            interval(*args)
        except ValueError:
            rejected += 1
        else:
            raise AssertionError('negative interval fixture accepted')
    parent = struct.pack('<196d', *([0.]*196))
    corrupted = bytearray(parent); corrupted[0:8] = struct.pack('<d', -0.)
    try:
        delta(parent, bytes(corrupted), Dyadic())
    except ValueError:
        rejected += 1
    else:
        raise AssertionError('protected signed-zero corruption accepted')
    try:
        IntervalOracle(np.zeros((1, 49)), [0.5], [1], [0.])
    except ValueError:
        rejected += 1
    else:
        raise AssertionError('fractional state index silently narrowed')
    oversized = IntervalOracle(np.full((1, 49), 1e308), [0], [1], [0.])
    try:
        with np.errstate(over='ignore', invalid='ignore'):
            oversized.worst(np.full(49, 1e308))
    except FloatingPointError:
        rejected += 1
        need(oversized.work['attempted_state_dots'] == 1 and oversized.work['completed_state_dots'] == 0,
             'failed numerical work is recorded as attempted only')
    else:
        raise AssertionError('nonfinite dot accepted as separation')
    return dict(rejected=rejected, expected=8)


def run():
    return dict(complete=True, interval=interval_cases(), words_and_oracle=word_and_oracle_cases(),
        negative_inputs=rejection_cases(), actual_model_inputs_opened=0,
        actual_model_or_hidden_forwards=0, new_BP_steps=0)
