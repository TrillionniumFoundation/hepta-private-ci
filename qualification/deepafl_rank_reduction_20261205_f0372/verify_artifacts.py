"""Cold-decode saved factors and map recipes, then verify sealed predictions."""
import hashlib
import json
from pathlib import Path

import numpy as np
from sklearn.datasets import load_digits
from threadpoolctl import threadpool_limits

HERE = Path(__file__).resolve().parent
RESULTS = HERE / 'results'
OLD = HERE.parent / 'deepafl_residual_20261205_f0372' / 'results'


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def array_sha(array):
    value = np.ascontiguousarray(array)
    return hashlib.sha256(str(value.dtype).encode()+str(value.shape).encode()+value.tobytes()).hexdigest()


def verify():
    lock = json.loads((RESULTS / 'run_lock.json').read_text())
    protocol = json.loads((HERE / 'PROTOCOL.json').read_text())
    report = json.loads((RESULTS / 'report.json').read_text())
    assert sha(HERE / 'PROTOCOL.json') == lock['protocol_sha256']
    for filename, expected in lock['source_sha256'].items():
        assert sha(HERE / filename) == expected
    assert sha(RESULTS / 'run_lock.json') == report['run_lock_sha256']
    assert sha(RESULTS / 'observations.jsonl') == report['observations_sha256']
    assert sha(RESULTS / 'predictions.npz') == report['predictions_sha256']
    assert sha(RESULTS / 'controls.json') == report['controls_sha256']
    assert sha(OLD / 'split.json') == protocol['original_split_sha256']
    assert sha(OLD / 'selection_lock.json') == protocol['original_selection_lock_sha256']
    observations = [json.loads(line) for line in (RESULTS / 'observations.jsonl').read_text().splitlines()]
    assert len(observations) == 324
    assert sum(not item['warmup'] for item in observations) == 288
    assert all(item.get('equivalence', {}).get('pass') for item in observations)
    assert report['ordinary_controls_pass'] and report['invalid_controls_rejected']
    split = json.loads((OLD / 'split.json').read_text())
    x, labels = load_digits(return_X_y=True)
    assert array_sha(x) == split['x_sha256'] and array_sha(labels) == split['y_sha256']
    expected_scores = np.load(RESULTS / 'predictions.npz', allow_pickle=False)
    outputs = []
    for case_result in report['digits_cases']:
        name, case = case_result['name'], case_result['case']
        path = RESULTS / (name+'_reduced.npz')
        assert sha(path) == case_result['checkpoint_sha256']
        with np.load(path, allow_pickle=False) as checkpoint:
            recipe = json.loads(str(checkpoint['map_recipe_json']))
            assert recipe['schema'] == 'seeded-digits-map.v1' and recipe['case'] == case
            assert recipe['generator'] == 'numpy.default_rng.PCG64'
            # Independent explicit PCG64 decoder; no training code is imported.
            rng = np.random.Generator(np.random.PCG64(case['seed']))
            d, r = case['d'], case['r']
            initial = rng.uniform(-1/8, 1/8, (64, d))
            maps = [rng.uniform(-1/np.sqrt(d), 1/np.sqrt(d), (d, r)) for _ in range(2)]
            assert [array_sha(a) for a in [initial, *maps]] == recipe['map_hashes']
            hidden = np.tanh(((x[split['test']]-checkpoint['scaler_mean'])/checkpoint['scaler_scale']) @ initial)
            for i, b in enumerate(maps):
                # Reconstruct full Omega and use a different multiplication order.
                omega = checkpoint[f'left{i}'] @ checkpoint[f'u{i}'].T
                hidden = hidden + np.tanh(hidden @ b) @ omega
            scores = hidden @ checkpoint['head']
        target = expected_scores[name+'_reduced']
        delta = float(np.max(np.abs(scores-target)))
        disagreements = int(np.sum(scores.argmax(1) != target.argmax(1)))
        assert delta <= protocol['equivalence_threshold']['max_absolute']
        assert disagreements == 0
        assert case_result['all_equivalence_checks_pass']
        outputs.append({'name': name, 'cold_score_max_absolute': delta,
                        'prediction_disagreements': disagreements})
    result = {'source_and_protocol_unchanged': True, 'saved_observations_verified': 324,
              'measured_pairs_verified': 288, 'cold_models': outputs,
              'scope': 'artifact/cold inference check, not a repeat of timing or native Rust tests'}
    (RESULTS / 'cold_verification.json').write_text(json.dumps(result, indent=2, sort_keys=True)+'\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    with threadpool_limits(limits=1):
        verify()
