"""Compare two complete, independently executed Qwen conditional-token runs.

Inputs are the private JSON outputs of cloud/final_tokens.py from R17.  This
check reports numerical reproducibility, not free-generation answer accuracy.
It writes no model parameters or individual benchmark answers.
"""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def compare(left_path, right_path):
    left, right = [json.loads(p.read_bytes()) for p in (left_path, right_path)]
    for output in (left, right):
        assert output['stage'] == 'complete' and output['n'] == 500
        assert output['cuda']
        assert output['ref'] == '2fc06364715b967f1860aea9cf38778875588b17'
    for key in ('ref', 'data', 'files', 'matrices'):
        assert left[key] == right[key], key
    names = ('base', 'edit', 'only15', 'only19', 'reverse', 'roll', 'restore')
    assert set(left['arms']) == set(right['arms']) == set(names)
    result = {}
    for name in names:
        a, b = [np.asarray(o['arms'][name]['rows'], dtype=np.float64)
                for o in (left, right)]
        assert a.shape == b.shape == (500, 6)
        assert np.isfinite(a).all() and np.isfinite(b).all()
        result[name] = {
            'identical_rows': int(np.all(a == b, axis=1).sum()),
            'identical_scalars': int((a == b).sum()),
            'max_absolute_difference': float(np.abs(a-b).max()),
            'left_seconds': left['arms'][name]['seconds'],
            'right_seconds': right['arms'][name]['seconds'],
        }
    for o in (left, right):
        assert o['arms']['restore']['rows'] == o['arms']['base']['rows']
    return {
        'schema': 'hepta.wsp.cross-provider-token-check.v1',
        'scope': '500 teacher-forced answer suffixes; seven frozen weight arms',
        'source_sha256': 'ba432b2bf623cea72384f4c196d15551d5d8f95f6071120968dde4f06d8de6e1',
        'left': {'json_sha256': digest(left_path),
                 **{k:left[k] for k in ('torch', 'lib', 'device')}},
        'right': {'json_sha256': digest(right_path),
                  **{k:right[k] for k in ('torch', 'lib', 'device')}},
        'results': result,
        'both_restored': True,
        'all_rows_identical': all(r['identical_rows'] == 500 for r in result.values()),
        'free_generation_evaluated': False,
    }


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('left', type=Path)
    parser.add_argument('right', type=Path)
    parser.add_argument('output', type=Path)
    args = parser.parse_args()
    result = compare(args.left, args.right)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps({'all_rows_identical': result['all_rows_identical'],
                      'both_restored': result['both_restored']}))
