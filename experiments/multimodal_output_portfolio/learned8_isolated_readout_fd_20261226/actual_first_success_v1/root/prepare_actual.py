"""Bind the published source and the completed static preparation to one run."""
from pathlib import Path
import base64
import hashlib
import json

WORK = Path('/workspace/scratch/29c21622cfa1')
OUT = WORK / 'root_isolated_readout_actual'
PRE = OUT / 'prelaunch'
SRC = WORK / 'root_isolated_readout_native_v1'
REMOTE = '/home/qian-qi/work/ndu-isolated-readout-native-29c21622-20261226-v1'
COMMIT = '316842f40c4719b39180571e70905430775cbc4f'

def load(path):
    return json.loads(path.read_bytes())

def record(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}

def write(path, value):
    raw = (json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True) + '\n').encode()
    if path.exists():
        assert path.read_bytes() == raw, str(path)
    else:
        path.write_bytes(raw)
    return record(raw)

checks = []
def check(name, condition):
    checks.append({'name': name, 'passed': bool(condition)})
    if not condition:
        write(OUT / 'PRELAUNCH_CHECKS.json', checks)
        raise AssertionError(name)

status = load(PRE / 'static_status.parsed.json')
check('static actual normal success', status['job_id'] == '1a2b5494e06-d253-38169'
      and status['state'] == 'succeeded' and status['exit_code'] == 0
      and status['output_complete'] and status['output_durable']
      and not status['timed_out'] and not status['cancelled'] and not status['automatic_retry'])
logs = load(PRE / 'static_logs.parsed.json')
for stream, size in [('stdout', 611), ('stderr', 0)]:
    d = logs[stream]
    raw = bytes.fromhex(d['bytes_hex'])
    check('complete static ' + stream, d['eof'] and d['offset'] == 0
          and d['next_offset'] == size and d['size'] == size and len(raw) == size
          and status['log_bytes'][stream] == {'seen': size, 'stored': size}
          and status['log_synced'][stream] and not status['log_truncated'][stream]
          and status['log_errors'][stream] is None)
    (PRE / ('STATIC_' + stream + '.original')).write_bytes(raw)

remote_files = {}
for group in ['static_controls', 'source_critical']:
    data = load(PRE / (group + '.parsed.json'))
    check(group + ' full response', data['truncated'] is False)
    for item in data['files']:
        raw = item['text'].encode()
        relative = item['path'][len(REMOTE) + 1:]
        check('complete direct bytes ' + relative, item['path'].startswith(REMOTE + '/')
              and item['eof'] and record(raw) == {'bytes': item['size'], 'sha256': item['sha256']})
        path = PRE / 'direct_originals' / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(raw)
        remote_files[relative] = raw
        if relative.startswith(('source/', 'executor/')):
            check('remote equals published local ' + relative, (SRC / relative).read_bytes() == raw)

receipt = json.loads(remote_files['STATIC_RECEIPT.json'])
check('receipt equals complete normal stdout', receipt == json.loads((PRE / 'STATIC_stdout.original').read_bytes()))
check('static receipt success', receipt['passed'] and receipt['error'] is None
      and receipt['finalization_errors'] == [] and receipt['full_member_SHA_CRC_EOF']
      and receipt['AST_count'] == 104 and receipt['candidate_imports'] == 0
      and receipt['fixture_calls'] == 0 and receipt['model_calls'] == 0)
archive = load(PRE / 'static_archive.parsed.json')
check('complete static archive separately identified',
      receipt['archive'] == {'bytes': archive['size'], 'sha256': archive['sha256']}
      and archive['path'] == REMOTE + '.static.original.zip')
check('source packet static identity', record((SRC / 'SOURCE_PACKET.json').read_bytes()) == receipt['source_packet'])
check('static member manifest exact', record(remote_files['STATIC_FILE_MANIFEST.json']) == receipt['manifest'])

published = load(WORK / 'root_stage446/PUBLICATION_STATE.json')
check('publication actual branch verified', published['commit'] == COMMIT and published['verified']
      and published['branch_updated'] and published['groups_completed'] == published['group_count'] == 9)
prefix = published['prefixes']['isolated']
manifest_records = {}
maps = {}
for directory, manifest_name in [('source', 'SOURCE_MANIFEST.json'), ('executor', 'EXECUTOR_MANIFEST.json')]:
    raw = (SRC / directory / manifest_name).read_bytes()
    manifest_records[directory] = record(raw)
    members = json.loads(raw)['files']
    maps[directory] = {**members, manifest_name: record(raw)}
    for name, identity in maps[directory].items():
        payload = (SRC / directory / name).read_bytes()
        check('frozen local member ' + directory + '/' + name, record(payload) == identity)
        git_path = prefix + '/' + directory + '/' + name
        row = published['files'][git_path]
        check('published member ' + directory + '/' + name,
              identity == {'bytes': row['bytes'], 'sha256': row['sha256']})

pub = {
    'schema': 'ndu.isolated-readout.actual-publication.v1',
    'repository': 'TrillionniumFoundation/hepta-private-ci',
    'commit': COMMIT,
    'publication_verified': True,
    'git_tree': published['tree'],
    'prefix': prefix,
    'prefix_git_tree': published['expected_subtrees']['isolated'],
    'science': {'manifest_sha256': manifest_records['source']['sha256'], 'files': maps['source']},
    'executor': {'manifest_sha256': manifest_records['executor']['sha256'], 'files': maps['executor']},
}
binding = load(SRC / 'metadata/INPUT_BINDING_template.json')
binding['execution_authorized'] = True
binding['source_commit'] = COMMIT
pub_record = write(OUT / 'ROOT_ACTUAL_PUBLICATION.json', pub)
binding_record = write(OUT / 'ROOT_INPUT_BINDING.json', binding)
request = {
    'host': 'rog', 'executable': '/usr/bin/python3.14',
    'args': ['-I', '-B', REMOTE + '/executor/execute_learned_tree.py',
             '--source', REMOTE + '/source', '--executor', REMOTE + '/executor',
             '--publication', REMOTE + '/ROOT_ACTUAL_PUBLICATION.json',
             '--input-binding', REMOTE + '/ROOT_INPUT_BINDING.json',
             '--output', REMOTE + '/first_qualification_v1',
             '--source-manifest', manifest_records['source']['sha256'],
             '--executor-manifest', manifest_records['executor']['sha256'],
             '--published-commit', COMMIT,
             '--publication-sha256', pub_record['sha256'],
             '--input-binding-sha256', binding_record['sha256']],
    'cwd': REMOTE,
    'env': {name: '1' for name in ['OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS',
                                  'NUMEXPR_NUM_THREADS', 'PYTHONDONTWRITEBYTECODE']},
    'idempotency_key': 'ndu-isolated-readout-native-first-29c21622-20261226-v1',
    'cpu_quota_percent': 100, 'memory_max_bytes': 4294967296,
    'nice': 15, 'timeout_seconds': 900,
}
write(OUT / 'OPERATOR_REQUEST.original.json', request)
write(OUT / 'PRELAUNCH_CHECKS.json', checks)
uploads = []
for name in ['ROOT_ACTUAL_PUBLICATION.json', 'ROOT_INPUT_BINDING.json', 'OPERATOR_REQUEST.original.json']:
    raw = (OUT / name).read_bytes()
    uploads.append({'host': 'rog', 'path': REMOTE + '/' + name, 'expected_version': 'absent',
                    'data_base64': base64.b64encode(raw).decode(), 'identity': record(raw)})
write(OUT / 'UPLOADS.json', uploads)
print(json.dumps({'passed': True, 'checks': len(checks), 'publication': pub_record,
                  'input_binding': binding_record, 'request': request, 'upload_count': len(uploads)}))
