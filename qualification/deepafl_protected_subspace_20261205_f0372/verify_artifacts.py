"""Cold decode saved factors through full Omega; never import or refit the learner."""
import hashlib
import json
from pathlib import Path

import numpy as np
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUTPUT = HERE / 'results_v1'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    report = json.loads((OUTPUT / 'report.json').read_text())
    protocol = json.loads((HERE / 'PROTOCOL.json').read_text())
    frozen = json.loads((HERE / 'FREEZE.json').read_text())
    assert all(sha(ROOT / path) == digest for path, digest in frozen['files'].items())
    assert sha(OUTPUT / 'data.npz') == report['data_sha256']
    assert sha(OUTPUT / 'predictions.npz') == report['predictions_sha256']
    rows = []
    with np.load(OUTPUT / 'data.npz', allow_pickle=False) as data, np.load(
            OUTPUT / 'predictions.npz', allow_pickle=False) as predictions:
        for case in report['cases']:
            path = OUTPUT / (case['name'] + '.npz')
            assert sha(path) == case['checkpoint_sha256']
            with np.load(path, allow_pickle=False) as bundle:
                x = (data['x'] - bundle['scaler_mean']) / bundle['scaler_scale']
                ids = np.concatenate((data['test_ids'], bundle['anchor_ids']))
                hidden = np.tanh(x[ids] @ bundle['initial_map'])
                baseline = hidden @ bundle['base_head']
                for index in range(2):
                    omega = bundle[f'left_{index}'] @ bundle[f'u_{index}'].T
                    hidden = hidden + np.tanh(hidden @ bundle[f'map_{index}']) @ omega
                scores = hidden @ bundle['head']
                expected = predictions[case['name']]
                test_scores, anchor_scores = scores[:len(expected)], scores[len(expected):]
                error = float(np.max(np.abs(test_scores - expected)))
                retained = float(np.max(np.abs(anchor_scores - baseline[len(expected):]), initial=0))
                prediction_difference = int(np.sum(test_scores.argmax(1) != expected.argmax(1)))
                old = data['labels'][data['test_ids']] < 5
                old_correct = int(np.sum(test_scores[old].argmax(1) == data['labels'][data['test_ids']][old]))
                new_correct = int(np.sum(test_scores[~old].argmax(1) == data['labels'][data['test_ids']][~old]))
                passed = (error <= protocol['retention_tolerance']
                    and retained <= protocol['retention_tolerance'] and prediction_difference == 0
                    and old_correct == case['old_test_after']['correct']
                    and new_correct == case['new_test_after']['correct'])
                rows.append({'case': case['name'], 'score_max_absolute': error,
                             'anchor_max_absolute': retained, 'prediction_disagreements': prediction_difference,
                             'old_correct': old_correct, 'new_correct': new_correct, 'pass': passed})
    result = {'schema': 'protected-analytic-cold-decode.v1', 'refitting_performed': False,
        'decoder_uses_full_omega': True, 'all_pass': all(row['pass'] for row in rows), 'cases': rows,
        'source_and_data_hashes_verified': True, 'decoder_sha256': sha(Path(__file__))}
    (OUTPUT / 'cold_verification.json').write_text(json.dumps(result, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'models': len(rows), 'all_pass': result['all_pass'],
        'score_max_absolute': max(row['score_max_absolute'] for row in rows),
        'anchor_max_absolute': max(row['anchor_max_absolute'] for row in rows)}))
    if not result['all_pass']:
        raise SystemExit(1)


if __name__ == '__main__':
    with threadpool_limits(limits=1):
        main()
