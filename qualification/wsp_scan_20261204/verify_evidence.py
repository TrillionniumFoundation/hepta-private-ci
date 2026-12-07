"""Offline arithmetic and identity audit of the public SCAN evidence bundle.

This checks archived correctness bitmaps, selections and cost definitions. It
does not rerun model inference or turn historical public tests into blind data.
"""
import base64
import hashlib
import json
from pathlib import Path


ROOT = Path(__file__).resolve().parent


def read(name):
    return json.loads((ROOT / name).read_text())


def digest(name):
    return hashlib.sha256((ROOT / name).read_bytes()).hexdigest()


def bits(item):
    raw = base64.b64decode(item['packed_little_base64'], validate=True)
    size = item['length']
    assert len(raw) == (size + 7) // 8
    values = [bool(raw[i // 8] & (1 << (i % 8))) for i in range(size)]
    assert not any(raw[i // 8] & (1 << (i % 8)) for i in range(size, len(raw) * 8))
    return values


def counts(actual, base, indices):
    indices = list(indices)
    return {'n': len(indices), 'correct': sum(actual[i] for i in indices),
            'fixed': sum(actual[i] and not base[i] for i in indices),
            'broken': sum(base[i] and not actual[i] for i in indices)}


def require_counts(reported, actual):
    assert {k: reported[k] for k in actual} == actual
    if 'accuracy' in reported:
        assert reported['accuracy'] == actual['correct'] / actual['n']


def selected(report, base_id, new_key):
    records = report['candidate_records']
    base = next(r for r in records if r['id'] == base_id)
    for family, choices in report['selections'].items():
        if family == 'base':
            continue
        pool = [base] + [r for r in records if r['family'] == family]
        joint = max(pool, key=lambda r: (r[new_key]['score'] + r['old']['score'], -r['changed']))
        kept = [r for r in pool if r['old']['score'] >= 0]
        retention = max(kept, key=lambda r: (r[new_key]['score'], -r['changed']))
        assert choices == {'joint': joint['id'], 'retention': retention['id']}


def main():
    manifest = read('MANIFEST.json')
    for row in manifest['files']:
        path = ROOT / row['path']
        assert path.stat().st_size == row['bytes']
        assert digest(row['path']) == row['sha256'], row['path']
    mechanism = read('results/mechanism.json')
    assert digest('executed_sources/scan_mechanism_ablation.py.txt') == mechanism['source_sha256']
    assert digest('protocols/mechanism.json') == mechanism['preregistered_sha256']
    exp = read('results/experience65.json')
    cf = read('results/counterfactual.json')
    assert digest('results/experience65.json') == cf['previous_result_sha256']
    assert digest('protocols/counterfactual.json') == cf['protocol_sha256']
    for label, report, source in [('experience65', exp, 'scan_cloud_comparison_v2.py.txt'),
                                  ('counterfactual', cf, 'scan_counterfactual_comparison_fresh_runtime.py.txt')]:
        receipt = read(f'evidence/{label}_terminal.json')
        assert receipt['state'] == 'succeeded' and receipt['submit_attempts'] == 1
        assert receipt['cloud_receipt']['exit_code'] == 0
        assert receipt['cloud_execution_stopped'] and not receipt['cloud_receipt']['cloud_process_group_alive']
        assert receipt['code_sha256'] == digest('executed_sources/' + source)
        assert receipt['artifacts']['result.json']['sha256'] == digest(f'results/{label}.json')
        assert read(f'evidence/{label}_selection_before_test.json') == report['selections']
        assert receipt['artifacts']['selection_before_test.json']['sha256'] == digest(f'evidence/{label}_selection_before_test.json')
    abits = read('evidence/ablation_row_correctness.json')
    cloud = read('evidence/cloud_row_correctness.json')['groups']
    assert abits['target_values'] == [-1, 0, 1, 2, 3, 4, 5, 6]
    assert abits['every_row_has_label']
    assert abits['targets_sha256'] == cloud['experience65']['targets_sha256'] == cloud['counterfactual']['targets_sha256']
    abase = bits(abits['models']['base'])
    for record in mechanism['arms']:
        actual = bits(abits['models'][record['arm']])
        require_counts(record['new'], counts(actual, abase, range(2568)))
        require_counts(record['old'], counts(actual, abase, range(2568, 3568)))
    for label, report in [('experience65', exp), ('counterfactual', cf)]:
        group = cloud[label]
        base = bits(group['models']['base'])
        for record in report['test_results']:
            actual = bits(group['models'][record['id']])
            require_counts(record['new'], counts(actual, base, range(2568)))
            require_counts(record['old'], counts(actual, base, range(2568, 3568)))
            if label == 'counterfactual':
                mask = bits(group['masks']['new_unqueried_mask'])
                require_counts(record['new_unqueried'], counts(actual, base, (i for i, keep in enumerate(mask) if keep)))
    selected(exp, 'wsp_000', 'new')
    selected(cf, 'base', 'new_unqueried')
    assert len(cf['previous_65_row_diagnostics']) == 16
    assert all(r['hash_matches_previous'] and r['primitive_correct'] == r['primitive_rows'] == 1
               and r['old_experience_correct'] == r['old_experience_rows'] == 64
               for r in cf['previous_65_row_diagnostics'])
    assert sum(r['steps'] for r in exp['training_trajectories']) == exp['total_adam_steps'] == 1200
    assert sum(r['steps'] for r in cf['training_trajectories']) == cf['counters']['new_counterfactual_adam_steps'] == 1200
    assert sum(r['forward_rows'] for r in exp['training_trajectories']) == 78000
    assert sum(r['forward_rows'] for r in cf['training_trajectories']) == 153600
    assert not cf['query_overlap']['fresh_blind_cohort']
    assert cf['query_overlap']['new_test_queried'] + cf['query_overlap']['new_test_unqueried'] == 2568
    group = cloud['counterfactual']
    wsp = bits(group['models']['published_wsp'])
    adam = bits(group['models'][cf['selections']['adam_same257']['joint']])
    paired = {'wsp_only_correct': sum(a and not b for a, b in zip(wsp[:2568], adam[:2568])),
              'adam_only_correct': sum(b and not a for a, b in zip(wsp[:2568], adam[:2568]))}
    print(json.dumps({'verified_files': len(manifest['files']), 'all_identity_and_count_checks_passed': True,
        'experience65_gradient_training_seconds': sum(r['seconds'] for r in exp['training_trajectories']),
        'counterfactual_gradient_training_seconds': sum(r['seconds'] for r in cf['training_trajectories']),
        'paired_public_test_wsp_vs_same257_adam': paired,
        'scope': 'Offline counts, raw-array identities and fixed selection rules; model inference not rerun'}, indent=2))


if __name__ == '__main__':
    main()
