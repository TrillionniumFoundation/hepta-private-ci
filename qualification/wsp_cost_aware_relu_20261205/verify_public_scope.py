"""Verify the narrowed public inventory; does not execute research."""
import hashlib
import json
from pathlib import Path

EXPECTED = {
    'README.md', 'PROVENANCE_AND_LIMITS.md', 'THEOREM.md', 'cpwl.py',
    'controls.py', 'ANONYMIZED_RESULT.json', 'PRIVATE_EVIDENCE_REFERENCE.json',
    'PUBLICATION_CORRECTION.md', 'verify_public_scope.py', 'MANIFEST.json',
}

def main():
    root = Path(__file__).resolve().parent
    paths = {path.relative_to(root).as_posix(): path for path in root.rglob('*')
             if path.is_file() and '__pycache__' not in path.parts}
    assert set(paths) == EXPECTED, 'unexpected public file inventory'
    manifest = json.loads(paths['MANIFEST.json'].read_bytes())
    records = manifest['files']
    assert len(records) == 9 and {row['path'] for row in records} == EXPECTED - {'MANIFEST.json'}
    for row in records:
        raw = paths[row['path']].read_bytes()
        assert len(raw) == row['bytes']
        assert hashlib.sha256(raw).hexdigest() == row['sha256']
        blob = b'blob ' + str(len(raw)).encode() + b'\0' + raw
        assert hashlib.sha1(blob).hexdigest() == row['git_blob_sha1']
        assert len(raw) <= 512000
    result = json.loads(paths['ANONYMIZED_RESULT.json'].read_bytes())
    assert result['generated_weights_in_public_package'] is False
    assert result['full_raw_observations_in_public_package'] is False
    assert result['public_history_removed_by_this_correction'] is False
    print(json.dumps({'status': 'PASS', 'file_count': 10,
                      'manifest_listed_files_exact': 9,
                      'research_rerun': False, 'private_evidence_opened': False}, sort_keys=True))

if __name__ == '__main__':
    main()
