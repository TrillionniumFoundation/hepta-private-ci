"""Restore a retained file archive to a fresh directory without execution."""
import argparse
import base64
import hashlib
import json
from pathlib import Path, PurePosixPath


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('archive', type=Path)
    parser.add_argument('destination', type=Path)
    args = parser.parse_args()
    record = json.loads(args.archive.read_bytes())
    if record['schema'] != 'hepta.lossless-file-archive.v1':
        raise ValueError('archive schema')
    decoded, seen = [], set()
    for item in record['files']:
        name = PurePosixPath(item['path'])
        if name.is_absolute() or '..' in name.parts or not name.parts or str(name) in seen:
            raise ValueError('non-unique or unsafe archive path')
        seen.add(str(name))
        if item['encoding'] == 'utf8':
            raw = item['content'].encode('utf-8')
        elif item['encoding'] == 'base64':
            raw = base64.b64decode(item['content'], validate=True)
        else:
            raise ValueError('encoding')
        if len(raw) != item['bytes'] or hashlib.sha256(raw).hexdigest() != item['sha256']:
            raise ValueError('member identity')
        decoded.append((name, raw))
    args.destination.mkdir(parents=False, exist_ok=False)
    for name, raw in decoded:
        path = args.destination.joinpath(*name.parts)
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open('xb') as stream:
            stream.write(raw)
        if path.read_bytes() != raw:
            raise OSError('restored full readback')
    print(json.dumps(dict(files=len(decoded), full_identity_readback=True,
                          science_replayed=False, destination=str(args.destination))))


if __name__ == '__main__':
    main()
