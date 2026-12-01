"""One frozen exact equality projection, followed by complete represented checks.

Pure rational kernel: no I/O, random numbers, NumPy, numerical solver, model or
DP. The original adapter must authenticate all frozen whole files and enforce
657 x 147 and the old positive-lambda support. Smaller dimensions are solely
for public manufactured controls. Returned vectors are private for originals.
"""
from fractions import Fraction as F
import hashlib
import struct
import inner_primal as RN

MAX_ROWS, MAX_COLS, MAX_SUPPORT = 657, 147, 48
MAX_BITS, MAX_PRIMITIVES = 16384, 2000000
TEMPORARY_BITS = 3 * MAX_BITS + 8
TAU, U, HALF_ETA = F(1, 1 << 52), F(1, 1 << 53), F(1, 1 << 1075)
MAX_FINITE = F(((1 << 53) - 1) << 971)
SUPPORT = (5, 12, 24, 35, 36, 37, 38, 71, 76, 91, 115, 147, 168, 180,
           196, 219, 238, 261, 280, 290, 291, 311, 338, 352, 358, 369,
           386, 439, 449, 454, 459, 466, 487, 507, 509, 517, 527, 542,
           567, 577, 587, 588, 591, 596, 614, 625, 637, 643)
NO_BUDGET = lambda: None


class ArithmeticLimit(RuntimeError):
    """A fixed computational cap, never an infeasibility certificate."""


class Arithmetic:
    """Count rational add/subtract/multiply/divide; retain bounded fractions.

    Integer work inside Fraction/gcd/comparison and RN64 is not an operation
    count claimed here. The process CPU/wall owner must charge all such work.
    Public controls may lower caps; raising the frozen caps is rejected.
    """
    def __init__(self, work, budget=NO_BUDGET, *, bit_cap=MAX_BITS,
                 primitive_cap=MAX_PRIMITIVES):
        if type(work) is not dict or work or not callable(budget):
            raise ValueError('empty work map and cooperative budget required')
        if (type(bit_cap) is not int or not 1 <= bit_cap <= MAX_BITS or
                type(primitive_cap) is not int or not 1 <= primitive_cap <= MAX_PRIMITIVES):
            raise ValueError('frozen limits may only be lowered in controls')
        self.work, self.budget = work, budget
        self.bit_cap, self.primitive_cap = bit_cap, primitive_cap
        work.update(primitive_attempts=0, primitives_completed=0,
                    primitive_cap_refusals=0, input_values_checked=0,
                    maximum_retained_bits=0)

    def checked(self, value):
        if type(value) not in (int, F):
            raise TypeError('only exact Fraction or int input; no float/bool')
        v = F(value)
        bits = max(abs(v.numerator).bit_length(), v.denominator.bit_length())
        if bits > self.bit_cap:
            self.work['rejected_retained_bits'] = bits
            raise ArithmeticLimit('retained rational bits')
        self.work['maximum_retained_bits'] = max(self.work['maximum_retained_bits'], bits)
        return v

    def input(self, value):
        self.work['input_values_checked'] += 1
        if self.work['input_values_checked'] % 128 == 0:
            self.budget()
        return self.checked(value)

    def operation(self, op, a, b):
        self.work['primitive_attempts'] += 1
        if self.work['primitive_attempts'] > self.primitive_cap:
            self.work['primitive_cap_refusals'] += 1
            raise ArithmeticLimit('rational primitive cap')
        if self.work['primitive_attempts'] % 128 == 1:
            self.budget()
        a, b = self.checked(a), self.checked(b)
        if op == 'add':
            value = a + b
        elif op == 'sub':
            value = a - b
        elif op == 'mul':
            value = a * b
        elif op == 'div':
            value = a / b
        else:
            raise ValueError('unknown rational operation')
        value = self.checked(value)
        self.work['primitives_completed'] += 1
        return value

    def add(self, a, b):
        return self.operation('add', a, b)

    def sub(self, a, b):
        return self.operation('sub', a, b)

    def mul(self, a, b):
        return self.operation('mul', a, b)

    def div(self, a, b):
        return self.operation('div', a, b)

    def total(self, values):
        total = F(0)
        for v in values:
            total = self.add(total, v)
        return total

    def dot(self, left, right):
        if len(left) != len(right):
            raise ValueError('dot lengths differ')
        return self.total(self.mul(a, b) for a, b in zip(left, right))


def reduce_gram(gram, residual, arithmetic, audit):
    """Exact deterministic RREF of [G|r|I]; no tolerance or alternative pivot."""
    m = len(gram)
    if not 1 <= m <= MAX_SUPPORT or len(residual) != m:
        raise ValueError('bounded Gram dimensions')
    if any(len(row) != m for row in gram):
        raise ValueError('square Gram required')
    z0, one = F(0), F(1)
    rows = [list(row) + [residual[i]] + [one if i == j else z0 for j in range(m)]
            for i, row in enumerate(gram)]
    audit.update(pivots=[], completed_pivot_columns=0,
                 temporary_reduced_matrix_not_retained=True)
    pivot_row = 0
    for col in range(m):
        arithmetic.budget()
        chosen = next((i for i in range(pivot_row, m) if rows[i][col] != 0), None)
        if chosen is None:
            continue
        rows[pivot_row], rows[chosen] = rows[chosen], rows[pivot_row]
        divisor = rows[pivot_row][col]
        rows[pivot_row] = [arithmetic.div(v, divisor) for v in rows[pivot_row]]
        for i in range(m):
            if i == pivot_row or rows[i][col] == 0:
                continue
            factor = rows[i][col]
            rows[i] = [arithmetic.sub(v, arithmetic.mul(factor, p))
                       for v, p in zip(rows[i], rows[pivot_row])]
            arithmetic.budget()
        audit['pivots'].append(col)
        audit['completed_pivot_columns'] += 1
        pivot_row += 1
    bad = next((i for i, row in enumerate(rows)
                if all(v == 0 for v in row[:m]) and row[m] != 0), None)
    if bad is not None:
        rhs = rows[bad][m]
        direction = F(1) if rhs > 0 else F(-1)
        witness = tuple(arithmetic.mul(direction, v) for v in rows[bad][m+1:])
        audit.update(rank=pivot_row, compatible=False, first_inconsistent_row=bad,
                     equality_witness=witness,
                     oriented_reduced_rhs=arithmetic.mul(direction, rhs))
        return None
    y = [z0] * m
    for i, col in enumerate(audit['pivots']):
        y[col] = rows[i][m]
    audit.update(rank=pivot_row, compatible=True,
                 free_columns_zero=[j for j in range(m) if j not in audit['pivots']],
                 equality_coefficients=tuple(y))
    return tuple(y)


def anchored_equalities(selected, targets, point, arithmetic, audit):
    """One equality projection nearest point. New y is not the old dual."""
    m, d = len(selected), len(point)
    if not 1 <= m <= MAX_SUPPORT or not 1 <= d <= MAX_COLS:
        raise ValueError('bounded equality dimensions')
    if len(targets) != m or any(len(row) != d for row in selected):
        raise ValueError('equality dimension mismatch')
    audit.update(status='STARTED', gram_upper=[], residual=[], correction=[],
                 proposed_delta=[], equalities_verified=0, reduction={})
    gram = [[F(0)] * m for _ in range(m)]
    for i in range(m):
        for j in range(i, m):
            value = arithmetic.dot(selected[i], selected[j])
            gram[i][j] = gram[j][i] = value
            audit['gram_upper'].append(value)
        arithmetic.budget()
    for a, c in zip(selected, targets):
        audit['residual'].append(arithmetic.sub(c, arithmetic.dot(a, point)))
    y = reduce_gram(gram, audit['residual'], arithmetic, audit['reduction'])
    if y is None:
        z = audit['reduction']['equality_witness']
        transposed = tuple(arithmetic.dot(z, [selected[i][j] for i in range(m)])
                           for j in range(d))
        zr = arithmetic.dot(z, audit['residual'])
        if any(transposed) or zr <= 0 or zr != audit['reduction']['oriented_reduced_rhs']:
            raise ArithmeticError('inconsistent-equality witness failed exact verification')
        audit.update(status='INCOMPATIBLE_EQUALITIES', witness_transpose=transposed,
                     witness_residual_product=zr)
        return None
    for j in range(d):
        h = arithmetic.dot(y, [selected[i][j] for i in range(m)])
        audit['correction'].append(h)
        audit['proposed_delta'].append(arithmetic.add(point[j], h))
    delta = tuple(audit['proposed_delta'])
    for a, c in zip(selected, targets):
        if arithmetic.dot(a, delta) != c:
            raise ArithmeticError('projected equality failed exact verification')
        audit['equalities_verified'] += 1
    arithmetic.budget()
    audit['status'] = 'RETURNED'
    return delta


def represent_direct(parent, delta, arithmetic, audit):
    """Round final Q directly, once; preserve old RN64's 8192-bit gate."""
    if len(parent) != len(delta) or not 1 <= len(parent) <= MAX_COLS:
        raise ValueError('bounded direct representation dimension')
    audit.update(words=[], represented_delta=[], attempts=0, completed=0)
    for q, change in zip(parent, delta):
        audit['attempts'] += 1
        exact_final = arithmetic.add(q, change)
        word = RN.round_binary64(exact_final, negative_zero=False)
        # RN rejects nonfinite outputs. rational_word also independently checks.
        represented = arithmetic.sub(RN.rational_word(word), q)
        audit['words'].append(word)
        audit['represented_delta'].append(represented)
        audit['completed'] += 1
        arithmetic.budget()
    return tuple(audit['represented_delta'])


def domain(vector, B0, R02, arithmetic):
    norm2 = arithmetic.dot(vector, vector)
    maximum = max(map(abs, vector))
    return {'norm_squared': norm2, 'maximum_absolute_coordinate': maximum,
            'within_original_l2_ball': norm2 <= R02,
            'within_B0_l2_ball': norm2 <= arithmetic.mul(B0, B0),
            'within_B0_coordinate_box': maximum <= B0}


def project(matrix, inner, outer, parent, point, support, *, budget=NO_BUDGET,
            audit=None, bit_cap=MAX_BITS, primitive_cap=MAX_PRIMITIVES):
    """Frozen anchored proposal and exact raw/final-word checks, at most once.

    COMPLETE is not acceptance. An incompatible equality system or a rejected
    represented vector is a legitimate result, never a reason to change S/tau.
    Failure leaves caller-owned exact prefix; all original vectors stay intact.
    """
    if audit is None:
        audit = {}
    if type(audit) is not dict or audit:
        raise ValueError('empty caller-owned audit required')
    audit.update(status='STARTED', phase='INPUTS', arithmetic={},
                 equality_projection_attempts=0, proposed_vectors_completed=0,
                 rows_completed=0, raw_slacks=[], represented_slacks=[])
    try:
        op = Arithmetic(audit['arithmetic'], budget, bit_cap=bit_cap, primitive_cap=primitive_cap)
        op.budget()
        n, d = len(matrix), len(parent)
        if not 1 <= n <= MAX_ROWS or not 1 <= d <= MAX_COLS:
            raise ValueError('bounded matrix dimensions')
        if len(inner) != n or len(outer) != n or len(point) != d:
            raise ValueError('full vectors required')
        if any(len(row) != d for row in matrix):
            raise ValueError('full rectangular matrix required')
        if (type(support) not in (tuple, list) or not 1 <= len(support) <= MAX_SUPPORT or
                any(type(i) is not int or not 0 <= i < n for i in support) or
                list(support) != sorted(set(support))):
            raise ValueError('ordered unique bounded support')
        A = tuple(tuple(op.input(v) for v in row) for row in matrix)
        bi, bo = tuple(map(op.input, inner)), tuple(map(op.input, outer))
        q0, p = tuple(map(op.input, parent)), tuple(map(op.input, point))
        if any(lo > hi for lo, hi in zip(bo, bi)):
            raise ValueError('outer RHS must not exceed inner RHS')
        B0 = op.div(op.total(abs(v) for v in q0), F(2))
        R02 = op.div(op.dot(q0, q0), F(4))
        e = tuple(op.add(op.mul(U, op.add(abs(q), B0)), HALF_ETA) for q in q0)
        selected = tuple(A[i] for i in support)
        audit.update(phase='TARGETS', B0=B0, original_radius_squared=R02,
                     coordinate_rounding_bounds=e, support=tuple(support),
                     row_scales=[], row_rounding_guards=[], targets=[], equalities={})
        for i, a in zip(support, selected):
            scale, omega = op.total(map(abs, a)), op.dot(tuple(map(abs, a)), e)
            c = op.add(op.add(bi[i], omega), op.mul(TAU, scale))
            audit['row_scales'].append(scale)
            audit['row_rounding_guards'].append(omega)
            audit['targets'].append(c)
        audit.update(phase='EQUALITY_PROJECTION', equality_projection_attempts=1)
        delta = anchored_equalities(selected, audit['targets'], p, op, audit['equalities'])
        if delta is None:
            z = audit['equalities']['reduction']['equality_witness']
            nonnegative = all(v >= 0 for v in z)
            dots = {'strengthened_targets': op.dot(z, audit['targets']),
                    'original_inner': op.dot(z, [bi[i] for i in support]),
                    'original_outer': op.dot(z, [bo[i] for i in support])}
            if dots['strengthened_targets'] != audit['equalities']['witness_residual_product']:
                raise ArithmeticError('equality-witness target binding')
            out = {'schema': 'hepta-fixed48-anchored-projection-core-v1',
                   'status': 'COMPLETE_INCOMPATIBLE_EQUALITIES', 'accepted': False,
                   'rank': audit['equalities']['reduction']['rank'],
                   'nonnegative_witness': nonnegative, 'witness_products': dots,
                   'strengthened_inequality_farkas': nonnegative and dots['strengthened_targets'] > 0,
                   'original_inner_farkas': nonnegative and dots['original_inner'] > 0,
                   'original_outer_farkas': nonnegative and dots['original_outer'] > 0,
                   'global_model_infeasibility_claim': False, 'new_final_words': 0}
        else:
            audit.update(phase='REPRESENTATION', proposed_vectors_completed=1, representation={})
            represented = represent_direct(q0, delta, op, audit['representation'])
            finite_bounds = [op.add(abs(q), B0) <= MAX_FINITE for q in q0]
            raw_domain, word_domain = domain(delta, B0, R02, op), domain(represented, B0, R02, op)
            applicability = raw_domain['within_B0_coordinate_box'] and all(finite_bounds)
            tightened = all(abs(v) <= op.sub(B0, bound) for v, bound in zip(delta, e))
            actual_rounding_errors = tuple(abs(op.sub(a, b)) for a, b in zip(represented, delta))
            if applicability and any(a > b for a, b in zip(actual_rounding_errors, e)):
                raise ArithmeticError('applicable RN error bound failed')
            audit.update(phase='ALL_ROWS', rounding_guard_applicable=applicability,
                         tightened_coordinate_guard=tightened,
                         actual_rounding_errors=actual_rounding_errors)
            for a, bound in zip(A, bi):
                op.budget()
                audit['raw_slacks'].append(op.sub(op.dot(a, delta), bound))
                audit['represented_slacks'].append(op.sub(op.dot(a, represented), bound))
                audit['rows_completed'] += 1
            raw_negative = tuple(i for i, v in enumerate(audit['raw_slacks']) if v < 0)
            represented_negative = tuple(i for i, v in enumerate(audit['represented_slacks']) if v < 0)
            word_bytes = struct.pack('<' + 'Q' * d, *audit['representation']['words'])
            accepted = not represented_negative and word_domain['within_B0_coordinate_box']
            out = {'schema': 'hepta-fixed48-anchored-projection-core-v1',
                   'status': 'COMPLETE', 'accepted': accepted,
                   'rows': n, 'columns': d, 'rank': audit['equalities']['reduction']['rank'],
                   'raw_delta': {**raw_domain, 'negative_rows': raw_negative,
                                 'minimum_slack': min(audit['raw_slacks'])},
                   'represented_delta': {**word_domain, 'negative_rows': represented_negative,
                                         'minimum_slack': min(audit['represented_slacks'])},
                   'rounding_guard_applicable': applicability,
                   'tightened_coordinate_guard': tightened,
                   'original_ball_accepted': not represented_negative and word_domain['within_original_l2_ball'],
                   'B0_l2_accepted': not represented_negative and word_domain['within_B0_l2_ball'],
                   'new_final_words': d,
                   'represented_Q': word_bytes,
                   'represented_Q_sha256': hashlib.sha256(word_bytes).hexdigest(),
                   'source_implication_requires_original_enclosure_premises': True,
                   'full_checkpoint_builds': 0, 'model_parameter_applications': 0,
                   'model_or_DP_calls': 0, 'numerical_QP_or_LP_calls': 0,
                   'candidate_quality_claim': False, 'global_model_infeasibility_claim': False}
        op.budget()
        audit.update(status='RETURNED', phase='RETURNED')
        return out
    except BaseException as exc:
        audit.update(status='FAILED_PREFIX', error_type=type(exc).__name__)
        raise


def original_project(matrix, inner, outer, parent, point, multipliers, *, budget, audit):
    """Dimensions/support gate, additional to the future whole-file adapter."""
    if len(matrix) != MAX_ROWS or len(parent) != MAX_COLS or len(multipliers) != MAX_ROWS:
        raise ValueError('original 657 x 147 required')
    if any(type(x) not in (int, F) or x < 0 for x in multipliers):
        raise ValueError('complete original nonnegative exact multipliers required')
    if tuple(i for i, x in enumerate(multipliers) if x > 0) != SUPPORT:
        raise ValueError('fixed old 48-row support mismatch')
    return project(matrix, inner, outer, parent, point, SUPPORT, budget=budget, audit=audit)
