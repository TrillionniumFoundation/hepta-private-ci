"""Reconstruct any frozen Q-only candidate in this bundle; never edit its input."""
from fractions import Fraction as F
from pathlib import Path
import argparse
import hashlib
import json
import math
import os
import struct

ALLOW = set(range(4128, 4272)) | {4320, 4321, 4322}


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def words(model):
    n = model['network']
    values = [x for row in n['w1'] for x in row] + n['b1']
    values += [x for row in n['w2'] for x in row] + n['b2']
    assert len(values) == 4324 and all(math.isfinite(x) for x in values)
    return [struct.pack('<d', x) for x in values]


def reconstruct(raw, patch):
    assert len(raw) == patch['original']['bytes']
    assert digest(raw) == patch['original']['sha256']
    assert set(patch['allowed_indices']) == ALLOW
    assert patch['protected_words'] == 4177
    model = json.loads(raw)
    old = words(model)
    changes = patch['changes']
    ids = [c['index'] for c in changes]
    assert ids == sorted(set(ids)) and set(ids) <= ALLOW
    assert len(ids) == patch['changed_words'] and 0 < len(ids) <= 147
    deltas = []
    for c in changes:
        i = c['index']
        before, after = bytes.fromhex(c['expected_hex']), bytes.fromhex(c['replacement_hex'])
        assert len(before) == len(after) == 8 and before == old[i] and before != after
        value = struct.unpack('<d', after)[0]
        assert math.isfinite(value)
        deltas.append(F(value) - F(struct.unpack('<d', before)[0]))
        if i < 4272:
            model['network']['w2'][(i - 4128) // 48][(i - 4128) % 48] = value
        else:
            model['network']['b2'][i - 4320] = value
    new = words(model)
    assert {i for i in range(4324) if new[i] != old[i]} == set(ids)
    assert all(new[i] == old[i] for i in set(range(4324)) - ALLOW)
    assert sum(abs(d) for d in deltas) == F(patch['delta_l1_exact']) <= 128
    assert max(abs(d) for d in deltas) == F(patch['delta_linf_exact']) <= 16
    assert sum(d * d for d in deltas) == F(patch['delta_l2_squared_exact'])
    result = (json.dumps(model, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    assert len(result) == patch['candidate']['bytes']
    assert digest(result) == patch['candidate']['sha256']
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('original')
    parser.add_argument('patch')
    parser.add_argument('output')
    parser.add_argument('--method', help='Select a head mask from head_readback/EXACT_PATCHES.json.')
    args = parser.parse_args()
    patch = json.loads(Path(args.patch).read_bytes())
    if args.method:
        patch = patch[args.method]
    result = reconstruct(Path(args.original).read_bytes(), patch)
    with Path(args.output).open('xb') as stream:
        stream.write(result)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps({'bytes': len(result), 'sha256': digest(result),
                      'changed_words': patch['changed_words'], 'protected_words': 4177,
                      'model_calls': 0, 'input_modified': False}, sort_keys=True))


if __name__ == '__main__':
    main()
