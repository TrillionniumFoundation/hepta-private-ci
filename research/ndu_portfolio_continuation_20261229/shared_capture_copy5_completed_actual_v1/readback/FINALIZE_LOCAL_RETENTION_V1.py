"""Read and retain existing Copy5 evidence; no candidate or database deserialization."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import stat
import zipfile

ROOT = Path(__file__).resolve().parent
ORIGINALS = ROOT / 'originals'

def digest(data):
    return hashlib.sha256(data).hexdigest()

def exclusive(path, data):
    with path.open('xb') as handle:
        handle.write(data)
        handle.flush()
        os.fsync(handle.fileno())

def encode(value):
    return (json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + '\n').encode()

def unwrap(value):
    assert not value.get('isError')
    return value.get('structuredContent') or json.loads(next(
        x['text'] for x in value['content'] if x['type'] == 'text'))

controls = json.loads((ROOT / 'PRIVATE_COMPLETED_CONTROLS_V1.json').read_bytes())
stream_dir = ROOT / 'host_originals'
stream_dir.mkdir(mode=0o700)
safe_rows = []
for index, row in enumerate(controls['records']):
    role = ('science', 'readonly_collector')[index]
    status, streams = unwrap(row['status']), unwrap(row['streams'])
    assert status['job_id'] == row['job_id'] == streams['job_id']
    assert status['state'] == 'succeeded' and status['exit_code'] == 0
    assert status['output_durable'] and status['output_complete']
    assert status['terminal_publication_confirmed']
    safe = {key: status[key] for key in (
        'job_id', 'state', 'exit_code', 'output_durable', 'output_complete',
        'terminal_publication_confirmed', 'log_truncated', 'timed_out', 'cancelled')}
    safe['role'] = role
    safe['streams'] = {}
    for name in ('stdout', 'stderr'):
        value = streams[name]
        data = bytes.fromhex(value['bytes_hex'])
        assert value['offset'] == 0 and value['eof']
        assert value['next_offset'] == value['size'] == len(data)
        assert data.decode('utf-8') == value['text']
        assert status['log_bytes'][name] == {'seen': len(data), 'stored': len(data)}
        assert not status['log_truncated'][name]
        exclusive(stream_dir / (role + '.' + name + '.log'), data)
        safe['streams'][name] = {'bytes': len(data), 'sha256': digest(data), 'eof': True}
    safe_rows.append(safe)
exclusive(ROOT / 'SAFE_COMPLETED_TERMINALS_V1.json', encode({
    'schema': 'hepta.copy5.safe-completed-terminals.v1', 'observations': safe_rows,
    'private_control_excluded': True, 'new_scientific_executions': 0}))

public = json.loads((ORIGINALS / 'PUBLIC_ORIGINALS_MANIFEST_V1.json').read_bytes())
private = json.loads((ORIGINALS / 'PRIVATE_NEW_OUTPUTS_MANIFEST_V1.json').read_bytes())
archive_rows = []
public_root = ROOT / 'public_originals'
public_root.mkdir(mode=0o700)
for label, manifest, rows_key, archive_name, expected_count in (
    ('public', public, 'files', 'PUBLIC_ORIGINALS_V1.zip', 260),
    ('private', private, 'novel_private_results', 'PRIVATE_NEW_OUTPUTS_V1.zip', 2)):
    archive_data = (ORIGINALS / archive_name).read_bytes()
    assert len(archive_data) == manifest['archive']['bytes']
    assert digest(archive_data) == manifest['archive']['sha256']
    expected = {row['relative_path']: row for row in manifest[rows_key]}
    assert len(expected) == len(manifest[rows_key]) == expected_count
    member_rows = []
    with zipfile.ZipFile(ORIGINALS / archive_name) as archive:
        infos = archive.infolist()
        assert len(infos) == expected_count
        assert len({x.filename for x in infos}) == expected_count
        assert {x.filename for x in infos} == set(expected)
        assert archive.testzip() is None
        for info in infos:
            name = PurePosixPath(info.filename)
            assert not name.is_absolute() and '..' not in name.parts
            assert '\\' not in info.filename and not info.is_dir()
            assert not stat.S_ISLNK(info.external_attr >> 16)
            data = archive.read(info)
            pin = expected[info.filename]
            assert len(data) == pin['bytes'] == info.file_size
            assert digest(data) == pin['sha256']
            member_rows.append({'relative_path': info.filename,
                                'bytes': len(data), 'sha256': digest(data)})
            if label == 'public':
                path = public_root.joinpath(*name.parts)
                path.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
                exclusive(path, data)
    archive_rows.append({'classification': label, 'archive': archive_name,
                         'files': member_rows, 'file_count': expected_count,
                         'original_bytes': sum(x['bytes'] for x in member_rows),
                         'crc_passed': True, 'all_manifest_pins_passed': True})

assert digest((ROOT / 'ROOT_LIMITED_ACTUAL_ACCEPTANCE_V1.json').read_bytes()) == 'a92d3aa1ded8cf2a4e23ea462f58c2e722edddf6e663bc5232e8dd83622681be'
assert digest((ROOT / 'COLLECT_ORIGINALS_V1.py').read_bytes()) == '57bc11d38d87075aeb156dad8f18bc026cc47a5f4bf0e853d9deea6f35f2919f'
summary = json.loads((ORIGINALS / 'READBACK_SUMMARY_V1.json').read_bytes())
report = {'schema': 'hepta.copy5.complete-archive-transfer.v1',
          'status': 'ALL_SIX_ORIGINAL_OUTPUTS_TRANSFERRED_AND_VERIFIED',
          'original_summary': summary, 'archive_verification': archive_rows,
          'host_terminals': safe_rows, 'new_scientific_executions': 0,
          'database_deserialization': False,
          'scope': 'Six existing collector outputs; other frozen private inputs remain on ROG with original identity evidence. This does not claim a new read of all 771 remote payloads.'}
exclusive(ROOT / 'COMPLETE_ARCHIVE_TRANSFER_V1.json', encode(report))

members = [('originals/' + p.name, p) for p in sorted(ORIGINALS.iterdir()) if p.is_file()]
members += [('host_originals/' + p.name, p) for p in sorted(stream_dir.iterdir())]
for name in ('PRIVATE_COMPLETED_CONTROLS_V1.json', 'SAFE_COMPLETED_TERMINALS_V1.json',
             'TRANSFER_READBACK_V1.json', 'COMPLETE_ARCHIVE_TRANSFER_V1.json',
             'REASSEMBLE_AND_VERIFY_V1.py', 'FINALIZE_LOCAL_RETENTION_V1.py',
             'COLLECT_ORIGINALS_V1.py', 'ROOT_LIMITED_ACTUAL_ACCEPTANCE_V1.json'):
    members.append((name, ROOT / name))
index = {'schema': 'hepta.copy5.library-completed-evidence.v1',
         'files': [{'relative_path': name, 'bytes': path.stat().st_size,
                    'sha256': digest(path.read_bytes())} for name, path in members],
         'private_bundle': True, 'new_scientific_executions': 0}
index_data = encode(index)
exclusive(ROOT / 'LIBRARY_EVIDENCE_INDEX_V1.json', index_data)
target = ROOT / 'COPY5_COMPLETED_PRIVATE_EVIDENCE_V1.zip'
with zipfile.ZipFile(target, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=6) as archive:
    for name, path in members:
        archive.writestr(name, path.read_bytes())
    archive.writestr('LIBRARY_EVIDENCE_INDEX_V1.json', index_data)
with zipfile.ZipFile(target) as archive:
    assert archive.testzip() is None
    assert len(archive.infolist()) == len(members) + 1
    for row in index['files']:
        data = archive.read(row['relative_path'])
        assert len(data) == row['bytes'] and digest(data) == row['sha256']
print(json.dumps({'library_path': str(target), 'bytes': target.stat().st_size,
                  'sha256': digest(target.read_bytes()), 'members': len(members) + 1,
                  'public_members': 260, 'private_members': 2,
                  'report_sha256': digest((ROOT / 'COMPLETE_ARCHIVE_TRANSFER_V1.json').read_bytes())}))
