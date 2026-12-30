"""Import only the final 13 cold-consumer paths from the verified 42-source run."""
import hashlib
import json
import os
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[4]
EVIDENCE = Path(__file__).resolve().parent / 'cold_evidence'
ARCHIVE = Path('/tmp/hepta-cold-delivery-v1/cold-validated-source-v1.zip')
EXPECTED = 'f9a3661b05cc4a4189ee6cd567d10de41873293e11ecbce295e95d63c9298460'


def digest(data):
    return hashlib.sha256(data).hexdigest()


data = ARCHIVE.read_bytes()
assert len(data) == 827007 and digest(data) == EXPECTED
prior = json.loads((Path(__file__).resolve().parent / 'evidence/FINALIZE_RESULT_V3.json').read_text())
with zipfile.ZipFile(ARCHIVE) as archive:
    names = archive.namelist()
    assert len(names) == len(set(names)) == 89
    for name in names:
        assert not Path(name).is_absolute() and '..' not in Path(name).parts
        assert name.startswith(('sources/', 'evidence/', 'baseline/'))
    result = json.loads(archive.read('evidence/COLD_FINALIZE_RESULT_V1.json'))
    assert result['exit_code'] == 0
    assert result['baseline_unchanged'] and result['parent_archive_unchanged']
    assert not result['tests_rerun_after_fix_or_format']
    assert not result['unexpected_fix_changes'] and not result['unexpected_final_changes']
    assert len(result['post_format_sources']) == 42
    changed = set(result['cold_changed_paths'])
    assert len(changed) == 13
    updates = []
    for name, row in result['post_format_sources'].items():
        source = archive.read('sources/' + name)
        assert digest(source) == row['sha256'] and len(source) == row['bytes'], name
        current = (ROOT / name).read_bytes()
        current_sha = digest(current)
        if name in changed:
            acceptable = {row['sha256']}
            if name in prior['post_format_sources']:
                acceptable.add(prior['post_format_sources'][name]['sha256'])
            assert current_sha in acceptable, name
            updates.append((name, source, current_sha, row['sha256']))
        else:
            assert current_sha == row['sha256'], name
    # No mutations until all 42 identities have been checked.
    for name, source, _, _ in updates:
        destination = ROOT / name
        temporary = destination.with_name(destination.name + '.cold-import-tmp')
        temporary.write_bytes(source)
        assert digest(temporary.read_bytes()) == digest(source)
        os.replace(temporary, destination)
    for name in names:
        if name.startswith('evidence/') and not Path(name).name.startswith('.hepta-lock-'):
            destination = EVIDENCE / name.removeprefix('evidence/')
            destination.parent.mkdir(parents=True, exist_ok=True)
            destination.write_bytes(archive.read(name))

parts = []
for index, start in enumerate(range(0, len(data), 350000)):
    chunk = data[start:start + 350000]
    name = f'cold-validated-source-v1.part{index:02d}.bin'
    (EVIDENCE / name).write_bytes(chunk)
    parts.append({'path': name, 'offset': start, 'bytes': len(chunk), 'sha256': digest(chunk)})
receipt = {
    'schema': 'hepta.cell.cold-source-import.v1',
    'archive_sha256': EXPECTED,
    'archive_bytes': len(data),
    'archive_parts': parts,
    'verified_source_files': 42,
    'imported_source_files': 13,
    'sources': [
        {'path': name, 'previous_sha256': before, 'imported_sha256': after}
        for name, _, before, after in updates
    ],
    'tests_run_during_import': False,
}
(EVIDENCE / 'COLD_SOURCE_IMPORT_V1.json').write_text(json.dumps(receipt, indent=2) + '\n')
print(json.dumps({'verified': 42, 'imported': 13, 'archive_sha256': EXPECTED}))
