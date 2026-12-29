"""Root checks the full independent read-only archive and direct normal."""
from pathlib import Path
import hashlib
import json
import zipfile

B = Path(__file__).resolve().parent
A = B.parent / 'repo_audit_actor72_g_readonly_v1'


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def tool(name):
    result = json.loads((B / 'independent_root_readback' / (name + '_TOOL.original.json')).read_text())
    assert not result.get('isError')
    return result.get('structuredContent') or json.loads(''.join(x['text'] for x in result['content'] if x['type'] == 'text'))


def main():
    handoff = json.loads((A / 'FINAL_HANDOFF.json').read_text())
    path = Path(handoff['archive']['local_path'])
    identity = pin(path.read_bytes())
    assert identity == {'bytes': 6998872, 'sha256': '15e9ff3d140fcbc8a2c49102ecdfbe333e686755ac982cc9ab006d8e717bbcef'}
    info = tool('ARCHIVE_INFO')
    assert info['size'] == identity['bytes'] and info['sha256'] == identity['sha256']
    members = {}
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        assert len(names) == len(set(names)) == 70
        assert all(not Path(n).is_absolute() and '..' not in Path(n).parts for n in names)
        manifest = json.loads(z.read('FILE_MANIFEST.json'))
        assert manifest['inventory_errors'] == []
        assert set(manifest['files']) | {'FILE_MANIFEST.json'} == set(names)
        for name in names:
            raw = z.read(name)
            members[name] = pin(raw)
            if name != 'FILE_MANIFEST.json':
                assert members[name] == manifest['files'][name], name
        checks = json.loads(z.read('CHECKS.json'))
        assert checks['failed'] == 0 and checks['passed'] == len(checks['checks']) == 19343
        assert all(row['passed'] is True for row in checks['checks'])
        result = json.loads(z.read('READBACK_RESULT.json'))
        assert result['passed'] and result['saved_returns_verified']
        assert result['original_G_status'] == 'FAILED' and result['original_G_normal_exit_code'] == 1
        assert result['C_named_calls_actual'] == 0
        assert result['actual_returned_calls'] == result['recorded_return_calls'] == result['durable_return_calls'] == 1342
        for name, expected in result['reports'].items():
            assert members[name] == expected
        for name in ['READBACK_RESULT.json', 'SAVED_PAYOFF_WORDS.json']:
            assert z.read(name) == (A / 'actual_originals' / name).read_bytes()
        for key in ['readonly_result', 'complete_typed_readback', 'capture_identities', 'file_manifest', 'saved_payload_and_fee_table', 'saved_payoff_words']:
            row = handoff[key]
            assert pin(Path(row['local_path']).read_bytes()) == {k: row[k] for k in ('bytes', 'sha256')}
    status, logs = tool('STATUS'), tool('LOGS')
    assert status['job_id'] == logs['job_id'] == result['audit_normal_job_id'] == '1a2b574323e-d253-38b30'
    assert status['state'] == 'succeeded' and status['exit_code'] == 0
    assert all(status[k] is True for k in ('output_complete', 'output_durable', 'terminal_publication_confirmed'))
    streams = {}
    for name, length in [('stdout', 1001), ('stderr', 0)]:
        row = logs[name]; raw = bytes.fromhex(row['bytes_hex'])
        assert len(raw) == row['size'] == row['next_offset'] == length
        assert row['offset'] == 0 and row['eof']
        assert status['log_bytes'][name] == {'seen': length, 'stored': length}
        assert status['log_synced'][name] and not status['log_truncated'][name]
        assert status['log_errors'][name] is None
        streams[name] = raw
    receipt = json.loads(streams['stdout'])
    assert receipt['passed'] and receipt['error'] is None and receipt['finalization_errors'] == []
    assert receipt['archive']['archive_record'] == identity
    report = {'schema': 'ndu.actor72.independent-delivery-root-review.v1', 'passed': True,
              'archive': identity, 'members_full_sha_crc_eof': members,
              'all_independent_checks_true': 19343, 'direct_normal_job': status['job_id'],
              'complete_stdout_stderr': [1001, 0], 'original_G_status': 'FAILED',
              'original_G_exit_code': 1, 'actual_C_calls': 0,
              'new_model_codec_target_scoring_native_calls': 0,
              'original_full_science_archives': result['original_archives'],
              'original_science_archive_scope': 'Independent reviewer read all members and typed returns; root read every member of the complete independent review archive and matched its direct normal and remote whole-file identity.'}
    out = B / 'independent_root_readback/ROOT_COMPLETE_DELIVERY_REVIEW.json'
    out.write_text(json.dumps(report, indent=2, sort_keys=True) + '\n')
    print(json.dumps({'passed': True, 'full_members': len(members), 'independent_checks': 19343,
                      'path': str(out), **pin(out.read_bytes())}))


if __name__ == '__main__':
    main()
