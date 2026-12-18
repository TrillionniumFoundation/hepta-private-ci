"""Metadata-only audit of frozen Pocket4 ancestry, ACT membership and source identities."""
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone
from decimal import Decimal
import hashlib
import json

ROOT = Path(__file__).resolve().parent
PUBLIC = ROOT / 'public'
PUBLIC.mkdir(exist_ok=True)

def canonical(v):
    return json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode()

def digest(v):
    return hashlib.sha256(canonical(v)).hexdigest()

def write(name, value):
    p = PUBLIC / name
    b = (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()
    if p.exists():
        assert p.read_bytes() == b, 'Refuse changed audit output: ' + name
    else:
        p.write_bytes(b)
    return hashlib.sha256(b).hexdigest()

def utc(ms):
    return datetime.fromtimestamp(ms / 1000, timezone.utc).isoformat()

ledger = json.loads((ROOT / 'AUDIT_LEDGER.private.json').read_text())
supp = json.loads((ROOT / 'SUPPLEMENT_FINAL.private.json').read_text())
files = {**ledger['files'], **supp['files']}
for path, row in files.items():
    b = row['text'].encode()
    assert path == row['path'] and row['eof'] is True
    assert len(b) == row['size'] and hashlib.sha256(b).hexdigest() == row['sha256']
    assert row['version']

def get(suffix):
    values = [x for path, x in files.items() if path.endswith(suffix)]
    assert len(values) == 1, suffix
    return values[0]

def parsed(suffix):
    return json.loads(get(suffix)['text'])

job_id = 'c216bbf84a164b52050b719f352e5c5e4f4feab18de2015af1cfd1ed00aab286'
job = parsed('/control/jobs/' + job_id + '.json')
current = parsed('/candidates/' + job_id + '/artifact/candidate.json')
parent = parsed('/laya-candidates/resume-real-v3/candidate.json')
sibling = parsed('/laya-candidates/initial-real-v1/candidate.json')
assert current['parent_id'] == parent['candidate_id']
zero_root = digest({'base': parent['base_id'], 'profile': parent['profile'], 'adapter': 'ZERO_DELTA'})
assert zero_root == parent['parent_id'] == sibling['parent_id']
assert sibling['candidate_id'] != parent['candidate_id']
assert sibling['base_id'] == parent['base_id'] == current['base_id']
assert sibling['dataset_id'] == parent['dataset_id']

source = supp['ancestor_train_source']['structuredContent']
source_bytes = source['content'].encode()
source_sha = hashlib.sha256(source_bytes).hexdigest()
assert source_sha == parent['source_sha256']['train.py']
assert source_sha == '67fa9638278ec899afc7df6547539ffbae1f42df6619d6763362e2c7d5c4a7df'
assert hashlib.sha1(b'blob ' + str(len(source_bytes)).encode() + b'\0' + source_bytes).hexdigest() == source['sha']
assert "parent_id=digest({'base':base_id,'profile':PROFILE,'adapter':'ZERO_DELTA'})" in source['content']
assert 'load_verified_laya(directory,manifest)' in source['content']
assert 'cell=TradingDecisionCell(raw,base_id)' in source['content']

bindings = []
for path, row in files.items():
    prefix = job['runtime_directory'] + '/'
    if path.startswith(prefix):
        relative = path[len(prefix):]
        expected = job['runtime_sha256'][relative]
        assert expected == row['sha256']
        bindings.append({'source': relative, 'bytes': row['size'], 'sha256': expected,
                         'binding': 'CURRENT_JOB_RUNTIME_SHA256_EXACT'})
expected_blobs = {
    'common.py': '45b5e2a43d437cb50e4ac41320c4c18181749cda',
    'revisions.py': '85a31f3d4bf902b9c9cde4d22787eb3618510f29',
    '__init__.py': 'ba200d91f214e062ea7b0c86c47d1caf89ef8298',
}
for name, expected in expected_blobs.items():
    row = get('/site-packages/laya/' + name)
    b = row['text'].encode()
    actual = hashlib.sha1(b'blob ' + str(len(b)).encode() + b'\0' + b).hexdigest()
    assert actual == expected
    bindings.append({'source': 'installed_laya/' + name, 'bytes': len(b), 'sha256': row['sha256'],
                     'git_blob_sha1': actual, 'binding': 'DEPLOYED_CODE_BLOBS_EXACT'})
bindings.append({'source': 'ancestor_train.py', 'bytes': len(source_bytes), 'sha256': source_sha,
                 'git_blob_sha1': source['sha'], 'binding': 'PARENT_CANDIDATE_SOURCE_SHA256_EXACT',
                 'url': source['display_url']})

act_bytes = (ROOT / 'closed-action-source.private.json').read_bytes()
info = supp['closed_action_info']
assert len(act_bytes) == info['size'] == 969972
assert hashlib.sha256(act_bytes).hexdigest() == info['sha256'] == current['closed_action_source_sha256']
act = json.loads(act_bytes)
assert digest({k:v for k,v in act.items() if k != 'source_id'}) == act['source_id']
assert act['source_id'] == current['closed_action_source_id'] == job['closed_action_source_id']
assert act['parent_id'] == parent['candidate_id']
manifest = act['closed_source']['manifest']
rows = act['closed_source']['rows']
assert digest({k:v for k,v in manifest.items() if k != 'manifest_id'}) == manifest['manifest_id']
assert digest(rows) == manifest['rows_digest']
assert manifest['training_rows'] == len(rows) == 394
assert manifest['not_independent_future_evaluation'] is True
assert manifest['training_cutoff_ms'] == act['training_cutoff_ms']
assert len({r['row_id'] for r in rows}) == len(rows)
assert len({r['input_id'] for r in rows}) == len(rows)
assert len({(r['anchor_ms'], r['state']['horizon_sec']) for r in rows}) == len(rows)
assert rows == sorted(rows, key=lambda r: (r['anchor_ms'], r['row_id']))
for r in rows:
    assert r['row_id'] == digest([r['plan_id'], r['slot'], r['prediction_sha256'], r['outcome_sha256']])
    assert r['input_id'] == digest(r['state'])
    assert r['parent_id'] == parent['candidate_id'] and r['broker_orders_sent'] == 0
    assert r['parent_correct'] == (max(range(7), key=lambda i: r['frozen_parent_probs'][i]) == r['target_class'])
    state = r['state']
    assert state['anchor_ms'] == r['anchor_ms'] and state['horizon_sec'] == 300
    assert state['columns'] == ['offset_ms', 'bid', 'ask']
    assert set(state) == {'anchor_ms','columns','horizon_sec','instrument','quantity','quotes','reference_mid'}
    q = state['quotes']; offsets = [x[0] for x in q]
    assert 6 <= len(q) <= 24 and offsets == sorted(set(offsets)) and offsets[-1] == 0 and offsets[0] >= -600000
    prices = [(Decimal(x[1]), Decimal(x[2])) for x in q]
    assert all(b.is_finite() and a.is_finite() and 0 < b <= a for b,a in prices)
    assert abs(Decimal(str(state['reference_mid'])) - sum(prices[-1])/2) <= Decimal('0.000000000001')
    assert r['anchor_ms'] + 300000 <= r['future_outcome_available_ms'] <= act['training_cutoff_ms']

# Independently re-evaluate only the documented deterministic row selection.
groups = {True:[r for r in rows if r['parent_correct']], False:[r for r in rows if not r['parent_correct']]}
minority = True if len(groups[True]) <= len(groups[False]) else False
count = min(20, len(groups[minority]))
chosen = [groups[minority][(len(groups[minority])-1)*i//(count-1)] for i in range(count)]
remaining = list(groups[not minority]); pairs = []
for row in chosen:
    opposite = min(remaining, key=lambda v: (abs(v['anchor_ms']-row['anchor_ms']), v['anchor_ms'], v['row_id']))
    remaining.remove(opposite)
    pairs.append([row['row_id'],opposite['row_id']] if minority else [opposite['row_id'],row['row_id']])
by_id = {r['row_id']:r for r in rows}
pairs.sort(key=lambda pair: by_id[pair[0]]['anchor_ms'])
assert pairs == act['pair_row_ids']
flat = [key for pair in pairs for key in pair]
assert len(flat) == len(set(flat)) == 40
calibration = [r['row_id'] for r in rows if r['row_id'] in set(flat)]
assert calibration == act['calibration_row_ids']
current_ids = json.loads((PUBLIC / 'CURRENT_ACT_TRAINING_IDS.json').read_text())
assert current_ids == flat
assert set(current['action_phase']['unique_row_ids']) == set(flat)
assert current['action_phase']['source_id'] == act['source_id']
profile = current['action_training_profile']
assert profile['training_row_ids_digest'] == digest(calibration)
assert profile['training_rows'] == 40 and profile['labels'] == {'ACT_correct':20,'ESCALATE_wrong':20}
pins = act['original_file_pins']; pin_sha = {r['sha256'] for r in pins}
assert len(pins) == 116
for key in flat:
    assert by_id[key]['prediction_sha256'] in pin_sha and by_id[key]['outcome_sha256'] in pin_sha
presentations = [key for step in current['action_phase']['steps'] for key in step['closed_action_row_ids']]
assert Counter(presentations) == Counter({key:4 for key in flat})
assert current['action_phase']['applied_steps'] == current['action_phase']['attempted_steps'] == 80
assert current['action_phase']['rolled_back_steps'] == 0
assert current['action_phase']['gradient_presentations'] == len(presentations) == 160

observed = json.loads((PUBLIC / 'OBSERVED_SAMPLE_INDEX.json').read_text())
obs_inputs = {r['input_id'] for r in observed}
obs_anchors = {r['anchor_ms'] for r in observed}
obs_row_ids = {digest([r['plan_id'],r['slot'],r['prediction_file_sha256'],r['outcome_file_sha256']]) for r in observed}
all_inputs = {r['input_id'] for r in rows}; chosen_inputs = {by_id[k]['input_id'] for k in flat}
all_anchors = {r['anchor_ms'] for r in rows}; chosen_anchors = {by_id[k]['anchor_ms'] for k in flat}
overlaps = {
    'observed62_vs_act_selected40_input_ids': len(obs_inputs & chosen_inputs),
    'observed62_vs_act_source394_input_ids': len(obs_inputs & all_inputs),
    'observed62_vs_act_selected40_anchor_ids': len(obs_anchors & chosen_anchors),
    'observed62_vs_act_source394_anchor_ids': len(obs_anchors & all_anchors),
    'observed62_vs_act_selected40_original_row_ids': len(obs_row_ids & set(flat)),
    'observed62_vs_act_source394_original_row_ids': len(obs_row_ids & set(by_id)),
}
assert not any(overlaps.values())
act_index = [{
    'row_id':r['row_id'], 'input_id':r['input_id'], 'plan_id':r['plan_id'], 'slot':r['slot'],
    'anchor_ms':r['anchor_ms'], 'anchor_utc':utc(r['anchor_ms']),
    'future_outcome_available_ms':r['future_outcome_available_ms'],
    'prediction_sha256':r['prediction_sha256'], 'outcome_sha256':r['outcome_sha256'],
    'original_outcome_receipt':r['original_outcome_receipt'],
    'parent_correct':r['parent_correct'], 'selected_for_actual_act_training':r['row_id'] in set(flat),
    'actual_gradient_presentations':Counter(presentations)[r['row_id']],
    'observed62_input_intersection':r['input_id'] in obs_inputs,
} for r in rows]
write('ACT_SOURCE_394_INDEX.json',act_index)
write('SOURCE_BINDINGS.json',bindings)
ancestry = {
    'schema':'hepta.pocket4.actual-lineage-audit.v1',
    'current_candidate_id':current['candidate_id'], 'current_adapter_sha256':current['adapter_sha256'],
    'parent_candidate_id':parent['candidate_id'], 'parent_adapter_sha256':parent['adapter_sha256'],
    'parent_manifest_sha256':get('/laya-candidates/resume-real-v3/candidate.json')['sha256'],
    'zero_delta_root_recipe':{'base':parent['base_id'],'profile':parent['profile'],'adapter':'ZERO_DELTA'},
    'computed_zero_delta_root':zero_root, 'declared_root_exact_match':True,
    'parent_training_source_sha256':source_sha, 'parent_training_source_matches_pin':True,
    'parent_source_loads_full_base_then_zero_adapter':True,
    'initial_real_v1_is_sibling_not_parent':True, 'sibling_candidate_id':sibling['candidate_id'],
    'ancestor_training_dataset_id':parent['dataset_id'],
    'ancestor_training_dataset_bytes_obtained':False,
    'ancestor_training_row_id_intersection_proven':False,
    'parent_recorded_unique_gradient_rows':parent['measurement']['optimizer_rows_unique'],
    'parent_recorded_scored_rows':parent['measurement']['scored_rows'],
    'parent_recorded_training_steps':len(parent['measurement']['steps']),
    'parent_training_cutoff_utc':utc(parent['window']['training_end_ms']),
    'parent_record_created_utc':utc(parent['created_at_ms']),
    'upstream_training_corpus_attested':False,
    'source_identity_is_not_claim_of_unexposed_holdout':True,
}
write('LINEAGE_AUDIT.json',ancestry)
act_result = {
    'schema':'hepta.pocket4.closed-act-actual-membership.v1',
    'source_sha256':info['sha256'],'source_bytes':len(act_bytes),'source_version':info['version'],
    'source_id':act['source_id'],'manifest_id':manifest['manifest_id'],'rows_digest':manifest['rows_digest'],
    'all_source_rows':len(rows),'closed_plans_in_source':manifest['closed_plans_in_scope'],
    'source_labels':{'ACT_correct':len(groups[True]),'ESCALATE_wrong':len(groups[False])},
    'selected_rows':len(flat),'selected_labels':profile['labels'],'pairs':len(pairs),
    'actual_applied_steps':80,'actual_gradient_presentations':160,
    'presentations_per_unique_selected_row':4,'deterministic_selection_matches':True,
    'source_id_rows_manifest_and_row_ids_verified':True,'recorded_original_file_pins':len(pins),
    'original_pin_file_contents_rehashed_in_this_audit':0,
    'original_pins_limit':'Exact source file contains hashes, but this audit did not reread all 116 referenced original files.',
    'first_source_anchor_utc':utc(min(r['anchor_ms'] for r in rows)),
    'last_source_outcome_available_utc':utc(max(r['future_outcome_available_ms'] for r in rows)),
    'source_training_cutoff_utc':utc(act['training_cutoff_ms']),
    'first_observed62_anchor_utc':utc(min(r['anchor_ms'] for r in observed)),
    'milliseconds_from_act_source_cutoff_to_observed62_first_anchor':min(r['anchor_ms'] for r in observed)-act['training_cutoff_ms'],
    'overlaps':overlaps, 'fresh_holdout_claim':False,'promotion_authority':False,
    'model_forwards':0,'optimizer_calls':0,'model_edits':0,
}
write('ACT_SOURCE_AUDIT.json',act_result)

old = json.loads((PUBLIC / 'RESULT.json').read_text())
result = dict(old)
for summary in result['historical_jobs']:
    qual = parsed('/evaluation/' + summary['job_id'] + '/qualification.json')
    assert qual['state'] == 'REJECTED'
    summary['historical_status'] = qual['state']
result.update({
    'schema':'hepta.pocket4.historical-observation-audit.v2',
    'v1_result_sha256':hashlib.sha256((PUBLIC/'RESULT.json').read_bytes()).hexdigest(),
    'v2_change':'Add actual ACT394/40 membership, exact zero-delta ancestry and installed-code bindings; correct historical status key from status/decision to state.',
    'audited_complete_small_file_count':len(files),
    'current_act_raw_source_rows_reconstructed':len(rows),
    'current_act_actual_selected_rows_reconstructed':len(flat),
    'current_act_source394_input_intersection_count':overlaps['observed62_vs_act_source394_input_ids'],
    'current_act_selected40_input_intersection_count':overlaps['observed62_vs_act_selected40_input_ids'],
    'zero_delta_parent_root_recomputed':True,
    'parent_actual_gradient_rows_recorded':ancestry['parent_recorded_unique_gradient_rows'],
    'parent_actual_scored_rows_recorded':ancestry['parent_recorded_scored_rows'],
    'deployed_runtime_source_files_verified':sum(x['binding']=='CURRENT_JOB_RUNTIME_SHA256_EXACT' for x in bindings),
    'installed_laya_code_blob_files_verified':3,
    'still_not_fresh_holdout':True,
    'current_act_source_raw_original_pin_files_rehashed':0,
    'model_forwards':0,'model_edits':0,'optimizer_or_solver_calls':0,
})
write('RESULT_V2.json',result)
print(json.dumps({'result':'PASS_METADATA_AUDIT','files':len(files),'source_bindings':len(bindings),
                  'act_source_rows':len(rows),'selected_act_rows':len(flat),'overlaps':overlaps,
                  'parent_zero_delta_root':zero_root,'parent_gradient_rows':ancestry['parent_recorded_unique_gradient_rows'],
                  'parent_scored_rows':ancestry['parent_recorded_scored_rows'],'model_forwards':0},ensure_ascii=False))
