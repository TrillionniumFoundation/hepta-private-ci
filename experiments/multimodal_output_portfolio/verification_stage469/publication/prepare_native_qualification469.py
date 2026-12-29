"""Bind published, reviewed qualification source to the actual compile originals.

Local metadata work only. No compiler, model, candidate import, or remote START.
"""
from pathlib import Path
import base64
import hashlib
import json

BASE = Path('/workspace/scratch/29c21622cfa1')
OUT = BASE / 'root_multinoise_native_qualification_actual_v1'
BUILD = BASE / 'root_multinoise_native_compile_actual_v1'
SRC = BASE / 'runtime_hia_multinoise_native_qualification_v1'
REMOTE = '/home/qian-qi/work/ndu-multinoise-native-qualification-29c21622-20261226-v1'
JOB = '1a2b716945e-d253-3cf23'
COMMIT = '94501111074fa5753e4351a943c519966a528870'
TREE = 'e68e399d80479c81512b712980bf1c31817c4e43'

def canonical(v):
    return (json.dumps(v, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()

def pin(b):
    return {'bytes': len(b), 'sha256': hashlib.sha256(b).hexdigest()}

def write(p, b):
    p.parent.mkdir(parents=True, exist_ok=True)
    with p.open('xb') as f:
        f.write(b)
    assert p.read_bytes() == b
    return pin(b)

def load(p):
    return json.loads(p.read_bytes())

def tool(p):
    v = load(p)
    assert not v.get('isError')
    t = [b['text'] for b in v['content'] if b['type'] == 'text']
    assert len(t) == 1
    return t[0].encode()

def main():
    OUT.mkdir(exist_ok=False)
    published = load(BASE / 'root_stage468/PUBLICATION_STATE.json')
    assert published['commit'] == COMMIT and published['tree'] == TREE
    assert published['verified'] and published['branch_updated']
    source_sha = '8d9eb48577d7502a771f3c87a29c9af09e2bcf914990697e7f624fa806bbb3fe'
    source_raw = (SRC / 'source/SOURCE_MANIFEST.json').read_bytes()
    assert pin(source_raw)['sha256'] == source_sha
    rows = json.loads(source_raw)['files']
    for r in rows:
        assert pin((SRC / 'source' / r['name']).read_bytes()) == {k: r[k] for k in ('bytes', 'sha256')}
    rows = rows + [{'name': 'SOURCE_MANIFEST.json', **pin(source_raw)}]
    controls = json.loads(tool(BUILD / 'COMPILE_CONTROLS.tool.json'))
    assert controls['truncated'] is False
    fetched = {}
    for f in controls['files']:
        raw = f['text'].encode()
        assert f['eof'] and pin(raw) == {'bytes': f['size'], 'sha256': f['sha256']}
        fetched[Path(f['path']).name] = (f, raw)
        write(OUT / ('COMPILE_' + Path(f['path']).name), raw)
    receipt_row, receipt_raw = fetched['first_compile_v1.RECEIPT.json']
    receipt = json.loads(receipt_raw)
    result = json.loads(fetched['RESULT.json'][1])
    artifacts = json.loads(fetched['ARTIFACTS.json'][1])
    assert receipt['passed'] and not receipt['finalization_errors'] and receipt['result'] == result
    assert result['passed'] and result['error'] is None and result['normal_job_id'] == JOB
    for k in ('candidate_numeric_executions', 'test_executions', 'model_native_target_calls'):
        assert result[k] == 0
    assert len(result['children']) == 3
    assert all(x['exit_code'] == 0 and not x['timed_out'] and x['error'] is None for x in result['children'])
    status_raw = tool(BUILD / 'STATUS.latest.tool.json')
    logs_raw = tool(BUILD / 'LOGS.latest.tool.json')
    status, logs = json.loads(status_raw), json.loads(logs_raw)
    assert status['job_id'] == logs['job_id'] == JOB
    assert status['state'] == 'succeeded' and status['exit_code'] == 0
    assert not status['timed_out'] and not status['cancelled'] and not status['automatic_retry']
    assert status['output_complete'] and status['output_durable'] and status['terminal_publication_confirmed']
    streams = {}
    for n in ('stdout', 'stderr'):
        d = logs[n]
        b = bytes.fromhex(d['bytes_hex'])
        assert d['offset'] == 0 and d['next_offset'] == d['size'] == len(b) and d['eof']
        assert d['text'].encode() == b and status['log_bytes'][n] == {'seen': len(b), 'stored': len(b)}
        assert not status['log_truncated'][n] and status['log_synced'][n] and status['log_errors'][n] is None
        write(OUT / ('COMPILE_NORMAL_' + n + '.original'), b)
        streams[n] = b
    terminal = json.loads(streams['stdout'])
    assert streams['stderr'] == b'' and terminal['passed'] and terminal['error'] is None
    assert terminal['archive'] == receipt['archive'] and terminal['candidate_numeric_executions'] == 0
    mf = json.loads(fetched['FILE_MANIFEST.json'][1])
    assert len(mf['files']) + 1 == receipt['archive']['members'] == 43
    assert artifacts['candidate_executions'] == artifacts['test_executions'] == 0
    uploads = []
    def control(name, raw):
        ident = write(OUT / name, raw)
        desc = {'path': REMOTE + '/' + name, **ident}
        uploads.append({'name': name, **desc, 'data_base64': base64.b64encode(raw).decode()})
        return desc
    st = control('COMPILE_NORMAL_STATUS.original.json', status_raw)
    lg = control('COMPILE_NORMAL_LOGS.original.json', logs_raw)
    binding = load(SRC / 'metadata/COMPILE_BINDING.template.json')
    binding.update(compile_commit=COMMIT, normal_job_id=JOB, normal_status=st, normal_logs=lg)
    binding['receipt'] = {'path': receipt_row['path'], **pin(receipt_raw)}
    binding['archive'] = {'path': receipt['archive']['archive'], **{k: receipt['archive'][k] for k in ('bytes', 'sha256', 'members')}}
    for role, name in [('worker', 'multinoise_reference'), ('tests', 'multinoise_tests')]:
        binding['artifacts'][role].update(artifacts['files'][name])
    bd = control('ROOT_COMPILE_BINDING.json', canonical(binding))
    pub = load(SRC / 'metadata/PUBLICATION.template.json')
    assert pub['files'] == rows and pub['source_manifest_sha256'] == source_sha
    pub.update(commit=COMMIT, tree=TREE, publication_verified=True)
    pd = control('ROOT_ACTUAL_PUBLICATION.json', canonical(pub))
    auth = load(SRC / 'metadata/QUALIFICATION_AUTHORIZATION.template.json')
    auth.update(execution_authorized=True, compile_binding_sha256=bd['sha256'])
    ad = control('ROOT_QUALIFICATION_AUTHORIZATION.json', canonical(auth))
    request = load(SRC / 'metadata/NORMAL_QUALIFICATION.template.json')
    replace = {'ROOT_ACTUAL_PUBLICATION_SHA256': pd['sha256'], 'ROOT_ACTUAL_COMPILE_BINDING_SHA256': bd['sha256'],
               'ROOT_ACTUAL_QUALIFICATION_AUTHORIZATION_SHA256': ad['sha256'], 'ROOT_ACTUAL_40HEX_COMMIT': COMMIT}
    request['args'] = [replace.get(x, x) for x in request['args']]
    assert not any('ROOT_ACTUAL_' in x for x in request['args'])
    control('NORMAL_REQUEST.actual.json', canonical(request))
    write(OUT / 'UPLOADS.private.json', canonical(uploads))
    write(OUT / 'UPLOAD_MANIFEST.json', canonical([{k:v for k,v in r.items() if k != 'data_base64'} for r in uploads]))
    review = {'passed': True, 'compile_job': JOB, 'compile_commit': COMMIT, 'compile_tree': TREE,
        'compile_work_seconds': result['wall_seconds'], 'compile_children': 3, 'compile_numeric_executions': 0,
        'normal_complete_bytes': {k:len(v) for k,v in streams.items()}, 'source_files_verified': len(rows),
        'archive_full_read_gate': 'qbuild.admit checks all 43 SHA/CRC/EOF members before any test or worker execution.',
        'root_full_compile_archive_read_performed_yet': False, 'actual_artifact_metadata': artifacts['files'],
        'qualification_source_published': True, 'qualification_start_issued': False,
        'qualification_scope': 'Frozen 16 groups, two actual OS-pipe sessions, no recompile or model/target.',
        'automatic_retry': False}
    write(OUT / 'ROOT_PREPARATION_REVIEW.json', canonical(review))
    print(json.dumps({'passed': True, 'controls': len(uploads), 'request': request, 'review': review}, ensure_ascii=False))

if __name__ == '__main__':
    main()
