"""Independent Fraction and dense references; no actual model inputs are opened."""
from fractions import Fraction as F
import math
import struct
import numpy as np
from dyadic_exact import Dyadic, ZERO, ONE, MUTABLE, exact_delta, fraction, sparse_value
from sparse_oracle import SparseOracle
from dual_projection import propose
from qualify_words import dual_lower_bound, finite_body
from cached_program import CachedProgram, first_legal


def raw(value):
    return struct.pack('<d', value)


def run(original_source):
    ar = Dyadic(operation_cap=1_000_000)
    words = [0., -0., 1., -1., .5, -.5, math.nextafter(1., 2.), math.nextafter(1., 0.),
             float.fromhex('0x1p-1074'), -float.fromhex('0x1p-1074'),
             float.fromhex('0x1p-1022'), -float.fromhex('0x1p-1022'),
             float.fromhex('0x1.fffffffffffffp+1023'), -float.fromhex('0x1.fffffffffffffp+1023'),
             float.fromhex('0x1.23456789abcdep-43'), -float.fromhex('0x1.23456789abcdep+77')]
    pairs = 0
    for x in words:
        a = ar.word(raw(x))
        assert fraction(a) == F(x)
        for y in words:
            b = ar.word(raw(y))
            assert fraction(ar.add(a, b)) == F(x)+F(y)
            assert fraction(ar.sub(a, b)) == F(x)-F(y)
            assert fraction(ar.mul(a, b)) == F(x)*F(y)
            assert ar.compare(a, b) == (F(x) > F(y))-(F(x) < F(y))
            pairs += 1
    dot_checks = 0
    for phase in range(4):
        a = [words[(i+phase) % len(words)] for i in range(48)]
        b = [words[(3*i+phase+1) % len(words)] for i in range(48)]
        actual = ar.dot([ar.word(raw(x)) for x in a], [ar.word(raw(x)) for x in b])
        assert fraction(actual) == sum((F(x)*F(y) for x, y in zip(a, b)), F(0))
        dot_checks += 1
    parent = bytearray(1568)
    parent[:8] = raw(float.fromhex('0x1p-1074'))
    parent[8:16] = raw(float.fromhex('0x1.fffffffffffffp+1023'))
    parent[195*8:196*8] = raw(-0.)
    changed = bytearray(parent)
    changed[:8] = raw(1.)
    changed[8:16] = raw(-float.fromhex('0x1.fffffffffffffp+1023'))
    delta = exact_delta(bytes(parent), bytes(changed), ar)
    assert fraction(delta[0]) == F(1)-F(float.fromhex('0x1p-1074'))
    assert fraction(delta[1]) == -2*F(float.fromhex('0x1.fffffffffffffp+1023'))
    assert fraction(delta[0]) != F(1.-float.fromhex('0x1p-1074'))
    assert finite_body(bytes(parent), [0.]*147, 0.) == bytes(parent)
    rejected = []

    def reject(name, function):
        try:
            function()
        except (ValueError, OverflowError):
            rejected.append(name)
        else:
            raise AssertionError('negative fixture accepted: '+name)

    reject('NaN_word', lambda: ar.word(raw(float('nan'))))
    reject('positive_Inf_word', lambda: ar.word(raw(float('inf'))))
    reject('negative_Inf_word', lambda: ar.word(raw(-float('inf'))))
    reject('short_word', lambda: ar.word(b'1234567'))
    reject('non_dyadic_bound', lambda: ar.bound('1/3'))
    reject('noncanonical_bound', lambda: ar.bound('2/4'))
    reject('short_body', lambda: exact_delta(bytes(parent[:-8]), bytes(changed), ar))
    wrong = bytearray(changed)
    wrong[195*8:196*8] = raw(0.)
    reject('protected_signed_zero', lambda: exact_delta(bytes(parent), bytes(wrong), ar))
    reject('normalization_exponent_cap', lambda: Dyadic(bit_cap=8).make(2, 8))
    reject('preoperation_bit_cap', lambda: Dyadic(bit_cap=8).add((255, 0), (1, 0)))

    hidden = [((i % 7)-3)/8 for i in range(48)]
    feature = hidden+[1.]
    changes = [((i % 11)-5)/32 for i in range(147)]
    d = [ar.word(raw(x)) for x in changes]
    response = [ar.dot([ar.word(raw(x)) for x in feature], d[49*k:49*(k+1)]) for k in range(3)]
    block_axes = [[], [[0, 1]], [[2, -1]], [[0, 1], [2, -1]], [[1, 1], [0, -1]]]
    sparse_checks = 0
    for blocks in block_axes:
        dense = [F(0)]*147
        for block, sign in blocks:
            for j, h in enumerate(feature):
                dense[49*block+j] += sign*F(h)
        expected = sum((x*F(y) for x, y in zip(dense, changes)), F(0))
        assert fraction(sparse_value(response, blocks, ar)) == expected
        sparse_checks += 1

    active = [3, 9, 11]
    multipliers = [.125, .5, 2.]
    selected, matrix, betas = {}, [], []
    for index, blocks, beta in zip(active, block_axes[1:4], [-.5, -.25, 0.]):
        selected[index] = dict(row=dict(blocks=blocks, bound=str(F(beta)), state=0,
                                       anchor=1, unsafe_action=3),
                               hidden48=struct.pack('<48d', *hidden), case_id='synthetic')
        row = [F(0)]*147
        for block, sign in blocks:
            for j, h in enumerate(feature):
                row[49*block+j] += sign*F(h)
        matrix.append(row); betas.append(F(beta))
    proposal = dict(active_indices=active, multipliers=[x.hex() for x in multipliers])
    lower, _ = dual_lower_bound(d, proposal, selected, ar)
    c = [sum((F(lam)*row[j] for lam, row in zip(multipliers, matrix)), F(0)) for j in range(147)]
    expected = sum((F(lam)*beta for lam, beta in zip(multipliers, betas)), F(0))
    expected -= sum((x*F(y) for x, y in zip(c, changes)), F(0))
    expected -= sum((x*x for x in c), F(0))/2
    assert fraction(lower) == expected
    invalid = dict(active_indices=active, multipliers=[(-.125).hex(), .5.hex(), 2.0.hex()])
    reject('negative_dual', lambda: dual_lower_bound(d, invalid, selected, ar))

    features = np.asarray([[((i+j) % 5-2)/8 for j in range(48)]+[1.] for i in range(4)])
    state_axis, positive, negative = [0, 1, 2, 3, 0, 1], [0, 3, 2, 1, 3, 0], [3, 1, 0, 2, 3, 1]
    bounds = [-.5, 0., -.25, -.125, -1., 0.]
    oracle = SparseOracle(features, state_axis, positive, negative, bounds)
    dense = []
    for index in range(6):
        row = [F(0)]*147
        for block, sign in ((positive[index], 1), (negative[index], -1)):
            if block < 3:
                for j, value in enumerate(features[state_axis[index]]):
                    row[49*block+j] += sign*F(float(value))
        actual, bound = oracle.row(index)
        assert list(map(F, map(float, actual))) == row and F(bound) == F(bounds[index])
        dense.append(row)
    for shift in range(3):
        point = np.asarray([((j+shift) % 9-4)/16 for j in range(147)])
        violations = [F(b)-sum((a*F(float(x)) for a, x in zip(row, point)), F(0))
                      for row, b in zip(dense, bounds)]
        expected_index = max(range(6), key=lambda i: (violations[i], -i))
        actual_index, violation = oracle.worst(point)
        assert actual_index == expected_index and F(violation) == violations[expected_index]

    axis_features = np.zeros((2, 49)); axis_features[:, 48] = 1.
    axis_features[:, 0] = 1.
    integration = SparseOracle(axis_features, [0, 1], [0, 1], [3, 3], [0., 0.])
    reference = np.zeros(147)
    reference[0] = reference[48] = reference[49] = reference[97] = -1.
    solved = propose(reference, integration)
    assert solved['status'] == 'FLOAT_TOLERANCE_REACHED'
    assert all(float.fromhex(x) == 0. for x in solved['point'])
    assert solved['active_indices'] == [0, 1]
    assert all(float.fromhex(x) == 1. for x in solved['multipliers'])

    program = CachedProgram(original_source)
    parameters = np.zeros(196, dtype='<f8')
    parameters[0], parameters[49], parameters[98] = .5, -.25, .125
    parameters[192:] = [0., .25, -.125, 0.]
    h = np.ones(48, dtype=np.float64)
    q, out = program.call(program.network(parameters.tobytes()), h)
    assert list(out) == [.5, 0., 0., 0.] and q == [0., .5, 0., 0., 0., 0.]
    assert first_legal(q, [True]*6) == 1
    assert first_legal([0.]*6, [False, True, True, True, True, True]) == 1
    assert program.calls_started == program.calls_completed == 1
    return dict(complete=True, binary64_word_values=len(words), ordered_arithmetic_pairs=pairs,
                independent_exact_dot48_checks=dot_checks, actual_parameter_delta_checks=2,
                sparse_block_checks=sparse_checks, independent_dense_dual_lower_bound=True,
                oracle_rows_checked=6, independent_exact_oracle_queries=3,
                active_set_closed_form_integration=solved,
                original_AST_synthetic_head_calls=1, original_AST_identity=program.identities,
                rejected= rejected, exact_arithmetic=ar.summary(), actual_model_inputs_opened=0,
                actual_model_forwards=0, neural_training_steps=0)
