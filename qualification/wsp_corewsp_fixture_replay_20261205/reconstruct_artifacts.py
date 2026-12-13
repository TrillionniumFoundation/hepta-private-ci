"""Restore exact frozen originals to a new directory; no scientific execution."""
from pathlib import Path, PurePosixPath
import argparse
import gzip
import hashlib
import json
import os

ROOT = Path(__file__).resolve().parent


def safe_path(value):
    path = PurePosixPath(value)
    if path.is_absolute() or not path.parts or any(part in ('', '.', '..') for part in path.parts):
        raise ValueError('unsafe stored path')
    return Path(*path.parts)


def restore(destination):
    index = json.loads((ROOT / 'ORIGINALS_INDEX.json').read_bytes())
    if len(index['files']) != index['original_count']:
        raise ValueError('wrong original count')
    destination.mkdir(parents=True, exist_ok=False)
    observed = set()
    total = 0
    for row in index['files']:
        path = safe_path(row['path'])
        if str(path) in observed:
            raise ValueError('duplicate original')
        observed.add(str(path))
        stored = (ROOT / safe_path(row['storage'])).read_bytes()
        if len(stored) != row['stored_bytes'] or hashlib.sha256(stored).hexdigest() != row['stored_sha256']:
            raise ValueError('stored identity mismatch')
        raw = gzip.decompress(stored)
        if len(raw) != row['bytes'] or hashlib.sha256(raw).hexdigest() != row['sha256']:
            raise ValueError('original identity mismatch')
        target = destination / path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open('xb') as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
        if target.read_bytes() != raw:
            raise ValueError('restoration readback mismatch')
        total += len(raw)
    if total != index['original_bytes']:
        raise ValueError('wrong original byte count')
    return {'status': 'PASS', 'original_count': len(observed), 'original_bytes': total,
            'new_model_forwards': 0, 'new_author_builds': 0, 'new_optimizer_calls': 0}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, required=True)
    arguments = parser.parse_args()
    print(json.dumps(restore(arguments.output), sort_keys=True))
