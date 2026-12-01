"""Read only a closed original GD32 attempt; never repeat its arithmetic."""
from pathlib import Path
import hashlib
import json
import os
import time
import zipfile

BASE = Path('/tmp/hepta_gd32_ordinary_owner_4cbd_20261201/frozen_once_v1')
PROTOCOL_SHA = 'f216ba8b3c7c5a951dd852084df8a0a3173d2e0c5e0df982bb9692daba38555f'
REQUEST_SHA = '19ba6f9f19f3fb0a30fab724f0d4db2b29fbae9c53b46b3eb26ef056ed96c7ce'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def parse(raw):
    def reject(value):
        raise ValueError('nonfinite JSON literal ' + value)
    return json.loads(raw, parse_constant=reject)


def write(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    with path.open('xb') as stream:
        if stream.write(raw) != len(raw):
            raise OSError('short readback record')
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)
    return pin(raw)


def main():
    started = time.monotonic()
    cpu = time.process_time()
    request_raw = (BASE / 'REQUEST.private.json').read_bytes()
    protocol_raw = (BASE / 'package/PROTOCOL.json').read_bytes()
    assert pin(request_raw)['sha256'] == REQUEST_SHA
    assert pin(protocol_raw)['sha256'] == PROTOCOL_SHA
    request, protocol = parse(request_raw), parse(protocol_raw)
    assert (json.dumps(request, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode() == request_raw
    assert request['protocol_sha256'] == PROTOCOL_SHA
    for name, expected in protocol['source_files'].items():
        assert pin((BASE / 'package' / name).read_bytes()) == expected
    for name, expected in protocol['owner_source_files'].items():
        assert pin((BASE / 'owner_source' / name).read_bytes()) == expected
    external_raw = (BASE / 'external/EXTERNAL_WAIT4.json').read_bytes()
    external = parse(external_raw)
    assert external['owner_reaped'] is True
    assert external['complete_writer_cleanup'] is True
    assert external['whole_cost_complete'] is True
    owner_raw = (BASE / 'owner/OWNER_FINAL.json').read_bytes()
    assert pin(owner_raw) == external['owner_final']
    owner = parse(owner_raw)
    assert owner['process']['cleanup_certain'] is True
    assert owner['process']['child_reaped'] is True
    assert owner['process']['process_group_terminated'] is True
    assert owner['request_sha256'] == REQUEST_SHA
    assert owner['protocol_sha256'] == PROTOCOL_SHA
    for name, expected in external['streams'].items():
        assert name in ('STDOUT.log', 'STDERR.log')
        assert pin((BASE / 'external' / name).read_bytes()) == expected
    archive_path = BASE / 'owner/RESULTS.zip'
    archive_raw = archive_path.read_bytes()
    assert pin(archive_raw) == {k: owner['archive'][k] for k in ('bytes', 'sha256')}
    with zipfile.ZipFile(archive_path) as archive:
        names = archive.namelist()
        assert len(names) == len(set(names)) == owner['archive']['members'] <= 12
        assert archive.testzip() is None
        manifest = parse(archive.read('ARTIFACT_MEMBERS.json'))
        assert set(names) == set(manifest) | {'ARTIFACT_MEMBERS.json'}
        members = {}
        for name, expected in manifest.items():
            assert name in {
                'CLAIM.json', 'REQUEST.original.json',
                'science/RETURNED_ARTIFACTS.jsonl', 'science/RESULT.json',
                'science/INPUT_FIXED48.original.zip', 'science/INPUT_GD128.original.zip',
                'process/OWNED_LAUNCH.json', 'process/OWNED_PROCESS.json',
                'process/PROCESS_RESULT.json', 'process/STDOUT.log', 'process/STDERR.log'}
            body = archive.read(name)
            assert pin(body) == expected
            assert (BASE / 'owner' / name).read_bytes() == body
            members[name] = body
    assert members['REQUEST.original.json'] == request_raw
    claim = parse(members['CLAIM.json'])
    assert claim['request_sha256'] == REQUEST_SHA
    assert claim['source_files'] == protocol['source_files']
    assert claim['owner_source_files'] == protocol['owner_source_files']
    for role, name in (
        ('fixed48_package', 'science/INPUT_FIXED48.original.zip'),
        ('GD128_archive', 'science/INPUT_GD128.original.zip')):
        if name in members:
            assert pin(members[name]) == protocol['whole_inputs'][role]
    report_raw = members.get('science/RESULT.json')
    report = None if report_raw is None else parse(report_raw)
    journal_raw = members.get('science/RETURNED_ARTIFACTS.jsonl', b'')
    journal_complete_records = 0
    journal_partial_tail = False
    for raw_line in journal_raw.splitlines(keepends=True):
        if not raw_line.endswith(b'\n'):
            journal_partial_tail = True
            break
        row = parse(raw_line)
        assert row['sequence'] == journal_complete_records
        assert set(row) == {'sequence', 'record'}
        journal_complete_records += 1
    if report is not None:
        saved = report['journal']
        fsynced = journal_raw[:saved['bytes_fsynced']]
        assert len(fsynced) == saved['bytes_fsynced']
        assert pin(fsynced)['sha256'] == saved['sha256_fsynced_prefix']
        assert fsynced.count(b'\n') == saved['records_fsynced']
        if report['status'] == 'COMPLETE':
            assert external['qualified'] is True and owner['status'] == 'COMPLETE'
            assert not journal_partial_tail and not saved['possible_unconfirmed_tail']
            assert saved['records_fsynced'] == journal_complete_records
            assert saved['bytes_fsynced'] == len(journal_raw)
            assert report['body_result']['status'] == 'COMPLETE_FIXED_ENDPOINT_SEMANTIC_REPLAY'
    result = {
        'schema': 'hepta-fixed-gd32-independent-byte-readback-v1',
        'status': 'PASS_ORIGINAL_BYTES_AND_CLOSED_OWNER',
        'request': pin(request_raw), 'protocol': pin(protocol_raw),
        'archive': dict(pin(archive_raw), members=len(names)),
        'whole_member_CRC_SHA_and_disk_bytes_equal': True,
        'canonical_request_exact_original_bytes': True,
        'science_and_owner_sources_unchanged': True,
        'external': pin(external_raw), 'owner_final': pin(owner_raw),
        'owner_status': owner['status'], 'external_qualified': external['qualified'],
        'science_result': None if report_raw is None else pin(report_raw),
        'science_status': None if report is None else report['status'],
        'journal': dict(pin(journal_raw), complete_records=journal_complete_records,
                        partial_tail=journal_partial_tail),
        'new_array_decode': 0, 'new_RN49_or_RN64_primitives': 0,
        'new_policy_selection_or_DP': 0, 'new_forward_or_optimizer': 0,
        'cpu_before_final_receipt_seconds': time.process_time() - cpu,
        'wall_before_final_receipt_seconds': time.monotonic() - started,
        'scope': 'Byte, schema, source, journal chain and closed owner validation only; no repeat of numeric replay.'}
    receipt = write(BASE / 'INDEPENDENT_READBACK.safe.json', result)
    print(json.dumps({'status': result['status'], 'receipt': receipt}, sort_keys=True))


if __name__ == '__main__':
    main()
