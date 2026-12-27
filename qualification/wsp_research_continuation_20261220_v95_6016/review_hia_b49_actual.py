"""Read preserved results only; do not execute HIA, a model, or an owner."""
import hashlib
import json
from pathlib import Path
import zipfile

ROOT = Path(__file__).resolve().parent
B = ROOT.parent / 'root_wsp_v72/native_cohort3072_v76/hia_owned_bridge_v86_recovered/f64_target012_source_plan_v10/fresh_quality_v11/hia_numeric_preflight_v12/transaction_preflight_v13/b49_specialization_v1/normal_carrier_v1'
def sha(b):
    return hashlib.sha256(b).hexdigest()
def read(p):
    return json.loads(p.read_bytes())
def rpc(p):
    r = read(p)
    assert not r.get('isError', False)
    return json.loads(r['content'][0]['text'])
def pin(b):
    return {'bytes': len(b), 'sha256': sha(b)}

recovery = read(B / 'afteronly_collect_v1/RECOVERY_RESULT.json')
archive = B / 'afteronly_collect_v1/RETAINED_B49_PREFLIGHT_EVIDENCE_V13.private.zip'
assert pin(archive.read_bytes()) == recovery['archive']
with zipfile.ZipFile(archive) as z:
    assert z.testzip() is None
    idx = json.loads(z.read('EXPORT_MANIFEST.json'))
    records = idx['records']
    assert len(records) == 142 and len(z.namelist()) == 143
    assert sum(x['bytes'] for x in records) == 4115641
    assert len({x['path'] for x in records}) == len(records)
    for r in records:
        assert pin(z.read(r['path'])) == {k:r[k] for k in ('bytes','sha256')}
    rb = z.read('RESULT.json')
    qb = z.read('ACTUAL_CASE_QUALIFICATION.json')
    assert rb == (B / 'actual_execute_v1/RESULT.json').read_bytes()
    assert qb == (B / 'actual_execute_v1/ACTUAL_CASE_QUALIFICATION.json').read_bytes()
    result, q = json.loads(rb), json.loads(qb)
    protocol = read(B / 'frozen_v1/staged/PROTOCOL.json')
    assert result['completed'] and result['passed'] and len(q['rows']) == 26
    assert result['actual_certificate_oracle_matches'] == 52
    seen = set()
    for row in q['rows']:
        i, name = row['index'], row['name']
        assert (row['role'], i) not in seen
        seen.add((row['role'],i))
        assert name == protocol['case_names'][i]
        stem = f'cases/{i:02d}-{name}'
        inp = z.read(stem + '.input.bin')
        oracle = z.read(stem + '.oracle-certificate.bin')
        assert len(oracle) == 640
        for kind in ('VM','native'):
            actual = row[kind]
            assert actual['status'] == protocol['expected_statuses'][i]
            assert actual['actual_input_sha256'] == sha(inp)
            assert actual['actual_complete_certificate_sha256'] == sha(oracle)
        assert row['VM']['actual_work_sha256'] == row['native']['actual_work_sha256']
    assert seen == {(role,i) for role in ('baseline','candidate') for i in range(13)}
    assert max(x['VM']['actual_VM_steps'] for x in q['rows']) == 110023
    selections = [json.loads(z.read(n)) for n in z.namelist() if n.startswith('SELECTION_') and n.endswith('.json')]
    assert len(selections) == 16
    for s in selections:
        assert s['required_environment_selectors_absent'] and not s['selectors_modified']
        assert s['reference_wrapper_actually_selected']
        assert s['active_byte_wrapper_owner'] is None
        assert s['selected_byte_wrapper_owner'] is None
    assert q['norm_limb_bytes_returned_through_normal_measurements'] is False
status = rpc(B / 'actual_execute_v1/STATUS_01.private.json')
io = rpc(B / 'actual_execute_v1/READ_01.private.json')
assert status['state'] == 'succeeded' and status['exit_code'] == 0
assert status['output_complete'] and status['output_durable'] and not status['timed_out']
out = bytes.fromhex(io['stdout']['bytes_hex'])
err = bytes.fromhex(io['stderr']['bytes_hex'])
assert io['stdout']['eof'] and io['stderr']['eof'] and not err
assert json.loads(out)['result'] == pin(rb)
public = read(B / 'public_v95/PUBLICATION_MAP.json')
assert len(public['files']) == 27
for r in public['files']:
    assert pin(Path(r['source']).read_bytes()) == {k:r[k] for k in ('bytes','sha256')}
assert sum(r['bytes'] for r in public['files']) == 300491
review = {
    'schema': 'hepta.wsp.root-b49-native-actual-review.v95',
    'passed': True,
    'authoritative_job_id': status['job_id'],
    'terminal_exit_code': 0,
    'original_archive': pin(archive.read_bytes()),
    'complete_originals_checked': 142,
    'complete_original_bytes_checked': 4115641,
    'original_result': pin(rb),
    'original_qualification': pin(qb),
    'cases_per_role': 13,
    'VM_calls': 26,
    'native_calls': 26,
    'full_640_byte_output_matches': 52,
    'maximum_VM_steps': 110023,
    'normal_selector_checks': 16,
    'normal_byte_wrapper_selection': 'Unmodified default reference byte wrapper; no installed owner selected. Native code execution is separately evidenced by the ordinary HIA evaluation measurements.',
    'review_correction': 'An initial read-only review incorrectly expected the byte-wrapper selection flag to be false. All 16 saved records instead show the explicitly frozen default reference wrapper. No scientific execution was repeated.',
    'public_files_hash_checked': 27,
    'new_native_or_model_or_parameter_calls_during_this_review': 0,
    'scope': 'Native exact-integer norm qualification on fixed original-parent B49 cases. Normal measurements returned full-output digests; not the raw norm limbs. The retained repair case is V94 F64, not V95 RN32.',
    'native_kernel_calls_Agent_PMF_solver_or_parameter_transactions': 0,
    'full_historical_cost_complete': False,
}
target = ROOT / 'HIA_B49_NATIVE_ACTUAL_ROOT_REVIEW.json'
target.write_text(json.dumps(review,ensure_ascii=False,sort_keys=True,indent=2)+'\n')
print(json.dumps({'review':pin(target.read_bytes()),'passed':True,'originals':142,'comparisons':52}))
