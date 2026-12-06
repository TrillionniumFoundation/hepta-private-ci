"""Same exact statistic claim, checked directly over the integers.

Inputs and expected commitments remain verifier-owned. This is a research
verifier, not an issuer, production transport, or authorization service.
"""
import importlib.util
from itertools import combinations
from pathlib import Path
import secrets

_PATH = Path(__file__).resolve().parent.parent/'deepafl_stat_relation_20261206_f0372/relation.py'
_SPEC = importlib.util.spec_from_file_location('frozen_stat_relation', _PATH)
base = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(base)

DOMAIN = 'hepta.research.integer-stat-check.v1'
CHALLENGE_SIZE = 1 << 32
ROUNDS = 2


def draw_challenge(p, batch_digest):
    return {'schema': DOMAIN, 'batch_commitment': batch_digest,
        'input_commitment': p['input_commitment'], 'coordinate_cardinality': CHALLENGE_SIZE,
        'source': 'local secrets.randbits after durable commitment; no deployed beacon',
        'vectors': [[secrets.randbits(32) for _ in range(p['r']+p['c'])] for _ in range(ROUNDS)]}


def validate_challenge(p, challenge, batch_digest):
    if (challenge.get('schema') != DOMAIN or challenge.get('batch_commitment') != batch_digest
            or challenge.get('input_commitment') != p['input_commitment']
            or challenge.get('coordinate_cardinality') != CHALLENGE_SIZE):
        raise ValueError('integer challenge identity mismatch')
    vectors = challenge.get('vectors')
    if not isinstance(vectors, list) or len(vectors) != ROUNDS:
        raise ValueError('integer challenge round count')
    if any(not isinstance(v, list) or len(v) != p['r']+p['c']
           or any(type(x) is not int or x < 0 or x >= CHALLENGE_SIZE for x in v) for v in vectors):
        raise ValueError('integer challenge coordinate domain')
    return vectors


def matvec(matrix, vector):
    return [sum(x*y for x, y in zip(row, vector)) for row in matrix]


def check_integer_products(p, a, g, vectors):
    """Arithmetic only: caller must first perform commitment/input admission."""
    ft = base.transpose(p['f'])
    checks = []
    bound = 2*(p['r']+p['c'])*p['bound']*(CHALLENGE_SIZE-1)
    for index, vector in enumerate(vectors):
        u, v = vector[:p['r']], vector[p['r']:]
        mixed = [x+y for x, y in zip(matvec(p['f'], u), matvec(p['residual'], v))]
        right = matvec(ft, mixed)
        left = [x+y for x, y in zip(matvec(a, u), matvec(g, v))]
        residual = [x-y for x, y in zip(left, right)]
        if any(abs(x) > bound for x in residual):
            raise ValueError('intermediate exceeds declared integer resource bound')
        checks.append({'round': index, 'residual': [str(x) for x in residual],
            'passes': all(x == 0 for x in residual),
            'maximum_mixed_magnitude_bits': max(abs(x).bit_length() for x in mixed),
            'maximum_output_magnitude_bits': max(abs(x).bit_length() for x in left+right),
            'maximum_residual_magnitude_bits': max(abs(x).bit_length() for x in residual)})
    return {'arithmetic_pass': all(row['passes'] for row in checks),
            'checks': checks, 'checks_count': len(checks), 'residual_bound': str(bound)}


def verify(p, value, committed_digest, challenge, batch_digest):
    a, g = base.open_packet(p, value, committed_digest)
    vectors = validate_challenge(p, challenge, batch_digest)
    return {'metadata_and_range_pass': True, **check_integer_products(p, a, g, vectors)}


def symmetric_recompute(p, value, committed_digest):
    """Full claim verification, including the same hash/parse/range checks."""
    a, g = base.open_packet(p, value, committed_digest)
    ft, rt = base.transpose(p['f']), base.transpose(p['residual'])
    mismatches, products = 0, 0
    for i in range(p['r']):
        for j in range(i, p['r']):
            expected = sum(x*y for x, y in zip(ft[i], ft[j]))
            mismatches += a[i][j] != expected
            if i != j:
                mismatches += a[j][i] != expected
            products += p['n']
        for j in range(p['c']):
            expected = sum(x*y for x, y in zip(ft[i], rt[j]))
            mismatches += g[i][j] != expected
            products += p['n']
    return {'metadata_and_range_pass': True, 'arithmetic_pass': mismatches == 0,
            'mismatching_entries': mismatches, 'integer_multiplications': products}


def known_challenge_attack(p, honest, challenge):
    """Deliberately construct a false claim after seeing the two vectors."""
    rows = [v[p['r']:] for v in challenge['vectors']]
    delta = [0]*p['c']
    chosen = None
    for i, j, k in combinations(range(p['c']), 3):
        a, b, c = [rows[0][x] for x in (i, j, k)]
        d, e, f = [rows[1][x] for x in (i, j, k)]
        cross = (b*f-c*e, c*d-a*f, a*e-b*d)
        if any(cross):
            for index, value in zip((i, j, k), cross):
                delta[index] = value
            chosen = {'kind': 'first_lexicographic_nonzero_cross', 'columns': [i, j, k]}
            break
    if chosen is None:
        row = next((row for row in rows if any(row)), None)
        if row is None:
            delta[0] = 1
            chosen = {'kind': 'both_vectors_zero', 'columns': [0]}
        else:
            i = next(i for i, x in enumerate(row) if x)
            j = next(j for j in range(p['c']) if j != i)
            delta[i], delta[j] = row[j], -row[i]
            chosen = {'kind': 'rank_one_two_column_kernel', 'columns': [i, j]}
    if not any(delta) or any(sum(x*y for x, y in zip(row, delta)) for row in rows):
        raise AssertionError('deterministic kernel construction failed')
    a, g = base.open_packet(p, honest, base.digest(honest))
    g[0] = [x+y for x, y in zip(g[0], delta)]
    altered = base.packet(p, a, g)
    base.open_packet(p, altered, base.digest(altered))
    return altered, {'selection': chosen, 'delta': [str(x) for x in delta],
                     'nonzero': True, 'within_original_integer_bound': True}
