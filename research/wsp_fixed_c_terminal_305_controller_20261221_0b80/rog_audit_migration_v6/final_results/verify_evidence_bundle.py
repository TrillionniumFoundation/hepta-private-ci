"""Verify the completed evidence object bundle without importing scientific code."""
import hashlib
import json
from pathlib import Path
import sys
import zipfile

ARCHIVE_BYTES = 12318004
ARCHIVE_SHA = '17aa64b3f81b454387a77355cd9d6771c4fa4557273d7f2cab074a062a4a241b'
MANIFEST_SHA = '19ab9364d21f23f05646c310ece8e290ef4e446087fd195903e9d2d4b16b6522'


def need(condition, message):
    if not condition:
        raise ValueError(message)


def main():
    need(len(sys.argv) == 2, 'usage: verify_evidence_bundle.py ARCHIVE.zip')
    path = Path(sys.argv[1])
    need(path.stat().st_size == ARCHIVE_BYTES, 'complete archive size')
    digest = hashlib.sha256()
    with path.open('rb') as f:
        while block := f.read(1 << 20):
            digest.update(block)
    need(digest.hexdigest() == ARCHIVE_SHA, 'complete archive SHA256')
    with zipfile.ZipFile(path) as z:
        raw = z.read('BUNDLE_MANIFEST.json')
        need(len(raw) == 302254 and hashlib.sha256(raw).hexdigest() == MANIFEST_SHA,
             'original manifest identity')
        m = json.loads(raw)
        rows = m['files']
        need(len(rows) == len({r['logical_path'] for r in rows}) == 861,
             'complete unique logical namespace')
        objects = {}
        for r in rows:
            need(r['object'] == 'objects/' + r['sha256'], 'content-addressed object')
            if r['object'] in objects:
                need(objects[r['object']] == (r['bytes'], r['sha256']), 'shared object identity')
            objects[r['object']] = (r['bytes'], r['sha256'])
        need(len(objects) == 656 and len(z.namelist()) == 657 and
             set(z.namelist()) == {'BUNDLE_MANIFEST.json', *objects}, 'exact ZIP namespace')
        for name, (size, sha) in objects.items():
            need(size <= 16 << 20 and z.getinfo(name).file_size == size, 'bounded saved object')
            body = z.read(name)
            need(len(body) == size and hashlib.sha256(body).hexdigest() == sha, 'object SHA256')
    print(json.dumps(dict(passed=True, archive_sha256=ARCHIVE_SHA, logical_files=861,
        unique_objects=656, scientific_imports=0, graph_decodes=0, provider_calls=0)))


if __name__ == '__main__':
    main()
