"""Root saved-evidence and frozen-source join; no remote operations."""
from pathlib import Path, PurePosixPath
import ast
import base64
import gzip
import hashlib
import io
import json
import tarfile

ROOT = Path('/workspace/scratch/282018167c22')
OLD = Path('/tmp/ndu_r386_ai395_source_scan_actual_v3_download')
NEW = Path('/tmp/ndu_r386_ai395_transfer_v1_source')
OUT = Path(__file__).parent


def pin(b):
    return dict(bytes=len(b), sha256=hashlib.sha256(b).hexdigest())


def oid(b):
    return hashlib.sha1(b'blob '+str(len(b)).encode()+b'\0'+b).hexdigest()


def read_packet(path, size, sha, git):
    raw = path.read_bytes()
    assert pin(raw) == dict(bytes=size, sha256=sha) and oid(raw) == git
    members = {}
    for row in json.loads(raw)['files']:
        name, data = row['path'], row['content'].encode()
        assert name not in members and not PurePosixPath(name).is_absolute()
        assert '..' not in PurePosixPath(name).parts
        assert pin(data) == {k: row[k] for k in ('bytes', 'sha256')}, name
        members[name] = data
    return raw, members


def mcp(raw):
    d = json.loads(raw)
    d = d.get('tool_response', d)
    assert d['isError'] is False
    rows = [x['text'] for x in d['content'] if x['type'] == 'text']
    assert len(rows) == 1
    return json.loads(rows[0])


old_raw, old = read_packet(OLD/'ACTUAL_PACKAGE.json', 6251620,
    '8917f8bf9bf70b02eba0874c6c0c181b6eb7cf5cd3a4b860ec70ebc561bff46a',
    '0d39e19dd4987f151ea9839b84a263900b92896e')
assert len(old) == 90
info = mcp(old['original_receipts/ARCHIVE_INFO.original.json'])
compressed = bytearray()
for index in range(67):
    raw = old[f'archive_pages/PAGE.{index:03d}.json']
    wrapper, page = json.loads(raw), mcp(raw)
    assert wrapper['request'] == dict(host='rog', path=info['path'],
        expected_version=info['version'], offset=index*65536, limit=65536)
    part = base64.b64decode(page['data_base64'], validate=True)
    assert page['offset'] == len(compressed) == index*65536
    assert page['next_offset'] == len(compressed)+len(part)
    assert page['path'] == info['path'] and page['version'] == info['version']
    assert page['size'] == info['size'] and page['eof'] == (index == 66)
    assert page['chunk_sha256'] == pin(part)['sha256']
    compressed.extend(part)
compressed = bytes(compressed)
assert pin(compressed) == dict(bytes=4377637,
    sha256='3dc95c55da8d720aff76872a01d26bc4a80bc90098b600f34d3358a30313ed78')
assert compressed == (OLD/'SOURCE_EVIDENCE.tar.gz').read_bytes()
with gzip.GzipFile(fileobj=io.BytesIO(compressed)) as handle:
    expanded = handle.read((64<<20)+1)
    assert len(expanded) <= 64<<20 and handle.read(1) == b''
members = {}
end = 0
with tarfile.open(fileobj=io.BytesIO(expanded), mode='r:') as archive:
    for member in archive:
        assert member.isfile() and not member.issym() and not member.islnk()
        assert '/' not in member.name and member.name not in members
        assert 0 <= member.size <= 32<<20
        data = archive.extractfile(member).read(member.size+1)
        assert len(data) == member.size
        members[member.name] = data
        end = max(end, member.offset_data+((member.size+511)//512)*512)
assert len(members) == 15 and len(expanded)-end >= 1024 and not any(expanded[end:])
inventory = json.loads(members['EVIDENCE_INDEX.json'])['files']
assert len(inventory) == 14 and {r['name'] for r in inventory} == set(members)-{'EVIDENCE_INDEX.json'}
for row in inventory:
    assert row == dict(name=row['name'], **pin(members[row['name']]))
manifest_raw = members['MANIFEST.json']
assert pin(manifest_raw) == dict(bytes=14381407,
    sha256='38ee2ecf3a6976cba413a3e638a99e5bbe822f54abded002ce1ae26c2389e2c0')
assert manifest_raw == (OLD/'MANIFEST.original.json').read_bytes()
manifest = json.loads(manifest_raw)
assert len(manifest['files']) == 25598 and len(manifest['directories']) == 3804
assert len({r['path'] for r in manifest['files']}) == 25598
assert sum(r['bytes'] for r in manifest['files'] if r['kind']=='regular') == 1280191449
assert [r['bytes'] for r in manifest['files'] if r['kind']=='symlink'] == [7]
result = json.loads(members['RESULT.json'])
assert result['passed'] is True and result['errors'] == [] and result['active_source'] is None
assert result['regular_payload_bytes'] == result['source_hash_bytes'] == 1280191449
assert result['files'] == result['records_completed'] == 25598 and result['directories'] == 3804
assert all(result[k] == 0 for k in ('builds','model_calls','package_downloads','old_source_writes','old_requests_replayed'))
for row in result['commands']:
    assert row['complete'] is True and row['returncode'] == 0 and row['retention_errors'] == []
    for stream in ('stdout','stderr'):
        assert row['streams'][stream] == pin(members[row['label']+'.'+stream])
    assert members[row['label']+'.stderr'] == b''
assert len(result['commands']) == 5
assert members['00_identity.stdout'] == members['04_identity_after.stdout']
status = mcp(old['original_receipts/STATUS.000.json'])
assert status['job_id'] == '1a2d15ef7a1-5600-b78' and status['exit_code'] == 0 and status['state'] == 'succeeded'
assert all(status[k] is True for k in ('output_complete','output_durable','terminal_publication_confirmed'))
assert all(status[k] is False for k in ('timed_out','cancelled','automatic_retry'))
logs = mcp(old['original_receipts/READ.000.json'])
for stream in ('stdout','stderr'):
    row = logs[stream]
    data = bytes.fromhex(row['bytes_hex'])
    assert data == row['text'].encode() == old['verified/H_'+stream.upper()+'.original']
    assert row['offset'] == 0 and row['size'] == row['next_offset'] == len(data) and row['eof']
    assert status['log_bytes'][stream] == dict(seen=len(data), stored=len(data))
    assert status['log_synced'][stream] and not status['log_truncated'][stream] and status['log_errors'][stream] is None
summary = json.loads(bytes.fromhex(logs['stdout']['bytes_hex']))
assert summary['passed'] is True and summary['errors'] == []
for key, data in [('archive',compressed),('result',members['RESULT.json']),('manifest',manifest_raw)]:
    assert {k:summary[key][k] for k in ('bytes','sha256')} == pin(data)
old_verification = json.loads(old['verified/VERIFICATION.json'])
assert old_verification['passed'] and old_verification['checks'] == 459148
assert pin(old['original_receipts/VERIFY_ACTUAL_V4.py']) == old_verification['verifier_pin']
new_raw, new = read_packet(NEW/'COMPLETE_SOURCE_PACKAGE.json', 404920,
    '76efb69f4bfdb72ce5c9e07e03d96b60dfa4bd58e502f84710081704d14624eb',
    'ee10111a23954b0c1b18de9f2547010caa089c69')
assert len(new) == 23
frozen = json.loads(new['FROZEN.json'])
assert len(frozen['files']) == 20 and len({r['path'] for r in frozen['files']}) == 20
for row in frozen['files']:
    assert pin(new[row['path']]) == {k:row[k] for k in ('bytes','sha256')}
    assert (NEW/row['path']).read_bytes() == new[row['path']]
assert new['OWNER.RECEIVER.py'] == b''.join(new[n] for n in ('TRANSFER_COMMON.py','TRANSFER_IO.py','TRANSFER_TARGET.py','RECEIVER.py'))
assert new['OWNER.SENDER.py'] == b''.join(new[n] for n in ('TRANSFER_COMMON.py','TRANSFER_IO.py','SOURCE_INPUT.py','SENDER.py'))
for name, data in new.items():
    if name.endswith('.py'):
        ast.parse(data, filename=name)
cfg = json.loads(new['CONFIG.RECEIVER.json'])
request = json.loads(new['H_REQUEST.RECEIVER.json'])
envelope = json.loads(request['stdin'])
assert cfg['owner_pin'] == pin(new['OWNER.RECEIVER.py'])
assert cfg['manifest_pin'] == pin(manifest_raw)
assert request['args'] == ['-I','-B','-c',new['OWNER.RECEIVER.py'].decode(),pin(new['CONFIG.RECEIVER.json'])['sha256']]
assert envelope == dict(owner_source=new['OWNER.RECEIVER.py'].decode(),config_text=new['CONFIG.RECEIVER.json'].decode())
assert {k:v for k,v in request.items() if k not in ('args','stdin')} == dict(
    host='ai395',executable='/usr/bin/python3',cwd='/home/qq',env={},
    idempotency_key='ndu-r386-ai395-transfer-receiver-282018-v1',
    timeout_seconds=2160,cpu_quota_percent=100,memory_max_bytes=2<<30,nice=15)
sender = json.loads(new['CONFIG.SENDER.template.json'])
assert sender['connector_source'].encode() == new['CONNECTOR.py']
assert sender['connector_pin'] == pin(new['CONNECTOR.py'])
assert sender['owner_pin'] == pin(new['OWNER.SENDER.py'])
assert sender['receiver_config_pin'] == pin(new['CONFIG.RECEIVER.json'])
assert sender['ready_pin'] is sender['ready_text'] is sender['receiver_binding'] is None
report = dict(schema='r392-native-transfer-root-source-admission-v1',status='SOURCE_ACCEPTED_ACTUAL_PENDING',
    original_scan_packet=pin(old_raw),scan_packet_git='0d39e19dd4987f151ea9839b84a263900b92896e',
    root_complete_scan_members=90,root_archive_pages=67,root_archive_members=15,
    root_manifest_files=25598,root_manifest_directories=3804,root_regular_bytes=1280191449,
    delegated_full_source_namespace_git_and_metadata_checks=459148,
    delegated_verifier_source_fully_read_by_root=True,
    source_payload_rehashed_by_root=False, original_scan_H0_full_streams_joined=True,
    transfer_packet=pin(new_raw),transfer_packet_git='ee10111a23954b0c1b18de9f2547010caa089c69',
    transfer_complete_members=23,transfer_frozen_members=20,
    full_owner_connector_binder_source_review=True, exact_receiver_request=pin(new['H_REQUEST.RECEIVER.json']),
    H_dispatches_by_this_script=0,owner_connector_binder_executions=0,
    permission_scope='One frozen receiver and, after original READY binding, one frozen sender; no Rust gate or science execution.',
    acceptance='Requires both original H0/complete dual EOF/final stdout and whole archive+journal join; ACK is insufficient.',
    preserved_target_free_floor_bytes=16<<30)
with (OUT/'ROOT_ADMISSION.json').open('xb') as handle:
    handle.write((json.dumps(report,sort_keys=True,indent=2)+'\n').encode())
print(json.dumps(report,sort_keys=True))

