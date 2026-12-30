"""Import the immutable, tested/fixed/formatted ROG source export by exact identity."""
import hashlib
import json
import shutil
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = Path(__file__).resolve().parent / 'evidence'
ARCHIVE = Path('/tmp/hepta_validated_source_v3/validated-formatted-sources-v3.zip')
EXPECTED_SHA256 = '8655b84b6008f8a7cfa45b732fbb27dc944232a6171a47b360c9511bbd82ac45'


def digest(data):
    return hashlib.sha256(data).hexdigest()


archive_bytes = ARCHIVE.read_bytes()
assert len(archive_bytes) == 450518
assert digest(archive_bytes) == EXPECTED_SHA256
with zipfile.ZipFile(ARCHIVE) as archive:
    names = archive.namelist()
    assert len(names) == len(set(names)) == 49
    for name in names:
        assert not Path(name).is_absolute() and '..' not in Path(name).parts
        assert name.startswith(('sources/', 'evidence/'))
    result = json.loads(archive.read('evidence/FINALIZE_RESULT_V3.json'))
    assert result['exit_code'] == 0
    assert result['baseline_unchanged'] and result['restored_baseline_unchanged']
    assert not result['tests_rerun_after_fix_or_fmt']
    assert not result['additional_changed_paths']
    assert len(result['post_format_sources']) == 31
    assert {name.removeprefix('sources/') for name in names if name.startswith('sources/')} == set(result['post_format_sources'])
    updates = []
    for name, post in result['post_format_sources'].items():
        data = archive.read('sources/' + name)
        assert len(data) == post['bytes'] and digest(data) == post['sha256'], name
        current = (ROOT / name).read_bytes()
        before_sha = digest(current)
        assert before_sha in {result['pre_format_sources'][name]['sha256'], post['sha256']}, name
        updates.append((name, data, before_sha, post['sha256']))
    # All source identities are checked before the first mutation.
    for name, data, _, _ in updates:
        (ROOT / name).write_bytes(data)
    for name in names:
        if name.startswith('evidence/'):
            target = EVIDENCE / name.removeprefix('evidence/')
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.read(name))

shutil.copyfile(ARCHIVE, EVIDENCE / ARCHIVE.name)
receipt = {
    'schema': 'hepta.cell.finalized-source-import.v3',
    'archive_sha256': EXPECTED_SHA256,
    'source_files': len(updates),
    'source_identity': [
        {'path': name, 'previous_sha256': before, 'imported_sha256': after}
        for name, _, before, after in updates
    ],
    'tests_run_during_import': False,
    'unrelated_files_modified': False,
}
(EVIDENCE / 'SOURCE_IMPORT_V3.json').write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps({'imported': len(updates), 'archive_sha256': EXPECTED_SHA256}))
