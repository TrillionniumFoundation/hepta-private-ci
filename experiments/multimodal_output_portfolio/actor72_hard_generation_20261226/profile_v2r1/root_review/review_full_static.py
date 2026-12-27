"""Root readback of the frozen full profile; no candidate module is imported."""
from pathlib import Path
import hashlib
import json

ROOT = Path(__file__).resolve().parent
AUTHOR = ROOT.parent / 'ndu_actor72_hard_generation_profile_v1'
checks = []

def read(path):
    return json.loads(path.read_text())

def tool(value):
    assert value.get('isError') is not True
    return value.get('structuredContent') or json.loads(''.join(c['text'] for c in value['content'] if c['type'] == 'text'))

def check(name, condition):
    checks.append({'name': name, 'passed': bool(condition)})
    if not condition:
        raise AssertionError(name)

def pin(data):
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}

handoff = read(AUTHOR / 'FINAL_HANDOFF_V2R1.json')
status = tool(read(ROOT / 'FULL_STATIC_STATUS.original.json'))
logs = tool(read(ROOT / 'FULL_STATIC_LOGS.original.json'))
archive = tool(read(ROOT / 'FULL_STATIC_ARCHIVE.original.json'))
controls = tool(read(ROOT / 'FULL_STATIC_CONTROLS.original.json'))
check('complete success', status['state'] == 'succeeded' and status['exit_code'] == 0 and status['output_complete'] and status['output_durable'] and status['terminal_publication_confirmed'] and not status['timed_out'])
check('job identity', status['job_id'] == handoff['actual_static']['normal_job_id'] == logs['job_id'])
originals = {}
for item in controls['files']:
    data = item['text'].encode('utf-8')
    check('tool read hash ' + item['path'], pin(data) == {'bytes': item['size'], 'sha256': item['sha256']})
    originals[Path(item['path']).name] = data
for remote, local in [('STATIC_REPORT.json', 'REMOTE_STATIC_REPORT_FULL_V2R1.json'), ('STATIC_HANDOFF.json', 'REMOTE_STATIC_HANDOFF_FULL_V2R1.json'), ('NORMAL_CONTROLS.original.json', 'NORMAL_CONTROLS_FULL_V2R1.original.json')]:
    check('author copy ' + local, originals[remote] == (AUTHOR / local).read_bytes())
report = json.loads(originals['STATIC_REPORT.json'])
normal = json.loads(originals['NORMAL_CONTROLS.original.json'])
start = tool(normal['start_original'])
check('start identity', start['job']['id'] == status['job_id'] and start['launch']['ok'] and start['job']['launch_state'] == 'launched')
check('start request binding', start['job']['args'] == json.loads(normal['request_original_text'])['args'] and start['job']['idempotency_key'] == json.loads(normal['request_original_text'])['idempotency_key'])
for key in ['status_original', 'logs_original']:
    check('preserved normal ' + key, tool(normal[key])['job_id'] == status['job_id'])
check('status exact', tool(normal['status_original']) == status)
check('logs exact', tool(normal['logs_original']) == logs)
check('request exact', normal['request_original_text'].encode() == (AUTHOR / 'PREPARATION_REQUEST_FULL_V2R1.json').read_bytes())
for stream, count in [('stdout', 1329), ('stderr', 0)]:
    value = logs[stream]
    data = bytes.fromhex(value['bytes_hex'])
    check('full ' + stream, value['offset'] == 0 and value['size'] == value['next_offset'] == len(data) == count and value['eof'])
    check('durable ' + stream, status['log_bytes'][stream]['seen'] == count == status['log_bytes'][stream]['stored'] and status['log_synced'][stream] and not status['log_truncated'][stream] and status['log_errors'][stream] is None)
    (ROOT / ('FULL_STATIC_' + stream + '.original')).write_bytes(data)
check('stdout handoff identity', json.loads(bytes.fromhex(logs['stdout']['bytes_hex'])) == json.loads(originals['STATIC_HANDOFF.json']))
check('archive tool identity', archive['size'] == handoff['actual_static']['archive']['bytes'] and archive['sha256'] == handoff['actual_static']['archive']['sha256'])
check('packet identity', pin((AUTHOR / 'SOURCE_PACKET_FULL_V2R1.json').read_bytes()) == report['packet'])
check('no candidate import or science', report['candidate_imports'] == report['new_scientific_calls'] == report['target_reads'] == 0 and report['scientific_authorization_present'] is False)
check('full source cardinality', len(report['source_members']) == 69 and len(report['python_AST_compile_only']) == 53)
check('before after membership', report['source_members'] == report['source_after'])
for name, identity in report['source_members'].items():
    check('deployed source ' + name, pin((AUTHOR / 'full_profile_v2r1' / name).read_bytes()) == identity)
for name, identity in handoff['local_originals'].items():
    check('handoff local identity ' + name, pin((AUTHOR / name).read_bytes()) == {k: identity[k] for k in ['bytes', 'sha256']})
check('root source review', read(ROOT / 'SOURCE_REVIEW.json')['checks'] == 146)
result = {'schema': 'ndu.actor72.root-full-static-readback.v1', 'status': 'PASSED', 'checks': len(checks), 'job_id': status['job_id'], 'source_manifest_sha256': report['source_manifest_sha256'], 'executor_manifest_sha256': report['executor_manifest_sha256'], 'packet': report['packet'], 'source_members': 69, 'AST_only': 53, 'new_scientific_calls': 0, 'target_reads': 0, 'candidate_imports': 0, 'full_static_archive_locally_downloaded': False, 'archive_verification_scope': 'Author normal read every member; root independently checks whole file identity and direct report/normal/source identities.', 'import_metadata_correction': 'Consumer imports objective._ce/_context helpers; no recursive/native C0 calls. Frozen metadata is preserved with an explicit independent addendum.'}
(ROOT / 'FULL_STATIC_READBACK_CHECKS.json').write_text(json.dumps(checks, indent=2) + '\n')
(ROOT / 'FULL_STATIC_READBACK_REVIEW.json').write_text(json.dumps(result, indent=2) + '\n')
print(json.dumps(result))
