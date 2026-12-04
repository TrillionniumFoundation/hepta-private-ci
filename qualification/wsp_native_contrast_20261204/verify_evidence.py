"""Offline integrity and complete-coverage checks; remote replay is a separate receipt."""
import csv
from fractions import Fraction
import hashlib
import json
from pathlib import Path
import re

ROOT = Path(__file__).resolve().parent
sha = lambda raw: hashlib.sha256(raw).hexdigest()
read = lambda path: json.loads((ROOT/path).read_text())
manifest = read('MANIFEST.json')
for item in manifest['files']:
    raw = (ROOT/item['path']).read_bytes()
    assert len(raw)==item['bytes'] and sha(raw)==item['sha256'],item['path']
actual_files = {str(p.relative_to(ROOT)) for p in ROOT.rglob('*') if p.is_file()}
assert actual_files == {item['path'] for item in manifest['files']} | {'MANIFEST.json'}
plan = read('PLAN.json')
plan_sha = sha((ROOT/'PLAN.json').read_bytes())
assert plan_sha == 'a21499d6892c1beb4d1f535ac0c7efd70120fc132a56b8e20d0fc4a5c7274c47'
assert sha((ROOT/'PLAN.md').read_bytes())==plan['narrative_sha256']
assert sha((ROOT/'PRIOR_WORK.md').read_bytes())==plan['prior_work_sha256']
for name,digest in plan['executed_sources'].items():
    assert sha((ROOT/'executed_sources'/name).read_bytes())==digest
summary = read('results/SUMMARY.json')
audit = read('results/INDEPENDENT_REPLAY.json')
receipt = read('results/EXECUTION_RECEIPT.json')
assert summary['plan_sha256']==audit['plan_sha256']==receipt['plan_sha256']==plan_sha
assert summary['passed'] is False and audit['passed'] is True and audit['qualification_passed'] is False
assert receipt['qualification_passed'] is False
assert sha((ROOT/'executed_sources/audit_contrast.py').read_bytes())==audit['executed_audit_source_sha256']
for original in read('results/original_file_manifest.json'):
    if original['name']!='RESULT.json':
        raw=(ROOT/'results'/original['name']).read_bytes()
        assert len(raw)==original['bytes'] and sha(raw)==original['sha256']
assert receipt['result']['sha256']==audit['result_sha256']=='d82d7f3f45765a4eab323fedc0a24a58041c93a8ae863b395f99c887df0ee513'
rows=list(csv.DictReader((ROOT/'results/comparisons.csv').open()))
assert len(rows)==3564
keys=set()
groups={}
head_totals={}
for row in rows:
    key=tuple(row[k] for k in ('key','method','split','candidate','baseline'))
    assert key not in keys
    keys.add(key)
    n=int(row['rows'])
    assert n=={'fit':1845,'validation':275,'test':550}[row['split']]
    assert int(row['margin_certified_rows'])+int(row['margin_inconclusive_rows'])==n
    passed=all(int(row[k])==0 for k in ('argmax_disagreements','logit_threshold_failed_rows','probability_threshold_failed_rows'))
    assert (row['passed']=='True')==passed
    assert int(row['stored_counterexamples'])==min(128,int(row['failed_rows']))
    assert (row['counterexamples_truncated']=='True')==(int(row['failed_rows'])>128)
    groups.setdefault((row['candidate'],row['baseline']),[]).append(row)
    head_totals.setdefault((row['key'],row['method']),[]).append(row)
assert len(groups)==11 and len(head_totals)==108 and all(len(v)==33 for v in head_totals.values())
for row in summary['grouped_comparisons']:
    cells=groups[row['candidate'],row['baseline']]
    assert len(cells)==row['comparison_endpoints']==324
    for key,column in [('rows','rows'),('argmax_disagreements','argmax_disagreements'),
        ('margin_certified_rows','margin_certified_rows'),('margin_inconclusive_rows','margin_inconclusive_rows'),
        ('centered_logit_threshold_failed_rows','logit_threshold_failed_rows'),
        ('probability_threshold_failed_rows','probability_threshold_failed_rows')]:
        assert row[key]==sum(int(c[column]) for c in cells)
    maximum=max(Fraction(int(c['max_normalized_error_num']),int(c['max_normalized_error_den'])) for c in cells)
    expected=row['maximum_row_normalized_error']
    assert maximum==Fraction(int(expected['numerator']),int(expected['denominator']))
    assert row['maximum_probability_absolute_error']==max(float(c['max_probability_absolute_error']) for c in cells)
    assert row['failed_comparisons']==sum(c['passed']=='False' for c in cells)
assert sum(int(r['rows']) for r in rows)==audit['comparison_rows']==3171960
assert sum(int(r['argmax_disagreements']) for r in rows)==audit['observed_argmax_disagreements']==28
assert sum(int(r['margin_certified_rows']) for r in rows)==audit['exact_margin_certified_rows']==3171718
assert sum(r['passed']=='False' for r in rows)==audit['failed_comparisons']==112
for head in summary['per_head']:
    cells=head_totals[head['key'],head['method']]
    assert head['failed_comparisons']==sum(r['passed']=='False' for r in cells)
    if head['method']!='lda':assert head['failed_comparisons']==0
assert sum(h['failed_comparisons']>0 for h in summary['per_head'])==7
tensor_rows=list(csv.DictReader((ROOT/'results/tensor_manifest.csv').open()))
tensor_keys=set()
for row in tensor_rows:
    key=tuple(row[k] for k in ('key','method','split','path','kind'))
    assert key not in tensor_keys
    tensor_keys.add(key)
    assert re.fullmatch('[0-9a-f]{64}',row['sha256'])
    assert int(row['classes'])==12 and int(row['n'])=={'fit':1845,'validation':275,'test':550}[row['split']]
    assert row['dtype'] in ('<f4','<f8') and int(row['bytes'])==int(row['n'])*12*int(row['dtype'][-1])
assert len(tensor_keys)==audit['score_probability_tensor_hashes_replayed']==5184
models=read('results/compiled_model_manifest.json')
assert len(models)==108 and {(m['key'],m['method']) for m in models}==set(head_totals)
for label in ('producer','independent_replay','deployment'):
    terminal=read('results/SUPERVISOR_RECEIPTS.json')[label]['terminal']
    assert terminal['state']=='succeeded' and terminal['exit_code']==0 and terminal['output_complete']
print(json.dumps({'passed':True,'files_verified':len(manifest['files']),
    'heads':108,'comparison_endpoints':3564,'tensor_manifests':5184,
    'audit_passed':True,'qualification_passed':False,'failing_heads':7,
    'failed_comparisons':112,'no_remote_arithmetic_replay_claimed_by_this_offline_check':True},sort_keys=True))
