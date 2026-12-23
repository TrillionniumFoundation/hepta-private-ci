"""Join and verify exact original ZIP byte parts without overwriting other bytes."""
import argparse
import hashlib
import json
from pathlib import Path


def assemble(directory, output):
    manifest = json.loads((directory/'ARCHIVE_PARTS.json').read_text())
    pieces, offset = [], 0
    for item in manifest['parts']:
        if Path(item['name']).name != item['name'] or item['offset'] != offset:
            raise ValueError('Part path or offset differs')
        raw = (directory/item['name']).read_bytes()
        if len(raw) != item['bytes'] or hashlib.sha256(raw).hexdigest() != item['sha256']:
            raise ValueError('Part identity differs')
        pieces.append(raw)
        offset += len(raw)
    raw = b''.join(pieces)
    if len(raw) != manifest['archive_bytes'] or hashlib.sha256(raw).hexdigest() != manifest['archive_sha256']:
        raise ValueError('Complete original archive identity differs')
    if output.exists():
        if output.read_bytes() != raw:
            raise FileExistsError('Existing different output will not be replaced')
    else:
        with output.open('xb') as stream:
            stream.write(raw)
    return {'verified': True, 'bytes': len(raw), 'sha256': manifest['archive_sha256']}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--parts-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    print(json.dumps(assemble(args.parts_dir, args.output)))
