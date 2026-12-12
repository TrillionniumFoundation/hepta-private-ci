"""Exact research reference for a frozen-feature distributed ridge readout.

This is an in-memory algebra/protocol qualifier, not a native Hepta trainer,
authenticated data ingress, persistent consensus ledger, or privacy mechanism.
All arithmetic concerns the declared rational rows, not unquantized real data.
"""
from dataclasses import dataclass
from fractions import Fraction as F
import hashlib
import json

SCHEMA = 'hepta.fixed-feature-statistics.reference.v2'
MAX_DIM = 16
MAX_ROWS = 4096


def need(ok, why):
    if not ok:
        raise ValueError(why)


def rational(x, *, input_bound=True):
    need(type(x) in (int, str, F), 'EXACT_RATIONAL_REQUIRED')
    q = F(x)
    if input_bound:
        need(abs(q.numerator) <= 10**18 and q.denominator <= 10**18, 'INPUT_RATIONAL_BOUND')
    return q


def mat(rows, *, input_bound=True):
    need(type(rows) in (list, tuple) and 0 < len(rows) <= MAX_ROWS, 'ROW_BOUND')
    n = len(rows[0])
    need(0 < n <= MAX_DIM, 'COLUMN_BOUND')
    need(all(type(r) in (list, tuple) and len(r) == n for r in rows), 'RECTANGULAR')
    return tuple(tuple(rational(x, input_bound=input_bound) for x in row) for row in rows)


def transpose(a):
    return tuple(zip(*a))


def mul(a, b):
    need(len(a[0]) == len(b), 'PRODUCT_SHAPE')
    return tuple(tuple(sum((x*y for x, y in zip(row, col)), F(0)) for col in transpose(b)) for row in a)


def add(a, b):
    need(len(a) == len(b) and len(a[0]) == len(b[0]), 'ADD_SHAPE')
    return tuple(tuple(x+y for x, y in zip(ar, br)) for ar, br in zip(a, b))


def scale(a, q):
    return tuple(tuple(q*x for x in row) for row in a)


def trace(a):
    need(len(a) == len(a[0]), 'TRACE_SHAPE')
    return sum((a[i][i] for i in range(len(a))), F(0))


def norm2(a):
    return sum((x*x for row in a for x in row), F(0))


def solve(a, b):
    n = len(a)
    need(n == len(a[0]) == len(b), 'SOLVE_SHAPE')
    width = len(b[0])
    work = [list(ar) + list(br) for ar, br in zip(a, b)]
    for j in range(n):
        k = next((i for i in range(j, n) if work[i][j]), None)
        need(k is not None, 'SINGULAR_SYSTEM')
        work[j], work[k] = work[k], work[j]
        q = work[j][j]
        work[j] = [x/q for x in work[j]]
        for i in range(n):
            if i != j:
                q = work[i][j]
                work[i] = [x-q*y for x, y in zip(work[i], work[j])]
    result = tuple(tuple(row[n:n+width]) for row in work)
    need(mul(a, result) == b, 'EXACT_RESIDUAL')
    return result


def psd_rank(a):
    """Exact rank for a PSD matrix; None for a failed necessary PSD check."""
    if not a or len(a) != len(a[0]) or transpose(a) != a:
        return None
    work = [list(row) for row in a]
    rank = 0
    while work:
        n = len(work)
        if any(work[i][i] < 0 for i in range(n)):
            return None
        k = next((i for i in range(n) if work[i][i] > 0), None)
        if k is None:
            return None if any(x for row in work for x in row) else rank
        order = [k] + [i for i in range(n) if i != k]
        work = [[work[i][j] for j in order] for i in order]
        pivot = work[0][0]
        work = [[work[i][j] - work[i][0]*work[0][j]/pivot for j in range(1, n)]
                for i in range(1, n)]
        rank += 1
    return rank


def is_psd(a):
    return psd_rank(a) is not None


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def matrix_json(a):
    return [[str(x) for x in row] for row in a]


def coordinate_contract(*, encoder_sha256, feature_schema_sha256, output_schema_sha256,
                        scope, feature_dim, output_dim, ridge_lambda):
    for h in (encoder_sha256, feature_schema_sha256, output_schema_sha256):
        need(type(h) is str and len(h) == 64 and all(c in '0123456789abcdef' for c in h), 'SHA256')
    need(type(scope) is str and 0 < len(scope) <= 256, 'SCOPE')
    need(type(feature_dim) is int and type(output_dim) is int
         and 1 <= feature_dim <= MAX_DIM and 1 <= output_dim <= MAX_DIM, 'DIMENSIONS')
    lam = rational(ridge_lambda)
    need(lam > 0, 'POSITIVE_RIDGE')
    return {'schema': SCHEMA, 'encoder_sha256': encoder_sha256,
            'feature_schema_sha256': feature_schema_sha256, 'output_schema_sha256': output_schema_sha256,
            'scope': scope, 'feature_dim': feature_dim, 'output_dim': output_dim,
            'ridge_lambda': str(lam), 'objective': 'mean-over-rows-sum-over-outputs-squared-error-plus-lambda-frobenius',
            'numeric_semantics': 'declared-exact-rationals', 'data_authentication_claimed': False}


def validate_contract(contract):
    need(type(contract) is dict, 'CONTRACT_OBJECT')
    keys = ('encoder_sha256', 'feature_schema_sha256', 'output_schema_sha256',
            'scope', 'feature_dim', 'output_dim', 'ridge_lambda')
    need(all(k in contract for k in keys), 'CONTRACT_FIELDS')
    expected = coordinate_contract(**{k: contract[k] for k in keys})
    need(canonical(contract) == canonical(expected), 'CANONICAL_CONTRACT_REQUIRED')


@dataclass(frozen=True)
class Batch:
    contract_sha256: str
    batch_key: str
    sample_ids: tuple[str, ...]
    n: int
    g: tuple
    h: tuple
    yy: tuple

    def payload(self):
        return {'contract_sha256': self.contract_sha256, 'batch_key': self.batch_key,
                'sample_ids': list(self.sample_ids), 'n': self.n,
                'g': matrix_json(self.g), 'h': matrix_json(self.h), 'yy': matrix_json(self.yy)}

    @property
    def sha256(self):
        return digest(self.payload())


def from_rows(contract, batch_key, sample_ids, x, y):
    validate_contract(contract)
    x, y = mat(x), mat(y)
    need(len(x) == len(y), 'X_Y_ROWS')
    need(len(x[0]) == contract['feature_dim'] and len(y[0]) == contract['output_dim'], 'CONTRACT_SHAPE')
    result = Batch(digest(contract), batch_key, tuple(sample_ids), len(x),
                   mul(transpose(x), x), mul(transpose(x), y), mul(transpose(y), y))
    validate(result, contract)
    return result


def validate(batch, contract):
    validate_contract(contract)
    need(type(batch) is Batch and type(batch.sample_ids) is tuple
         and all(type(a) is tuple and all(type(r) is tuple for r in a)
                 for a in (batch.g, batch.h, batch.yy)), 'IMMUTABLE_BATCH_FORMAT')
    need(batch.contract_sha256 == digest(contract), 'COORDINATE_OR_OBJECTIVE_CONTRACT_MISMATCH')
    need(type(batch.batch_key) is str and 0 < len(batch.batch_key) <= 256, 'BATCH_KEY')
    need(type(batch.n) is int and 1 <= batch.n <= MAX_ROWS, 'BATCH_ROWS')
    need(len(batch.sample_ids) == batch.n and len(set(batch.sample_ids)) == batch.n, 'UNIQUE_DECLARED_SAMPLE_IDS')
    need(all(type(s) is str and 0 < len(s) <= 256 for s in batch.sample_ids), 'SAMPLE_ID')
    d, m = contract['feature_dim'], contract['output_dim']
    need(len(batch.g) == d and all(len(r) == d for r in batch.g)
         and len(batch.h) == d and all(len(r) == m for r in batch.h)
         and len(batch.yy) == m and all(len(r) == m for r in batch.yy), 'STATISTICS_SHAPES')
    need(all(type(v) is F for a in (batch.g, batch.h, batch.yy) for r in a for v in r), 'EXACT_STATISTICS')
    # Necessary moment checks only: neither rational-row realizability nor
    # the origin, truth, independence or authenticity of any rows is certified.
    joint = tuple(batch.g[i] + batch.h[i] for i in range(d)) + tuple(
        tuple(batch.h[i][j] for i in range(d)) + batch.yy[j] for j in range(m))
    rank = psd_rank(joint)
    need(rank is not None, 'JOINT_SECOND_MOMENTS_NOT_PSD')
    need(rank <= batch.n, 'MOMENT_RANK_EXCEEDS_DECLARED_ROWS')


class Ledger:
    """In-memory reference; batch retries are idempotent, declared overlap refused."""
    def __init__(self, contract):
        validate_contract(contract)
        self._contract_bytes = canonical(contract)
        self.contract = json.loads(self._contract_bytes)
        self.batches = {}

    def _guard(self):
        need(canonical(self.contract) == self._contract_bytes, 'CONTRACT_CHANGED')

    def add(self, batch):
        self._guard()
        validate(batch, self.contract)
        old = self.batches.get(batch.batch_key)
        if old is not None:
            need(old.sha256 == batch.sha256, 'BATCH_KEY_CONTENT_CONFLICT')
            return 'IDEMPOTENT_RETRY'
        present = {s for b in self.batches.values() for s in b.sample_ids}
        need(not present.intersection(batch.sample_ids), 'DECLARED_SAMPLE_OVERLAP')
        need(sum(b.n for b in self.batches.values()) + batch.n <= MAX_ROWS, 'AGGREGATE_ROW_BOUND')
        self.batches[batch.batch_key] = batch
        return 'ADDED'

    def retract(self, batch_key, expected_sha256):
        self._guard()
        need(batch_key in self.batches and self.batches[batch_key].sha256 == expected_sha256,
             'EXACT_RETRACTION_IDENTITY')
        del self.batches[batch_key]

    def totals(self):
        self._guard()
        rows = [self.batches[k] for k in sorted(self.batches)]
        need(rows, 'NO_ROWS')
        d, m = self.contract['feature_dim'], self.contract['output_dim']
        zero = lambda r, c: tuple(tuple(F(0) for _ in range(c)) for _ in range(r))
        g, h, yy = zero(d, d), zero(d, m), zero(m, m)
        for b in rows:
            validate(b, self.contract)
            g, h, yy = add(g, b.g), add(h, b.h), add(yy, b.yy)
        return {'n': sum(b.n for b in rows), 'g': g, 'h': h, 'yy': yy}

    def normal_equation(self):
        t = self.totals()
        d = self.contract['feature_dim']
        lam = F(self.contract['ridge_lambda'])
        a = tuple(tuple(t['g'][i][j]/t['n'] + (lam if i == j else 0)
                        for j in range(d)) for i in range(d))
        return a, scale(t['h'], F(1, t['n']))

    def fit(self):
        return solve(*self.normal_equation())

    def objective(self, w):
        a, b = self.normal_equation()
        t = self.totals()
        return trace(mul(transpose(w), mul(a, w))) - 2*trace(mul(transpose(w), b)) + trace(t['yy'])/t['n']

    def certificate(self, w):
        """No optimizer or linear solve: bound objective suboptimality from residual."""
        # Solving bounded rational inputs can produce larger denominators.
        # Candidate arithmetic has no adversarial bit-cost bound in this reference.
        w = mat(w, input_bound=False)
        need(len(w) == self.contract['feature_dim'] and len(w[0]) == self.contract['output_dim'], 'WEIGHT_SHAPE')
        a, b = self.normal_equation()
        r = add(mul(a, w), scale(b, F(-1)))
        bound = norm2(r)/F(self.contract['ridge_lambda'])
        return {'contract_sha256': digest(self.contract), 'n_declared_rows': self.totals()['n'],
                'exact_normal_equation': bound == 0, 'residual_squared_frobenius': str(norm2(r)),
                'empirical_objective_gap_upper_bound': str(bound),
                'residual': matrix_json(r), 'certificate_uses_linear_solve': False,
                'rational_row_realizability_claim': False,
                'population_or_new_capability_claim': False, 'data_authentication_claim': False}
