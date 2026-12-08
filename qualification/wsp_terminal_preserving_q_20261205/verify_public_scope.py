"""Public inventory verification only; no scientific reconstruction."""
import hashlib
import json
from pathlib import Path

EXPECTED = ['ANONYMIZED_RESULT.json', 'PRIVATE_EVIDENCE_REFERENCE.json', 'PUBLICATION_CORRECTION.md', 'README.md', 'THEOREM.md', 'independent_all_cost.py', 'independent_finite_primitives.py', 'safe_algebra.py', 'verify_public_scope.py', 'MANIFEST.json']

def main():
    root = Path(__file__).resolve().parent
    actual = {p.relative_to(root).as_posix(): p for p in root.rglob('*')
              if p.is_file() and '__pycache__' not in p.parts}
    assert set(actual) == set(EXPECTED)
    records = json.loads(actual['MANIFEST.json'].read_bytes())['files']
    assert len(records) == len(EXPECTED) - 1
    assert {r['path'] for r in records} == set(EXPECTED) - {'MANIFEST.json'}
    for record in records:
        raw = actual[record['path']].read_bytes()
        assert len(raw) == record['bytes'] <= 512000
        assert hashlib.sha256(raw).hexdigest() == record['sha256']
        assert hashlib.sha1(b'blob ' + str(len(raw)).encode() + b'\0' + raw).hexdigest() == record['git_blob_sha1']
    result = json.loads(actual['ANONYMIZED_RESULT.json'].read_bytes())
    assert result['full_experiment_replayable_from_public_view'] is False
    assert result['old_public_history_removed'] is False
    print(json.dumps({'status': 'PASS', 'public_files': len(EXPECTED),
                      'science_repeated': False, 'private_evidence_opened': False}, sort_keys=True))

if __name__ == '__main__':
    main()
