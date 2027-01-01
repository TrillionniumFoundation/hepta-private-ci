from pathlib import Path
import ast
import hashlib
import json

ROOT = Path('/workspace/scratch/282018167c22')
OUT = ROOT / 'r390_audit_acceptance'

def pin(raw):
    return (len(raw), hashlib.sha256(raw).hexdigest(),
            hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest())

def packet(path, expected, count):
    raw = path.read_bytes()
    assert pin(raw) == expected
    members = {}
    for row in json.loads(raw)['files']:
        name, data = row['path'], row['content'].encode()
        assert name not in members and '..' not in Path(name).parts
        assert pin(data)[:2] == (row['bytes'], row['sha256'])
        members[name] = data
    assert len(members) == count
    return raw, members

def obj(members, name):
    return json.loads(members[name])

def response(value):
    value = value.get('tool_response', value)
    assert value['isError'] is False
    texts = [r['text'] for r in value['content'] if r['type'] == 'text']
    assert len(texts) == 1
    return json.loads(texts[0])

actual_raw, actual = packet(ROOT/'r386_just_private_snapshot_v2_actual.PACKAGE.json',
    (187418,'ccf227b24ad94fa713b7a80444f52ffc054f0f694fcaeee23ab569d6ad2564b9','cb7d542b44620b6a90c7e5db9d2bc6acf867893f'),18)
source_raw, source = packet(ROOT/'r386_ai395_migration_v4_source.PACKAGE.json',
    (169492,'6e0696d3767302e07f28b305632290cedbf54ef1332ea096ded3f2743fa76777','9c96492d221f756716c243808730320f36023c83'),14)
result = obj(actual,'verified_v1/remote_RESULT.json')
snapshot = result['snapshot']
identity = [66306,43284488,33216,1000,1000,1,6215008,1798808067678475369,1798808067687475322]
assert snapshot['identity'] == identity
assert snapshot['sha256'] == '5d485f1a76988050b71bcf9a3b285e41ad4fcecf7a0fb630892eb8135d1e1e04'
assert result['passed'] and not result['errors'] and not result['cleanup_errors']
assert result['source_leaf_before'] == result['source_leaf_after']
assert all(r['before'] == r['after_fd'] == r['after_named'] for r in result['source_ancestors'])
assert all(result[k] == 6215008 for k in ('source_read_bytes','snapshot_write_bytes','snapshot_readback_bytes'))
assert all(result[k] == snapshot['sha256'] for k in ('source_read_prefix_sha256','snapshot_written_prefix_sha256','snapshot_readback_prefix_sha256'))
info = response(obj(actual,'SNAPSHOT_FILE_INFO.original.json'))
assert info['path'] == snapshot['path'] and info['sha256'] == snapshot['sha256'] and info['size'] == 6215008
assert list(map(int,info['version'].split(':'))) == [identity[i] for i in (0,1,6,7,8)]
assert info['mode'] == 0o700 and info['metadata']['link_count'] == 1
start = response(obj(actual,'START.raw.json'))
status = response(obj(actual,'STATUS.000.json'))
streams = response(obj(actual,'READ.000.json'))
job = '1a2d150dd14-5600-a84'
assert start['job']['id'] == status['job_id'] == streams['job_id'] == job
assert start['reused'] is False and start['job']['request_digest'] == '83b0d8a3c2cea93a6840a9a53fda67e1d13811421c9806808383bab675d6fa27'
assert status['state'] == 'succeeded' and status['exit_code'] == 0
assert all(status[k] for k in ('output_complete','output_durable','terminal_publication_confirmed'))
for name, size in [('stdout',827),('stderr',0)]:
    row = streams[name]
    raw = bytes.fromhex(row['bytes_hex'])
    assert row['offset'] == 0 and row['size'] == row['next_offset'] == len(raw) == size and row['eof']
    assert raw == actual['verified_v1/'+name.upper()+'.original.txt']
    assert status['log_bytes'][name] == dict(seen=size,stored=size)
    assert status['log_synced'][name] and not status['log_truncated'][name] and status['log_errors'][name] is None
metadata = response(obj(actual,'METADATA_FILES.original.json'))
assert len(metadata['files']) == 4 and not metadata['truncated']
for row in metadata['files']:
    raw = row['text'].encode()
    assert row['eof'] and pin(raw)[:2] == (row['size'],row['sha256'])
    assert actual['verified_v1/remote_'+Path(row['path']).name] == raw
for local, name in [('JUST_SNAPSHOT_RESULT.original.json','verified_v1/remote_RESULT.json'),
                    ('JUST_SNAPSHOT_FILE_INFO.original.json','SNAPSHOT_FILE_INFO.original.json'),
                    ('JUST_SNAPSHOT_ACTUAL_JOIN.json','verified_v1/VERIFICATION.json')]:
    assert source[local] == actual[name]
old = source['BASE_SOURCE_V3.original.py'].decode()
new = source['SOURCE_SCAN.py'].decode()
assert new == old.replace("OUT=Path('/home/qian-qi/ndu-r386-ai395-migration-source-282018-v2')",
    "OUT=Path('/home/qian-qi/ndu-r386-ai395-migration-source-282018-v3')",1).replace(
    "JUST=Path('/home/qian-qi/.cargo/bin/just')","JUST=Path('/home/qian-qi/ndu-r386-just-private-input-282018-v2/just')",1)
ast.parse(new)
cfg, oldcfg = obj(source,'CONFIG.json'), obj(source,'BASE_CONFIG_V3.original.json')
allowed = {'just_metadata','just_private_snapshot_binding','output_root','owner_pin','previous_source_scan_failure_blob','source_revision'}
assert {k for k in set(cfg)|set(oldcfg) if cfg.get(k) != oldcfg.get(k)} == allowed
assert cfg['just_metadata'] == identity and cfg['just_private_snapshot_binding']['original_source_metadata'] == result['source_leaf_before']
assert cfg['just_private_snapshot_binding']['snapshot_path'] == snapshot['path']
assert cfg['just_private_snapshot_binding']['snapshot_version'] == info['version']
assert cfg['just_private_snapshot_binding']['actual_packet'] == dict(bytes=len(actual_raw),sha256=pin(actual_raw)[1],git_blob=pin(actual_raw)[2])
req, oldreq = obj(source,'H_REQUEST.json'), obj(source,'BASE_H_REQUEST_V3.original.json')
assert req['args'] == ['-I','-B','-c',new,pin(source['CONFIG.json'])[1]]
assert json.loads(req['stdin']) == dict(owner_source=new,config_text=source['CONFIG.json'].decode())
assert {k:v for k,v in req.items() if k not in ('args','stdin','idempotency_key')} == {k:v for k,v in oldreq.items() if k not in ('args','stdin','idempotency_key')}
assert req['idempotency_key'] == 'ndu-r386-ai395-migration-source-scan-282018-v3'
assert req['timeout_seconds'] == 660 and req['memory_max_bytes'] == 2<<30 and req['cpu_quota_percent'] == 100 and req['nice'] == 15
report = dict(schema='ndu.root.private-input-and-scan-v4-admission.v1',status='PASS',
    actual_packet_git_blob=pin(actual_raw)[2],source_packet_git_blob=pin(source_raw)[2],
    actual_members_verified=18,source_members_verified=14,actual_terminal_and_streams_joined=True,
    private_snapshot_sha256=snapshot['sha256'],private_snapshot_identity=identity,
    independent_file_info_version=info['version'],source_changes_only=['OUT','JUST'],
    generic_guards_unchanged=True,resource_limits_unchanged=True,source_only_at_admission=True,
    idempotency_key=req['idempotency_key'],H_calls=0,model_calls=0,Rust_tests=0,
    limitation='The completed copy and independent read are not atomic exclusion of future writers. The scanner must recheck its pinned input; migration and Rust validation remain unexecuted.')
(OUT/'NATIVE_SCAN_V4_ROOT_ADMISSION.json').write_text(json.dumps(report,indent=2)+'\n')
print(json.dumps(report))
