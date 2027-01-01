"""Verify a content-addressed evidence archive; optionally restore into a new directory."""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import zipfile

parser = argparse.ArgumentParser()
parser.add_argument('archive', type=Path)
parser.add_argument('--expected-sha256', required=True)
parser.add_argument('--destination', type=Path)
args = parser.parse_args()
digest = hashlib.sha256()
with args.archive.open('rb') as stream:
    for chunk in iter(lambda: stream.read(1024 * 1024), b''):
        digest.update(chunk)
assert digest.hexdigest() == args.expected_sha256, 'archive SHA256 mismatch'
if args.destination:
    args.destination.mkdir(parents=True, exist_ok=False)
checked = set()
paths = set()
with zipfile.ZipFile(args.archive) as archive:
    manifest = json.loads(archive.read('BUNDLE_MANIFEST.json'))
    for entry in manifest['files']:
        relative = PurePosixPath(entry['path'])
        assert not relative.is_absolute() and '..' not in relative.parts
        assert str(relative) not in paths
        paths.add(str(relative))
        assert entry['object'] == 'objects/' + entry['sha256']
        data = archive.read(entry['object'])
        assert len(data) == entry['bytes']
        assert hashlib.sha256(data).hexdigest() == entry['sha256']
        checked.add(entry['sha256'])
        if args.destination:
            target = args.destination.joinpath(*relative.parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with target.open('xb') as stream:
                stream.write(data)
    assert set(archive.namelist()) == {'BUNDLE_MANIFEST.json'} | {'objects/' + h for h in checked}
print(json.dumps({'archive_sha256': digest.hexdigest(), 'logical_files': len(paths),
                  'objects': len(checked), 'verified': True, 'model_calls': 0, 'DP_calls': 0}))
