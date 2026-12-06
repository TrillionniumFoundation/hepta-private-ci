"""Bounded research relation for exact dyadic sufficient statistics.

The verifier is given its own trusted input commitment. This module does not
authenticate real-world features, issue grants, or verify legacy BLAS rounding.
"""
import hashlib
import json
from math import isqrt
import secrets

import numpy as np

DOMAIN = 'hepta.research.exact-stat-relation.v1'
DENOMINATOR = 1 << 80
MAX_SCALAR = 16
ROUNDS = 2


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(DOMAIN.encode() + b'\0' + canonical(value)).hexdigest()


def array_hash(value):
    array = np.ascontiguousarray(value, dtype='<f8')
    header = canonical({'shape': list(array.shape), 'dtype': '<f8'})
    return hashlib.sha256(header + b'\0' + array.tobytes()).hexdigest()


def lift(value, denominator=DENOMINATOR):
    if (not isinstance(value, np.ndarray) or value.dtype != np.float64 or value.ndim != 2
            or min(value.shape) == 0 or max(value.shape) > 512 or not np.isfinite(value).all()):
        raise ValueError('bounded finite binary64 matrix required')
    lifted = []
    for row in value:
        converted = []
        for scalar in row:
            numerator, divisor = float(scalar).as_integer_ratio()
            if denominator % divisor or abs(numerator) > MAX_SCALAR * divisor:
                raise ValueError('input outside exact fixed dyadic profile')
            converted.append(numerator * (denominator // divisor))
        lifted.append(converted)
    return lifted


def transpose(value):
    return list(map(list, zip(*value)))


def exact_statistics(f, residual):
    ft, rt = transpose(f), transpose(residual)
    a = [[sum(x*y for x, y in zip(left, right)) for right in ft] for left in ft]
    g = [[sum(x*y for x, y in zip(left, right)) for right in rt] for left in ft]
    return a, g


def prime_moduli(bound):
    """Trial division is exact for these bounded 31-bit public constants."""
    candidate, product, primes = (1 << 31)-1, 1, []
    while product <= 2*bound:
        if len(primes) == 16 or candidate < 100003:
            raise ValueError('modulus resource cap')
        if all(candidate % divisor for divisor in range(3, isqrt(candidate)+1, 2)):
            primes.append(candidate)
            product *= candidate
        candidate -= 2
    return primes, product


def problem(floats, residual, context):
    f, r = lift(floats), lift(residual)
    n, width, outputs = len(f), len(f[0]), len(r[0])
    if len(r) != n or width > 64 or outputs > 32:
        raise ValueError('incompatible dimensions or profile cap')
    bound = n*(MAX_SCALAR*DENOMINATOR)**2
    primes, product = prime_moduli(bound)
    statement = {'schema': DOMAIN, 'context': context,
        'f_binary64_hash': array_hash(floats), 'r_binary64_hash': array_hash(residual),
        'n': n, 'r': width, 'c': outputs, 'denominator': str(DENOMINATOR),
        'entry_bound': str(bound), 'moduli': primes, 'rounds_per_modulus': ROUNDS}
    return {'f': f, 'residual': r, 'bound': bound, 'primes': primes, 'product': product,
        'input': statement, 'input_commitment': digest(statement), 'n': n, 'r': width, 'c': outputs}


def packet(p, a, g):
    return {'schema': DOMAIN, 'input_commitment': p['input_commitment'],
            'A': [[str(x) for x in row] for row in a],
            'G': [[str(x) for x in row] for row in g]}


def parse_matrix(value, rows, columns, bound):
    if not isinstance(value, list) or len(value) != rows:
        raise ValueError('matrix row count')
    result = []
    for row in value:
        if not isinstance(row, list) or len(row) != columns:
            raise ValueError('matrix column count')
        parsed = []
        for item in row:
            if not isinstance(item, str) or not item or len(item) > 128:
                raise ValueError('canonical bounded integer string required')
            try:
                integer = int(item)
            except ValueError as error:
                raise ValueError('integer parse') from error
            if str(integer) != item or abs(integer) > bound:
                raise ValueError('noncanonical or out-of-range integer')
            parsed.append(integer)
        result.append(parsed)
    return result


def open_packet(p, value, committed_digest):
    if len(canonical(value)) > 1_000_000 or digest(value) != committed_digest:
        raise ValueError('payload differs from prior commitment')
    if set(value) != {'schema', 'input_commitment', 'A', 'G'}:
        raise ValueError('packet fields')
    if value['schema'] != DOMAIN or value['input_commitment'] != p['input_commitment']:
        raise ValueError('trusted input commitment mismatch')
    return (parse_matrix(value['A'], p['r'], p['r'], p['bound']),
            parse_matrix(value['G'], p['r'], p['c'], p['bound']))


def draw_challenge(p, batch_digest):
    # Caller must first durably commit every packet in this batch. No public
    # seed or claimant-selected payload hash is used as verifier randomness.
    return {'schema': DOMAIN, 'batch_commitment': batch_digest,
        'source': 'local secrets.randbelow after durable batch commitment; not a deployed beacon',
        'vectors': {str(q): [[secrets.randbelow(q) for _ in range(p['r']+p['c'])]
                            for _ in range(ROUNDS)] for q in p['primes']}}


def mod_matrix(value, prime):
    return [[x % prime for x in row] for row in value]


def matvec(value, vector, prime):
    # Python integers deliberately avoid int64 overflow at ~31-bit moduli.
    return [sum(x*y for x, y in zip(row, vector)) % prime for row in value]


def verify(p, value, committed_digest, challenge, batch_digest):
    a, g = open_packet(p, value, committed_digest)
    if (challenge.get('schema') != DOMAIN or challenge.get('batch_commitment') != batch_digest
            or set(challenge.get('vectors', {})) != {str(q) for q in p['primes']}):
        raise ValueError('challenge binding or moduli mismatch')
    records = []
    for q in p['primes']:
        vectors = challenge['vectors'][str(q)]
        if not isinstance(vectors, list) or len(vectors) != ROUNDS:
            raise ValueError('challenge round count')
        fm, rm, am, gm = [mod_matrix(x, q) for x in (p['f'], p['residual'], a, g)]
        ft = transpose(fm)
        for round_id, vector in enumerate(vectors):
            if (not isinstance(vector, list) or len(vector) != p['r']+p['c']
                    or any(type(x) is not int or x < 0 or x >= q for x in vector)):
                raise ValueError('challenge vector domain')
            u, v = vector[:p['r']], vector[p['r']:]
            mixed = [(x+y) % q for x, y in zip(matvec(fm, u, q), matvec(rm, v, q))]
            right = matvec(ft, mixed, q)
            left = [(x+y) % q for x, y in zip(matvec(am, u, q), matvec(gm, v, q))]
            differences = [(x-y) % q for x, y in zip(left, right)]
            records.append({'prime': q, 'round': round_id,
                            'residual': differences, 'passes': all(x == 0 for x in differences)})
    return {'metadata_and_range_pass': True, 'arithmetic_pass': all(x['passes'] for x in records),
            'checks': records, 'checks_count': len(records)}
