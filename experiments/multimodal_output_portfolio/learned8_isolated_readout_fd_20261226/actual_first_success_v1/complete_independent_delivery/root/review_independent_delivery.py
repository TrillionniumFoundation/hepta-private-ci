"""Validate the complete immutable independent audit delivery, no model calls."""
from pathlib import Path
import hashlib
import json
import zipfile

ROOT = Path(__file__).resolve().parent
AUDIT = ROOT.parent / 'runtime_hia_isolated_readout_actual_review_v1'
handoff = json.loads((AUDIT / 'HANDOFF.json').read_text())
archive = AUDIT / 'INDEPENDENT_READONLY_AUDIT.original.zip'
data = archive.read_bytes()
assert len(data) == 5729447
assert hashlib.sha256(data).hexdigest() == 'afc2da2dceaf924e55371a6e7bbcaf18a8b81c1b77a93a338a6457fc308a7221'
identities = {}
with zipfile.ZipFile(archive) as z:
    names = z.namelist()
    assert len(names) == len(set(names)) == 44
    manifest = json.loads(z.read('FILE_MANIFEST.json'))['files']
    assert set(names) == set(manifest) | {'FILE_MANIFEST.json'}
    for name in names:
        raw = z.read(name)
        identity = {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}
        identities[name] = identity
        if name in manifest:
            assert identity == manifest[name], name
        if name in handoff['originals']:
            assert identity == {k: handoff['originals'][name][k] for k in ('bytes', 'sha256')}, name
    result = json.loads(z.read('RESULT.json'))
    checks = json.loads(z.read('CHECKS.json'))
    assert len(checks) == 30460 and all(c['passed'] is True for c in checks)
    assert result['passed'] is True and result['failed_checks'] == []
    assert z.read('originals/science/RESULT.json') == (ROOT / 'RESULT.original.json').read_bytes()
    assert result['actual_returned_recorded_durable'] == 4403
    assert result['captures'] == 6967 and result['frames'] == 9849
    assert result['maximum_FD_absolute_error'] == 3.277209752839046e-15

def tool(name):
    raw = json.loads((ROOT / name).read_text())
    assert raw.get('isError') is not True
    return raw.get('structuredContent') or json.loads(''.join(c['text'] for c in raw['content'] if c['type'] == 'text'))

status = tool('INDEPENDENT_STATUS_ROOT_TOOL.original.json')
logs = tool('INDEPENDENT_LOGS_ROOT_TOOL.original.json')
assert status['state'] == 'succeeded' and status['exit_code'] == 0
assert status['output_complete'] and status['output_durable'] and status['terminal_publication_confirmed']
assert status['job_id'] == logs['job_id'] == handoff['readonly_audit_job']
for name, count in [('stdout', 832), ('stderr', 0)]:
    stream = logs[name]
    raw = bytes.fromhex(stream['bytes_hex'])
    assert stream['offset'] == 0 and stream['eof']
    assert stream['size'] == stream['next_offset'] == len(raw) == count
    assert status['log_bytes'][name]['seen'] == status['log_bytes'][name]['stored'] == count
    assert status['log_synced'][name] and not status['log_truncated'][name]
    assert status['log_errors'][name] is None

record = {
    'schema': 'ndu.isolated-independent-root-delivery-review.v1', 'passed': True,
    'archive': {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()},
    'member_count': 44, 'expanded_bytes': sum(v['bytes'] for v in identities.values()),
    'all_members_SHA_CRC_EOF': True, 'all_30460_independent_checks_true': True,
    'original_result_root_direct_bytes_equal': True, 'normal_independently_complete': True,
    'new_scientific_calls': 0,
    'reader_correction': 'The first local delivery check expected failed_checks as integer zero; the actual audit schema is an empty list. The reader checks the original empty list. Original files and independent audit are unchanged.',
    'members': identities,
}
(ROOT / 'INDEPENDENT_DELIVERY_ROOT_REVIEW.json').write_text(json.dumps(record, indent=2) + '\n')
print(json.dumps({k: v for k, v in record.items() if k != 'members'}))
