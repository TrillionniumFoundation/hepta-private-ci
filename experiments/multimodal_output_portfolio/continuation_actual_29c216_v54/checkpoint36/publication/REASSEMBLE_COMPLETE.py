"""Reassemble a published complete archive; metadata/bytes only, no project code."""
from pathlib import Path, PurePosixPath
import argparse
import hashlib
import io
import json
import os
import zipfile


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('index', type=Path)
    p.add_argument('new_output', type=Path)
    args = p.parse_args()
    index = json.loads(args.index.read_bytes())
    assert index['schema'] == 'hepta.complete-archive-split.v1'
    assert not args.new_output.exists()
    chunks = []
    offset = 0
    for row in index['parts']:
        assert PurePosixPath(row['name']).name == row['name']
        raw = (args.index.parent / row['name']).read_bytes()
        assert row['offset'] == offset and pin(raw) == {k: row[k] for k in ('bytes', 'sha256')}
        chunks.append(raw)
        offset += len(raw)
    raw = b''.join(chunks)
    assert pin(raw) == {k: index['archive'][k] for k in ('bytes', 'sha256')}
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        assert len(z.infolist()) == len(index['members'])
        assert len(set(z.namelist())) == len(z.namelist())
        assert set(z.namelist()) == set(index['members'])
        for name, expected in index['members'].items():
            assert pin(z.read(name)) == expected
    with args.new_output.open('xb') as f:
        f.write(raw)
        f.flush()
        os.fsync(f.fileno())
    assert args.new_output.read_bytes() == raw
    print(json.dumps({'passed': True, 'archive': pin(raw), 'members': len(index['members']),
                      'scientific_calls': 0}, sort_keys=True))


if __name__ == '__main__':
    main()
