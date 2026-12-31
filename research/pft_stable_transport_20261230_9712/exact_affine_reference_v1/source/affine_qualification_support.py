"""Independent small synthetic identities and literal expected-value support."""
import copy
from fractions import Fraction
from hashlib import sha256


def exact(value):
    if type(value) is int or type(value) is Fraction:
        return Fraction(value)
    assert type(value) is tuple and len(value) == 3 and value[0] == 'dyadic'
    return Fraction(value[1]) * Fraction(2) ** value[2]


def problem_hash(K, P, B, Y, dual):
    chunks = [b'pft.exact-affine.problem.v1\n']
    for name, value in (('K', K), ('P', P), ('B', B), ('Y', Y), ('dual', dual)):
        if value is None:
            chunks.append((name + ':none\n').encode('ascii'))
            continue
        chunks.append(('%s:%d:%d\n' % (name, len(value), len(value[0]))).encode('ascii'))
        for row in value:
            for value in row:
                q = exact(value)
                chunks.append(('%x/%x\n' % (q.numerator, q.denominator)).encode('ascii'))
    raw = b''.join(chunks)
    assert len(raw) <= 65536
    return sha256(raw).hexdigest()


def make(K, P, B, Y, dual=None, stored=None, blocks=None):
    d, m, k = len(K), len(K[0]), len(P)
    binding = {
        'schema': 'pft.exact-affine.context.v1', 'version': 'exact-affine-lift-v1',
        'axis': 'physical_parameter_coordinates', 'metric': 'euclidean_mu1',
        'input_role': 'synthetic', 'head_row_ids': [0, 2502, 4797][:k],
        'protected_count': max(0, m - 12), 'target_count': min(12, m),
        'physical_blocks': [[0, d]] if blocks is None else copy.deepcopy(blocks),
        'problem_sha256': problem_hash(K, P, B, Y, dual),
        'stored_f32_sha256': None if stored is None else sha256(stored).hexdigest(),
        'stored_lineage_sha256': None if stored is None else sha256(b'synthetic supplied bits only').hexdigest()}
    for name in ('parent_sha256', 'features_sha256', 'protection_sha256',
                 'objective_sha256', 'constraint_order_sha256'):
        binding[name] = sha256(('SYNTHETIC/' + name).encode('ascii')).hexdigest()
    return {'K': copy.deepcopy(K), 'P': copy.deepcopy(P), 'B': copy.deepcopy(B),
            'Y': copy.deepcopy(Y), 'dual': copy.deepcopy(dual),
            'stored_f32': stored, 'binding': binding}


def row_words(*words):
    return b''.join(word.to_bytes(4, 'little') for word in words)


def json_value(value):
    if type(value) is Fraction:
        return {'n_hex': format(value.numerator, 'x'), 'd_hex': format(value.denominator, 'x')}
    if type(value) is dict:
        return {key: json_value(item) for key, item in value.items()}
    if type(value) in (tuple, list):
        return [json_value(item) for item in value]
    assert type(value) in (str, int, bool, type(None))
    return value
