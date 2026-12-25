"""Reconstruct the one frozen candidate from its exact original model and patch."""
from pathlib import Path
from fractions import Fraction
import argparse
import hashlib
import json
import struct


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def payload(model):
    n = model['network']
    values = [x for row in n['w1'] for x in row] + n['b1'] + [x for row in n['w2'] for x in row] + n['b2']
    assert len(values) == 4324
    return b''.join(struct.pack('<d', x) for x in values)


def apply(raw, patch):
    assert len(raw) == patch['original']['bytes'] and digest(raw) == patch['original']['sha256']
    source = json.loads(raw)
    before = payload(source)
    changed = set()
    allow = set(range(4128, 4272)) | {4320, 4321, 4322}
    for row in patch['changes']:
        index = row['index']
        assert index in allow and index not in changed
        assert before[index * 8:(index + 1) * 8].hex() == row['expected_hex']
        value = struct.unpack('<d', bytes.fromhex(row['replacement_hex']))[0]
        if index < 4272:
            source['network']['w2'][(index - 4128) // 48][(index - 4128) % 48] = value
        else:
            source['network']['b2'][index - 4320] = value
        changed.add(index)
    after = payload(source)
    actual = {i for i in range(4324) if before[i * 8:(i + 1) * 8] != after[i * 8:(i + 1) * 8]}
    assert changed == actual and len(changed) == patch['changed_words'] == 79
    assert all(before[i * 8:(i + 1) * 8] == after[i * 8:(i + 1) * 8] for i in set(range(4324)) - allow)
    deltas = [abs(Fraction.from_float(struct.unpack('<d', after[i * 8:(i + 1) * 8])[0]) - Fraction.from_float(struct.unpack('<d', before[i * 8:(i + 1) * 8])[0])) for i in sorted(allow)]
    assert sum(deltas) == Fraction(patch['delta_l1_exact']) <= 128
    assert max(deltas) == Fraction(patch['delta_linf_exact']) <= 16
    result = (json.dumps(source, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    assert len(result) == patch['candidate']['bytes'] and digest(result) == patch['candidate']['sha256']
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('original')
    parser.add_argument('patch')
    parser.add_argument('output')
    args = parser.parse_args()
    result = apply(Path(args.original).read_bytes(), json.loads(Path(args.patch).read_bytes()))
    with Path(args.output).open('xb') as stream:
        stream.write(result)
    print(json.dumps({'bytes': len(result), 'sha256': digest(result), 'changed_words': 79, 'protected_words': 4177}))


if __name__ == '__main__':
    main()
