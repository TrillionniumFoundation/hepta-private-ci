"""Retain complete scalar allocator originals with byte-addressed deduplication."""
from pathlib import Path
import hashlib
import json
import zipfile

BASE = Path('/workspace/library-files/hepta_private_ci_29c216_restored')
DEST = BASE / 'scalar_allocator_delivery_v1'
COLLECTIONS = {
    'actual': BASE / 'scalar_allocator_local_v1',
    'frozen_source': BASE / 'continuous_portfolio_allocator_v1/agent_source',
    'source_delivery': BASE / 'continuous_portfolio_allocator_v1/agent_source_delivery',
    'independent_math_peer': BASE / 'runtime_hia/scalar_allocator_source_peer_v1',
    'independent_math_peer_delivery': BASE / 'runtime_hia/scalar_allocator_source_peer_v1_delivery',
    'independent_owner_peer': BASE / 'scalar_allocator_owner_peer_v1',
}


def encode(value):
    return (json.dumps(value, sort_keys=True, ensure_ascii=True,
                       separators=(',', ':'), allow_nan=False) + '\n').encode()


def pin(body):
    return {'bytes': len(body), 'sha256': hashlib.sha256(body).hexdigest(),
            'git_blob_sha': hashlib.sha1(b'blob ' + str(len(body)).encode() + b'\0' + body).hexdigest()}


def main():
    DEST.mkdir(exist_ok=False)
    rows, objects = [], {}
    for label, root in COLLECTIONS.items():
        if not root.is_dir():
            raise ValueError('missing complete collection: ' + label)
        for path in sorted(root.rglob('*')):
            if path.is_symlink():
                raise ValueError('symlink in original collection')
            if not path.is_file():
                continue
            body = path.read_bytes()
            identity = pin(body)
            key = identity['sha256']
            if key in objects and objects[key] != body:
                raise ValueError('different bytes share object name')
            objects[key] = body
            rows.append({'path': label + '/' + str(path.relative_to(root)),
                         **identity, 'object': 'objects/' + key})
    manifest = {'schema': 'ndu.complete-originals.content-addressed.v1',
                'scope': 'scalar allocator source, independent peers and two complete local actuals',
                'logical_files': len(rows), 'logical_bytes': sum(r['bytes'] for r in rows),
                'unique_objects': len(objects), 'deduplication_omits_no_original_bytes': True,
                'files': rows}
    raw = encode(manifest)
    (DEST / 'MANIFEST.json').write_bytes(raw)
    archive = DEST / 'COMPLETE_ORIGINALS.zip'
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as out:
        out.writestr('MANIFEST.json', raw)
        for key, body in sorted(objects.items()):
            out.writestr('objects/' + key, body)
    with zipfile.ZipFile(archive) as saved:
        assert saved.testzip() is None
        assert set(saved.namelist()) == {'MANIFEST.json'} | {'objects/' + k for k in objects}
        assert saved.read('MANIFEST.json') == raw
        for row in rows:
            assert pin(saved.read(row['object'])) == {k: row[k] for k in ('bytes', 'sha256', 'git_blob_sha')}
    handoff = {'schema': 'ndu.scalar-complete-actual-delivery.v1',
               'archive': pin(archive.read_bytes()), 'manifest': pin(raw),
               'logical_files': len(rows), 'logical_bytes': manifest['logical_bytes'],
               'unique_objects': len(objects), 'full_crc_and_all_original_byte_checks': True}
    (DEST / 'HANDOFF.json').write_bytes(encode(handoff))
    print(json.dumps(handoff, sort_keys=True))


if __name__ == '__main__':
    main()
