"""Read-only exact partition of the retained 79-word patch; no model forward."""
from fractions import Fraction as Q
from pathlib import Path
import hashlib
import json
import struct

HERE = Path(__file__).resolve().parent
EXPECTED_PATCH = '64cd6baeb33d67f0f539941bb88271ca2b4e9904f31e103fdec622d7e384ff4c'
MASKS = [('wait_only', (0,)), ('read_only', (1,)), ('repair_only', (2,)),
         ('without_wait', (1, 2)), ('without_read', (0, 2)), ('without_repair', (0, 1))]


def head(index):
    if 4128 <= index < 4272:
        return (index - 4128) // 48
    assert index in (4320, 4321, 4322)
    return index - 4320


def displacement(change):
    old = struct.unpack('<d', bytes.fromhex(change['expected_hex']))[0]
    new = struct.unpack('<d', bytes.fromhex(change['replacement_hex']))[0]
    return Q.from_float(new) - Q.from_float(old)


def main():
    raw = (HERE.parent / 'collection/EXACT_PARAMETER_PATCH.json').read_bytes()
    assert hashlib.sha256(raw).hexdigest() == EXPECTED_PATCH
    patch = json.loads(raw)
    assert len(patch['changes']) == patch['changed_words'] == 79
    assert [sum(head(c['index']) == h for c in patch['changes']) for h in range(3)] == [40, 29, 10]
    assert sorted(c['index'] for c in patch['changes'] if c['index'] >= 4320) == [4320, 4322]
    variants = []
    for name, heads in MASKS:
        changes = [c for c in patch['changes'] if head(c['index']) in heads]
        delta = [displacement(c) for c in changes]
        l1 = sum(abs(x) for x in delta); linf = max(abs(x) for x in delta); l2sq = sum(x*x for x in delta)
        assert l1 <= Q(patch['delta_l1_exact']) <= 128
        assert linf <= Q(patch['delta_linf_exact']) <= 16
        assert l2sq <= Q(patch['delta_l2_squared_exact'])
        variants.append({'name': name, 'heads': heads, 'changed_words': len(changes),
                         'changed_indices': [c['index'] for c in changes], 'l1_exact': str(l1),
                         'linf_exact': str(linf), 'l2_squared_exact': str(l2sq)})
    result = {'schema': 'hepta.safe-q.six-head-ablation-preparation.v1',
              'status': 'PARAMETER_PARTITION_ONLY_NO_ABLATION_EVALUATION', 'patch_sha256': EXPECTED_PATCH,
              'original_sha256': patch['original']['sha256'], 'full_candidate_sha256': patch['candidate']['sha256'],
              'head_changed_words': {'WAIT': 40, 'READ': 29, 'REPAIR': 10}, 'variants': variants,
              'model_calls': 0, 'candidate_models_serialized': 0, 'optimizer_calls': 0, 'new_draws': 0}
    output = (json.dumps(result, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    with (HERE / 'HEAD_PARTITION.json').open('xb') as stream:
        stream.write(output)
    print(json.dumps({'sha256': hashlib.sha256(output).hexdigest(), 'bytes': len(output),
                      'changed_words': {v['name']: v['changed_words'] for v in variants}, 'model_calls': 0}))


if __name__ == '__main__':
    main()
