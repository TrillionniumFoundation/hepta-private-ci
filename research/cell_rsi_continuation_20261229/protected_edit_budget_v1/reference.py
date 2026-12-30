"""Bounded exact whole-head editing. Mathematical reference, never adoption authority.

All columns are supplied features, including an augmented bias coordinate when used.
Y is the requested output CHANGE. No caller projector, cached rank, or tolerance is used.
"""
from dataclasses import dataclass
from fractions import Fraction
import hashlib
import json

MAX_FEATURES = 8
MAX_OUTPUTS = 4
MAX_PROTECTED_COLUMNS = 12
MAX_TARGET_COLUMNS = 8
MAX_INPUT_BITS = 128
MAX_WORK_BITS = 4096
MAX_ARITHMETIC_OPERATIONS = 100000

Matrix = tuple[tuple[Fraction, ...], ...]


class InputRejected(ValueError):
    """The caller did not supply a bounded, explicitly supported exact input."""


class WorkLimitExceeded(RuntimeError):
    """The exact computation stopped at a declared arithmetic or bit-size bound."""


@dataclass(frozen=True)
class EditResult:
    status: str
    input_sha256: str
    protected_rank: int
    free_dimension: int
    target_rank: int
    projector: Matrix
    projected_targets: Matrix
    minimum_delta: Matrix | None
    minimum_norm_squared: Fraction | None
    budget_squared: Fraction
    proposed_head: Matrix | None
    rational_arithmetic_operations: int
    maximum_work_numerator_bits: int
    maximum_work_denominator_bits: int

    @property
    def accepted(self):
        return self.status == 'ACCEPTED_EXACT_PARAMETER_BUDGET'


def _number(value):
    if type(value) is int:
        n, d = value, 1
    elif type(value) is Fraction:
        n, d = value.numerator, value.denominator
    else:
        raise InputRejected('EXACT_INT_OR_FRACTION_REQUIRED')
    if type(n) is not int or type(d) is not int or d <= 0:
        raise InputRejected('INVALID_RATIONAL_REPRESENTATION')
    if n.bit_length() > MAX_INPUT_BITS or d.bit_length() > MAX_INPUT_BITS:
        raise InputRejected('INPUT_BIT_LIMIT')
    # Reconstruct, rather than trusting mutable Fraction internals supplied by a caller.
    return Fraction(n, d)


def _sequence(value):
    if type(value) not in (list, tuple):
        raise InputRejected('BUILTIN_LIST_OR_TUPLE_REQUIRED')


def _matrix(value, rows, columns, column_limit, allow_empty_columns=False):
    _sequence(value)
    if len(value) != rows:
        raise InputRejected('ROW_DIMENSION')
    for row in value:
        _sequence(row)
        if len(row) > column_limit:
            raise InputRejected('COLUMN_DIMENSION_LIMIT')
    found = len(value[0])
    if not allow_empty_columns and found == 0:
        raise InputRejected('EMPTY_COLUMNS')
    if columns is not None and found != columns:
        raise InputRejected('COLUMN_DIMENSION')
    if any(len(row) != found for row in value):
        raise InputRejected('RAGGED_MATRIX')
    return tuple(tuple(_number(x) for x in row) for row in value)


class _Work:
    def __init__(self):
        self.operations = 0
        self.numerator_bits = 0
        self.denominator_bits = 0

    def _charge(self):
        if self.operations >= MAX_ARITHMETIC_OPERATIONS:
            raise WorkLimitExceeded('ARITHMETIC_OPERATION_LIMIT')
        self.operations += 1

    def _bound(self, value):
        n, d = value.numerator.bit_length(), value.denominator.bit_length()
        self.numerator_bits = max(self.numerator_bits, n)
        self.denominator_bits = max(self.denominator_bits, d)
        if max(n, d) > MAX_WORK_BITS:
            raise WorkLimitExceeded('INTERMEDIATE_BIT_LIMIT')
        return value

    def add(self, a, b):
        self._charge()
        return self._bound(a + b)

    def sub(self, a, b):
        self._charge()
        return self._bound(a - b)

    def mul(self, a, b):
        self._charge()
        return self._bound(a * b)

    def div(self, a, b):
        self._charge()
        if not b:
            raise ArithmeticError('UNEXPECTED_ZERO_PIVOT')
        return self._bound(a / b)


def _zeros(rows, columns):
    return tuple(tuple(Fraction(0) for _ in range(columns)) for _ in range(rows))


def _identity(size):
    return tuple(tuple(Fraction(i == j) for j in range(size)) for i in range(size))


def _transpose(a):
    return tuple(tuple(row[j] for row in a) for j in range(len(a[0])))


def _multiply(a, b, work):
    inner, columns = len(b), len(b[0])
    if any(len(row) != inner for row in a):
        raise ArithmeticError('INTERNAL_PRODUCT_SHAPE')
    result = []
    for row in a:
        output = []
        for j in range(columns):
            value = Fraction(0)
            for k in range(inner):
                value = work.add(value, work.mul(row[k], b[k][j]))
            output.append(value)
        result.append(tuple(output))
    return tuple(result)


def _rref(a, columns, rhs, work):
    """Reduce only coefficient columns; carry all output right-hand sides."""
    augmented = [list(row) + list(right) for row, right in zip(a, rhs)]
    if not augmented:
        return (), (), 0
    total = len(augmented[0])
    rank = 0
    for column in range(columns):
        pivot = next((i for i in range(rank, len(augmented)) if augmented[i][column]), None)
        if pivot is None:
            continue
        augmented[rank], augmented[pivot] = augmented[pivot], augmented[rank]
        divisor = augmented[rank][column]
        for j in range(column, total):
            augmented[rank][j] = work.div(augmented[rank][j], divisor)
        for i in range(len(augmented)):
            if i == rank or not augmented[i][column]:
                continue
            factor = augmented[i][column]
            for j in range(column, total):
                augmented[i][j] = work.sub(augmented[i][j], work.mul(factor, augmented[rank][j]))
        rank += 1
        if rank == len(augmented):
            break
    return (tuple(tuple(row[:columns]) for row in augmented),
            tuple(tuple(row[columns:]) for row in augmented), rank)


def _inverse(a, work):
    size = len(a)
    left, right, rank = _rref(a, size, _identity(size), work)
    if rank != size or left != _identity(size):
        raise ArithmeticError('SINGULAR_INTERNAL_GRAM_MATRIX')
    return right


def _projector(f, p, work):
    columns = _transpose(f)
    basis, _, rank = _rref(columns, p, tuple(() for _ in columns), work)
    if rank == 0:
        return _identity(p), 0
    if rank == p:
        return _zeros(p, p), rank
    basis = basis[:rank]
    bt = _transpose(basis)
    gram_inverse = _inverse(_multiply(basis, bt, work), work)
    protected = _multiply(_multiply(bt, gram_inverse, work), basis, work)
    identity = _identity(p)
    projection = tuple(tuple(work.sub(identity[i][j], protected[i][j]) for j in range(p)) for i in range(p))
    return projection, rank


def _input_identity(f, x, y, old_head, budget):
    def matrix(a):
        return [[[str(v.numerator), str(v.denominator)] for v in row] for row in a]
    payload = {'schema': 'hepta.whole-head.exact-edit-input.v1',
               'scope': 'all head coordinates editable, including any augmented bias',
               'F': matrix(f), 'X': matrix(x), 'Y_output_change': matrix(y),
               'old_head': matrix(old_head),
               'frobenius_parameter_budget': [str(budget.numerator), str(budget.denominator)]}
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(',', ':')).encode()).hexdigest()


def edit_head(*, F, X, Y, old_head, budget):
    """Compute the unique exact minimum-norm whole-head delta, then apply B >= 0.

    F: p by k protected features; X: p by q target features.
    Y: m by q requested output shifts; old_head: m by p exact parameters.
    No masks/factorization, storage rounding, state dynamics, or authority are inferred.
    Invalid/oversized input and bounded-work exhaustion raise before a result is returned.
    A rejected target/budget result never contains a proposed successor head.
    """
    _sequence(old_head)
    if not 1 <= len(old_head) <= MAX_OUTPUTS:
        raise InputRejected('OUTPUT_DIMENSION_LIMIT')
    _sequence(old_head[0])
    p, m = len(old_head[0]), len(old_head)
    if not 1 <= p <= MAX_FEATURES:
        raise InputRejected('FEATURE_DIMENSION_LIMIT')
    old = _matrix(old_head, m, p, MAX_FEATURES)
    f = _matrix(F, p, None, MAX_PROTECTED_COLUMNS, allow_empty_columns=True)
    x = _matrix(X, p, None, MAX_TARGET_COLUMNS)
    y = _matrix(Y, m, len(x[0]), MAX_TARGET_COLUMNS)
    b = _number(budget)
    if b < 0:
        raise InputRejected('NEGATIVE_PARAMETER_BUDGET')
    identity = _input_identity(f, x, y, old, b)
    work = _Work()
    for a in (f, x, y, old):
        for row in a:
            for value in row:
                work._bound(value)
    work._bound(b)
    budget_squared = work.mul(b, b)
    projection, protected_rank = _projector(f, p, work)
    if projection != _transpose(projection) or _multiply(projection, projection, work) != projection:
        raise ArithmeticError('PROJECTOR_SYMMETRY_OR_IDEMPOTENCE')
    if _multiply(projection, f, work) != _zeros(p, len(f[0])):
        raise ArithmeticError('PROJECTOR_PROTECTION')
    z = _multiply(projection, x, work)
    reduced, right, target_rank = _rref(_transpose(z), p, _transpose(y), work)

    def result(status, delta=None, norm_squared=None, proposed=None):
        return EditResult(status, identity, protected_rank, p - protected_rank, target_rank,
                          projection, z, delta, norm_squared, budget_squared, proposed,
                          work.operations, work.numerator_bits, work.denominator_bits)

    if any(any(row) for row in right[target_rank:]):
        return result('REJECTED_INCOMPATIBLE_TARGETS')
    if target_rank == 0:
        delta = _zeros(m, p)
    else:
        basis, targets = reduced[:target_rank], right[:target_rank]
        bt = _transpose(basis)
        coefficients = _multiply(_inverse(_multiply(basis, bt, work), work), targets, work)
        delta = _transpose(_multiply(bt, coefficients, work))
    if _multiply(delta, f, work) != _zeros(m, len(f[0])) or _multiply(delta, x, work) != y:
        raise ArithmeticError('MINIMUM_EDIT_CONSTRAINT_RECHECK')
    if _multiply(delta, projection, work) != delta:
        raise ArithmeticError('MINIMUM_EDIT_LEGAL_SPACE')
    norm_squared = Fraction(0)
    for row in delta:
        for value in row:
            norm_squared = work.add(norm_squared, work.mul(value, value))
    if norm_squared > budget_squared:
        return result('REJECTED_PARAMETER_BUDGET', delta, norm_squared)
    proposed = tuple(tuple(work.add(old[i][j], delta[i][j]) for j in range(p)) for i in range(m))
    effective = tuple(tuple(work.sub(proposed[i][j], old[i][j]) for j in range(p)) for i in range(m))
    if effective != delta:
        raise ArithmeticError('EXACT_SUCCESSOR_DELTA_RECHECK')
    return result('ACCEPTED_EXACT_PARAMETER_BUDGET', delta, norm_squared, proposed)
