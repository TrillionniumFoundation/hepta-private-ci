"""Pre-entropy parameter admission; no prediction or training quality is read."""
from fractions import Fraction
import json
import math
import struct

Q_INDICES = set(range(4128, 4272)) | {4320, 4321, 4322}


def words(raw):
    model = json.loads(raw)
    network = model['network']
    assert set(network) == {'w1', 'b1', 'w2', 'b2'}
    for name, rows, columns in [('w1', 48, 85), ('w2', 4, 48)]:
        matrix = network[name]
        assert isinstance(matrix, list) and len(matrix) == rows
        assert all(isinstance(row, list) and len(row) == columns for row in matrix)
    assert isinstance(network['b1'], list) and len(network['b1']) == 48
    assert isinstance(network['b2'], list) and len(network['b2']) == 4
    values = [v for row in network['w1'] for v in row] + network['b1']
    values += [v for row in network['w2'] for v in row] + network['b2']
    assert len(values) == 4324
    assert all(type(v) in (int, float) and math.isfinite(v) and -1e6 <= v <= 1e6 for v in values)
    return model, values


def admit(original_raw, candidate_raw):
    original, before = words(original_raw)
    candidate, after = words(candidate_raw)
    old_network = original.pop('network')
    candidate.pop('network')
    canonical = lambda x: json.dumps(x, sort_keys=True, separators=(',', ':'), allow_nan=False)
    assert canonical(original) == canonical(candidate)
    changed = [i for i, (a, b) in enumerate(zip(before, after)) if struct.pack('<d', a) != struct.pack('<d', b)]
    assert set(changed) <= Q_INDICES
    delta = [Fraction(b) - Fraction(a) for a, b in zip(before, after)]
    assert max(map(abs, delta)) <= 16 and sum(map(abs, delta)) <= 128
    return {'network_words': 4324, 'allowed_q_words': 147, 'protected_words': 4177,
            'changed_words': len(changed), 'absolute_parameter_bound': 1000000,
            'linf_delta_exact': str(max(map(abs, delta))), 'l1_delta_exact': str(sum(map(abs, delta))),
            'quality_or_margin_checked': False}
