"""Root review of frozen source and actual interface evidence; no candidate import."""
from pathlib import Path
import ast
import hashlib
import json
import zipfile

B = Path(__file__).resolve().parents[1]
P = B / 'runtime_hia_numeric_dispatch_profile_v2'
O = Path(__file__).resolve().parent
checks = 0

def check(condition, label):
    global checks
    if not condition:
        raise ValueError(label)
    checks += 1

def pin(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}

def read(p):
    return json.loads(p.read_bytes())

def payload(p):
    d = read(p)
    return d.get('structuredContent') or json.loads(next(x['text'] for x in d['content'] if x['type'] == 'text'))

def function(path, name):
    nodes = [n for n in ast.parse(path.read_bytes()).body if isinstance(n, ast.FunctionDef) and n.name == name]
    check(len(nodes) == 1, name + ' unique')
    return ast.dump(nodes[0], include_attributes=False)

handoff = read(P / 'READY_HANDOFF.json')
for key in ('source_packet', 'review_packet', 'compact_manifest', 'publication_index', 'complete_local_compact'):
    ref = handoff[key]
    check(pin(Path(ref['path']).read_bytes()) == {k:ref[k] for k in ('bytes','sha256')}, key)
index = read(P / 'PUBLICATION_INDEX.json')
for ref in index['files']:
    check(pin(Path(ref['absolute_path']).read_bytes()) == {k:ref[k] for k in ('bytes','sha256')}, ref['relative_path'])
packet = read(P / 'FROZEN_SOURCE_PACKET.json')
for name, text in packet['files'].items():
    check((P / name).read_bytes() == text.encode(), 'source packet ' + name)
manifest = read(P / 'COMPACT_FILE_MANIFEST.json')
with zipfile.ZipFile(P / 'SOURCE_AND_ACTUAL_COMPACT.zip') as z:
    expected = {r['name']:r for r in manifest['members']}
    expected['COMPACT_FILE_MANIFEST.json'] = pin((P / 'COMPACT_FILE_MANIFEST.json').read_bytes())
    check(len(z.namelist()) == len(set(z.namelist())) == 412, '412 unique archive members')
    check(set(z.namelist()) == set(expected), 'exact compact archive inventory')
    for name, ref in expected.items():
        raw = z.read(name)
        check(pin(raw) == {k:ref[k] for k in ('bytes','sha256')}, 'archive SHA/CRC ' + name)
        check(raw == (P / name).read_bytes(), 'archive/local original ' + name)
new = {r['path']:r for r in read(P/'worker_v5/SOURCE_MANIFEST.json')['members']}
old = {r['path']:r for r in read(B/'runtime_hia_numeric_dispatch_profile_v1/provenance/WORKER_V4_SOURCE_MANIFEST.json')['members']}
check(set(new) == set(old), 'unchanged worker inventory')
changed = sorted(n for n in new if new[n] != old[n])
check(changed == ['python/worker_driver.py','rust/tests/worker_integration.rs'], 'only provenance record and test changed')
for name, ref in new.items():
    check(pin((P/'worker_v5'/name).read_bytes()) == {k:ref[k] for k in ('bytes','sha256')}, 'worker ' + name)
host = P/'r2/host_profile_v2r2'
mf = read(host/'SOURCE_MANIFEST.json')
for name, ref in mf['files'].items():
    check(pin((host/name).read_bytes()) == ref, 'host ' + name)
check(function(host/'run_dispatch.py','child_limits') == function(B/'runtime_hia_numeric_dispatch_profile_v1/source/host_profile_v1/run_dispatch.py','child_limits'), 'production scientific child limits unchanged')
check(function(host/'run_dispatch.py','dispatch_environment') == function(P/'host_profile_v2/run_dispatch.py','dispatch_environment'), 'tested propagation constructor unchanged')
text = (host/'run_dispatch.py').read_text()
check("normal_job_id=os.environ.get('HEPTA_RUNTIME_JOB_ID')" in text and 'env=dispatch_environment(normal_job_id)' in text, 'original environment source used')
check('preexec_fn=child_limits if execute else validation_child_limits' in text, 'validation budget does not alter science')
result = read(P/'actual_v2r2/originals/runtime_identity_qualification_v2r2/RESULT.json')
check(result['passed'] and result['error'] is None and not result['finalization_errors'], 'actual qualification result')
check(result['scientific_calls'] == 0 and result['result']['scientific_dispatches'] == 0, 'no corrected science yet')
check(result['result']['pure_cases'] == 4 and result['result']['pure_rejected'] == 3 and result['result']['rust_tests_passed'] == 1, 'inherited four plus one')
check(result['result']['new_pure_cases'] == result['result']['new_rust_tests'] == result['result']['old17_tests_replayed'] == 0, 'no redundant tests')
status = payload(O/'STATUS_ROOT.tool.json'); logs = payload(O/'LOGS_ROOT.tool.json')
check(status['job_id'] == logs['job_id'] == result['result']['normal_parent_job_id'] == '1a2b5f87867-d253-3a27b', 'same original normal')
check(status['state'] == 'succeeded' and status['exit_code'] == 0 and status['output_complete'] and status['output_durable'], 'normal terminal success')
for stream, count in [('stdout',532),('stderr',0)]:
    r = logs[stream]; raw = bytes.fromhex(r['bytes_hex'])
    check(r['offset'] == 0 and r['next_offset'] == r['size'] == len(raw) == count and r['eof'], stream + ' complete')
    check(status['log_bytes'][stream] == {'seen':count,'stored':count} and status['log_synced'][stream] and not status['log_truncated'][stream] and status['log_errors'][stream] is None, stream + ' durable')
    check(raw == (P/'actual_v2r2/normal/qualification_v2r2'/(stream+'.original')).read_bytes(), stream + ' original bytes')
check(result['source_bindings']['host_manifest'] == pin((host/'SOURCE_MANIFEST.json').read_bytes()), 'actual host binding')
check(result['source_bindings']['worker_manifest'] == pin((P/'worker_v5/SOURCE_MANIFEST.json').read_bytes()), 'actual worker binding')
out = {'schema':'ndu.root-runtime-identity-repair-review.v1','passed':True,'checks':checks,
       'changed_worker_members':changed,'compact_members':412,'source_files':len(packet['files']),
       'source_packet':pin((P/'FROZEN_SOURCE_PACKET.json').read_bytes()),
       'normal_job_id':status['job_id'],'original_scientific_V1_status':'FAILED',
       'original_preparation_status':'FAILED','interface_qualification':'succeeded',
       'new_model_native_codec_target_calls':0,'corrected_scientific_execution_started':False,
       'ready_for_source_publication_and_one_scientific_execution':True,
       'remote_large_archives_not_redownloaded':True}
(O/'ROOT_REVIEW.json').write_text(json.dumps(out,sort_keys=True,indent=2)+'\n')
print(json.dumps(out,sort_keys=True))
