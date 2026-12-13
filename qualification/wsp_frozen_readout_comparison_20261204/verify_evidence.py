"""Offline stdlib verification of this immutable research evidence deposit.

This checks publication identities, selections and tables. Independent raw-array
audits were executed on the original host and are separately included as evidence.
"""
import collections
import csv
import hashlib
import json
from pathlib import Path
import statistics

ROOT = Path(__file__).resolve().parent


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def load(path):
    return json.loads((ROOT / path).read_text())


def rows(path):
    with (ROOT / path).open(newline='') as stream:
        return list(csv.DictReader(stream))


def winner(candidates):
    return min(candidates, key=lambda c: (-int(c['validation_correct']), -float(c['validation_macro_f1']),
                                         float(c['weight_frobenius_norm']), int(c['menu_index'])))['candidate_id']


manifest = load('MANIFEST.json')
actual = {str(p.relative_to(ROOT)) for p in ROOT.rglob('*') if p.is_file() and p.name != 'MANIFEST.json'}
assert actual == {r['path'] for r in manifest['files']}
for item in manifest['files']:
    path = ROOT / item['path']
    assert path.resolve().is_relative_to(ROOT) and path.suffix not in ('.npz', '.npy')
    raw = path.read_bytes()
    assert len(raw) == item['bytes'] and sha(raw) == item['sha256'], item['path']

seals = {}
for stage in ('v1', 'v2'):
    plan = load(f'plans/{stage}_PLAN.json')
    assert sha((ROOT / f'plans/{stage}_PLAN.md').read_bytes()) == plan['narrative_sha256']
    for name, digest in plan['executed_sources'].items():
        assert sha((ROOT / 'executed_sources' / stage / name).read_bytes()) == digest
    audit = load(f'audits/{stage}_audit.json')
    assert audit['passed'] and audit['encoder_calls'] == audit['optimizer_steps'] == 0
    assert sha((ROOT / f'audits/{stage}_audit.py').read_bytes()) == audit['source_sha256']
    originals = {r['name']: r for r in load(f'results/{stage}_original_file_manifest.json')}
    for name in ('FIT_EXECUTION_RECEIPT.json', 'TEST_EXECUTION_RECEIPT.json', 'SELECTION_SEAL.json', 'TEST_OPENED.json'):
        raw = (ROOT / 'results' / (stage + '_' + name)).read_bytes()
        assert len(raw) == originals[name]['bytes'] and sha(raw) == originals[name]['sha256']
    seals[stage] = load(f'results/{stage}_SELECTION_SEAL.json')
    assert seals[stage]['test_arrays_read_before_seal'] == 0
    assert seals[stage]['plan_sha256'] == sha((ROOT / f'plans/{stage}_PLAN.json').read_bytes())
    assert seals[stage]['fit_report']['sha256'] == originals['FIT_RESULT.json']['sha256']

c1 = rows('results/v1_all_621_candidates.csv')
c2 = rows('results/v2_all_207_continued_candidates.csv')
t1 = rows('results/v1_all_216_selected_test_rows.csv')
t2 = rows('results/v2_all_144_primary_secondary_test_rows.csv')
assert len(c1) == 621 and len(c2) == 207 and len(t1) == 216 and len(t2) == 144
groups1 = collections.defaultdict(list)
groups2 = collections.defaultdict(list)
for c in c1:
    assert c['eligible'] == 'True' and int(c['training_count']) == 1845 and int(c['validation_count']) == 275
    groups1[c['key'], c['method']].append(c)
for c in c2:
    groups2[c['key']].append(c)
    assert c['continued_parameters_adopted'] == 'True' and int(c['solver_status']) == 0
    assert int(c['total_iterations']) == int(c['v1_iterations']) + int(c['additional_iterations']) <= 2000
    assert int(c['iteration_trace_rows']) == int(c['additional_iterations']) + 1
    assert float(c['final_objective']) <= float(c['v1_objective']) + 1e-12 * max(1, abs(float(c['v1_objective'])))
    assert abs(float(c['v1_objective']) - float(c['final_objective']) - float(c['objective_reduction'])) <= 1e-12
assert len(groups1) == 207 and len(groups2) == 69
for key, candidates in groups1.items():
    assert sorted(int(c['menu_index']) for c in candidates) == [0, 1, 2]
    chosen = [c['candidate_id'] for c in candidates if c['selected'] == 'True']
    assert chosen == [winner(candidates)]
for selected in seals['v1']['selected']:
    assert selected['candidate_id'] == winner(groups1[selected['key'], selected['method']])
changes = 0
for key, candidates in groups2.items():
    assert sorted(int(c['menu_index']) for c in candidates) == [0, 1, 2]
    primary = [c['candidate_id'] for c in candidates if c['primary_selected'] == 'True']
    secondary = [c['candidate_id'] for c in candidates if c['secondary_selected'] == 'True']
    assert primary == [winner(groups1[key, 'ce'])] and secondary == [winner(candidates)]
    changes += primary != secondary
for selected in seals['v2']['selected']:
    expected = winner(groups1[selected['key'], 'ce']) if selected['role'] == 'primary' else winner(groups2[selected['key']])
    assert selected['candidate_id'] == expected

map1 = {(r['key'], r['method']): r for r in t1}
map2 = {(r['key'], r['role']): r for r in t2}
paired = collections.Counter()
for r in t1 + t2:
    assert int(r['count']) == 550 and abs(float(r['accuracy']) - int(r['correct']) / 550) <= 1e-15
for r in t1:
    canonical = r['alias_of'] or r['key']
    assert r['candidate_id'] == winner(groups1[canonical, r['method']])
    if r['alias_of']:
        assert r['correct'] == map1[canonical, r['method']]['correct']
for r in t2:
    canonical = r['alias_of'] or r['key']
    expected = winner(groups1[canonical, 'ce']) if r['role'] == 'primary' else winner(groups2[canonical])
    assert r['candidate_id'] == expected
    if r['alias_of']:
        assert r['correct'] == map2[canonical, r['role']]['correct']
    if r['role'] == 'primary':
        assert r['fixed_v1_lambda'] == 'True'
        delta = int(r['correct']) - int(map1[r['key'], 'ce']['correct'])
        assert delta == int(r['new_only_correct']) - int(r['old_only_correct'])
        if not r['alias_of']:
            for name in ('prediction_disagreements', 'new_only_correct', 'old_only_correct'):
                paired[name] += int(r[name])
audit2 = load('audits/v2_audit.json')
assert paired['prediction_disagreements'] == audit2['counts']['primary_changed_test_predictions']
assert paired['new_only_correct'] == audit2['counts']['primary_new_only_correct']
assert paired['old_only_correct'] == audit2['counts']['primary_old_only_correct']
assert sum(int(c['additional_iterations']) for c in c2) == audit2['counts']['trace_accepted_iterations']

for group in rows('results/all_24_groups_summary.csv'):
    for label, data, column, choice in (('ridge', t1, 'method', 'ridge'), ('lda', t1, 'method', 'lda'),
            ('ce_v1', t1, 'method', 'ce'), ('ce_continued_primary', t2, 'role', 'primary'),
            ('ce_continued_secondary', t2, 'role', 'secondary')):
        subset = [r for r in data if r['arm'] == group['arm'] and r['mode'] == group['mode'] and r[column] == choice]
        assert sorted(int(r['seed']) for r in subset) == [65003, 65017, 65029]
        for metric in ('accuracy', 'macro_f1', 'nll', 'brier'):
            assert abs(statistics.mean(float(r[metric]) for r in subset) - float(group[label + '_' + metric + '_mean'])) <= 1e-12
        assert abs(statistics.stdev(float(r['accuracy']) for r in subset) - float(group[label + '_accuracy_sample_sd'])) <= 1e-12

arrays = load('results/remote_array_artifact_manifest.json')
assert not arrays['arrays_copied_into_repository'] and arrays['physical_files'] == len(arrays['files'])
assert arrays['total_bytes'] == sum(x['bytes'] for x in arrays['files'])
assert all(x['path'].startswith('/home/qian-qi/wsp-public-20261204/frozen_readout_') for x in arrays['files'])
executions = load('results/execution_receipts.json')
assert len(executions['records']) == 6
assert all(r['authoritative_status']['state'] == 'succeeded' and r['authoritative_status']['exit_code'] == 0
           and r['authoritative_status']['output_complete'] for r in executions['records'])
print(json.dumps({'passed': True, 'files_verified': len(manifest['files']), 'v1_candidates': len(c1),
    'continued_ce_candidates': len(c2), 'secondary_lambda_changes': changes,
    'primary_paired_counts': dict(paired), 'remote_array_artifact_files': arrays['physical_files'],
    'scope': 'offline publication identity and scalar evidence checks; separate original-host raw-array audits supplied'}, indent=2))
