"""Verify sealed evidence and exact published source, without executing Rust tests."""
import base64
import gzip
import hashlib
import json
from pathlib import Path
import re
import zipfile

HERE = Path(__file__).resolve().parent
REPOSITORY = HERE.parents[1]
ARCHIVE_SHA256 = '01bc6214896c64c2dc9027d87a7b206ba9bc325c12f9d042595a0668c74c5e9b'
TEST_FILE = 'codex-rs/hepta-learning-ledger/src/reserved_outcome_writer_tests.rs'


def digest(data):
    return hashlib.sha256(data).hexdigest()


def manifest(files):
    return {f['path']: {'sha256': f['sha256'], 'mode': f['mode']} for f in files}


def main():
    archive = HERE / 'native-qualification.zip'
    data = archive.read_bytes()
    assert len(data) == 850050
    assert digest(data) == ARCHIVE_SHA256
    with zipfile.ZipFile(archive) as z:
        assert z.testzip() is None
        assert len(z.namelist()) == 32
        ready = json.loads(gzip.decompress(z.read('ready-source.json.gz')))['files']
        final = json.loads(gzip.decompress(z.read('sealed/final-source.json.gz')))
        qualification = json.loads(z.read('sealed/qualification.json'))
        changes = json.loads(z.read('sealed/tested-to-final.json'))
        assert final['base'] == '8663927d75e653dd1c329a25e9eed623b1a04b67'
        assert final['expected_tree'] == '66d434d1c99fe331b625d747b09ff3640eb57bcc'
        assert len(ready) == len(final['files']) == 62
        gates = {}
        for phase in ['check-v1', 'ready-fmt', 'ledger', 'agentd', 'fix', 'fmt']:
            q = json.loads(z.read('gate-' + phase + '/result.json'))
            for stream in ['stdout', 'stderr']:
                assert q[stream + '_sha256'] == digest(z.read('gate-' + phase + '/' + stream))
            assert q['exit_code'] == (101 if phase == 'check-v1' else 0)
            gates[phase] = q
        for phase, count in [('ledger', 201), ('agentd', 20)]:
            q = gates[phase]
            assert q['source_unchanged']
            assert q['files'] == q['files_after'] == manifest(ready)
            log = z.read('gate-' + phase + '/stderr').decode()
            assert re.search(rf'{count} tests run: {count} passed.*1 skipped', log)
        assert gates['fix']['files'] == manifest(ready)
        assert gates['fmt']['source_unchanged']
        assert gates['fmt']['files'] == gates['fmt']['files_after'] == manifest(final['files'])
        before = {f['path']: base64.b64decode(f['content'], validate=True) for f in ready}
        changed = []
        for f in final['files']:
            value = base64.b64decode(f['content'], validate=True)
            assert digest(value) == f['sha256']
            assert (REPOSITORY / f['path']).read_bytes() == value
            if before[f['path']] != value:
                changed.append(f['path'])
                old = b'LearningLedger::from_snapshot(snapshot.clone())'
                assert before[f['path']].count(old) == 1
                assert value == before[f['path']].replace(old, b'LearningLedger::from_snapshot(snapshot)')
        assert changed == [TEST_FILE]
        assert changes['all_production_files_byte_identical']
        assert changes['tests_not_rerun_after_fix_fmt_per_AGENTS']
        assert qualification['tests']['passed_total'] == 221
        assert qualification['tests']['ignored_total'] == 2
        for name in ['qualification.json', 'final-source-manifest.json', 'tested-to-final.json']:
            assert (HERE / name).read_bytes() == z.read('sealed/' + name)
    print(json.dumps({'archive_sha256': ARCHIVE_SHA256, 'source_files_verified': 62,
                      'recorded_passed_tests': 221, 'recorded_ignored_tests': 2,
                      'all_production_files_match_tested_source': True,
                      'final_test_only_changes': changed,
                      'verification_does_not_rerun_native_tests': True}, indent=2))


if __name__ == '__main__':
    main()
