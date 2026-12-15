"""Post-result, checksum/arithmetic-only replay; not a model/full-trace test."""
from pathlib import Path
from fractions import Fraction as F
import gzip
import hashlib
import json
import tarfile
import io
import runpy

ROOT = Path(__file__).resolve().parent
manifest = json.loads((ROOT/'MANIFEST.json').read_text())
for row in manifest['files']:
    b = (ROOT/row['path']).read_bytes()
    assert len(b) == row['bytes'] and hashlib.sha256(b).hexdigest() == row['sha256'], row['path']
records = {}
for name, digest in [
    ('native', '0f868a73df7a6e84f8217b5cbd8d352ce2fb5ac1bba3f2a9b8c8ebf91b42734d'),
    ('independent', '2c5eb8ba5627e2c00a29a00d16de69603d636f1296746944cd3639222a544632')]:
    raw = gzip.decompress((ROOT/'results'/f'{name}.RESULT.json.gz').read_bytes())
    assert hashlib.sha256(raw).hexdigest() == digest
    records[name] = json.loads(raw)
n, i = records['native'], records['independent']
assert n['status'] == i['status'] == 'PASS'
assert n['complete_planned_batch'] and len(n['calls']) == 128 and len(n['worlds']) == 256
assert n['inputs_and_source_unchanged'] and i['inputs_unchanged']
assert n['optimizer_calls'] == n['new_draws'] == n['owner_calls'] == 0
assert i['neural_forwards'] == i['optimization_calls'] == i['new_draws'] == 0
assert i['producer_imports'] is False and i['full_encoder_independently_replayed'] is False
assert i['check_count'] == sum(i['checks'].values()) == 6862473
means = {}
for arm in ('LL', 'LR', 'RL', 'RR'):
    rows = [r for r in n['worlds'] if r['arm'] == arm]
    assert len(rows) == 64
    means[arm] = tuple(sum((F(r['root_gain']['exact'][j]) for r in rows), F())/64 for j in (0, 1))
    assert list(map(str, means[arm])) == n['arm_summary'][arm]['uniform_root_mean']['exact']
    assert sum(r['states'] for r in rows) == i['summary'][arm]['states'] == 29215
    for field, independent_field in [('changed_actions','changed_actions'), ('certified_negative_states','negative_states'), ('unresolved_states','unresolved_states')]:
        assert sum(r[field] for r in rows) == n['arm_summary'][arm][field] == i['summary'][arm][independent_field]
    lo, hi = map(F, i['summary'][arm]['mean_exact'])
    assert means[arm][0] <= lo <= hi <= means[arm][1]
assert means['LL'] == (F(0), F(0)) and n['arm_summary']['LL']['changed_actions'] == 0
assert n['regenerated_LL_no_action_change_gate'] and i['regenerated_LL_no_action_change_gate']
plan = json.loads((ROOT/'execution/EXECUTION_PLAN_v3.json').read_bytes())
for name, coefficients in plan['factorial_contrasts'].items():
    lo = sum((c*means[a][0 if c >= 0 else 1] for a, c in coefficients.items()), F())
    hi = sum((c*means[a][1 if c >= 0 else 0] for a, c in coefficients.items()), F())
    assert [str(lo), str(hi)] == n['factorial_contrasts'][name]['exact']
    il, ih = map(F, i['factorial_contrasts'][name]['exact'])
    assert lo <= il <= ih <= hi
assert hashlib.sha256((ROOT/'execution/EXECUTION_PLAN_v3.json').read_bytes()).hexdigest() == n['execution_plan']['sha256']
assert hashlib.sha256((ROOT/'execution/run_native_v3.py').read_bytes()).hexdigest() == plan['run_native_sha256']
assert hashlib.sha256((ROOT/'execution/independent_readback_v3.py').read_bytes()).hexdigest() == plan['independent_readback_sha256']
menu = json.loads((ROOT/'construction/physics_menu.json').read_bytes())
reconstructed, raw_tar, _, storage_receipt = runpy.run_path(str(ROOT/'reconstruct_sources.py'))['reconstruct']()
with tarfile.open(fileobj=io.BytesIO(raw_tar), mode='r:') as archive:
    for row in menu['candidates']:
        name = "inputs/TRAINED_MODEL.json" if row["arm"] == "original" else f"proposals/{row['arm']}.json"
        b = archive.extractfile(name).read()
        assert len(b) == row['bytes'] and hashlib.sha256(b).hexdigest() == row['sha256']
print(json.dumps({'status':'PASS','archived_files':len(manifest['files']),
 'scope':'checksums and exact aggregate arithmetic only; no model or full trace replay',
 'source_storage_reconstruction':storage_receipt,
 'native_requests_recorded':128,'candidate_worlds_recorded':256,'new_model_calls':0}, sort_keys=True))
