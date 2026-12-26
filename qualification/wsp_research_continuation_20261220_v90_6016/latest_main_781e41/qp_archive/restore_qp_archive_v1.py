"""Verify or restore every original byte in the lossless QP research archive."""
import argparse, gzip, hashlib, json, os, sys, tarfile, time, zlib
from pathlib import Path, PurePosixPath

ARCHIVE_SHA256 = '17af112b612cc4f844330a4ba87a827ecc462bc84b264912821531cfc2c171f8'
MANIFEST_SHA256 = '5d5e49bbccddae82fc6b2c58cea58740f0e6753ca0a62a5e4483ea38effc4b9f'

def digest(raw):
    return hashlib.sha256(raw).hexdigest()

def original_bytes(payload, entry):
    assert len(payload) == entry['payload_bytes'] and digest(payload) == entry['payload_sha256']
    raw = gzip.compress(payload, mtime=0) if entry['transcoded_gzip'] else payload
    if entry['transcoded_gzip'] and digest(raw) != entry['sha256']:
        # Python 3.12 delegates mtime=0's OS header to zlib; 3.14 fixes it to255.
        # Accept a header-only adjustment ONLY when the full original SHA matches.
        raw = raw[:9] + bytes([255]) + raw[10:]
    assert len(raw) == entry['bytes'] and digest(raw) == entry['sha256'], (
        'Compression runtime cannot reconstruct original bytes; use the recorded Python3.14.4/zlib1.3.1', entry)
    return raw

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('archive')
    ap.add_argument('--restore-to')
    ap.add_argument('--receipt')
    args = ap.parse_args()
    wall, cpu = time.monotonic(), time.process_time()
    archive = Path(args.archive)
    assert digest(archive.read_bytes()) == ARCHIVE_SHA256
    root = Path(args.restore_to) if args.restore_to else None
    if root:
        root.mkdir(mode=0o700, parents=True, exist_ok=False)
    count = size = converted = 0
    with tarfile.open(archive, 'r:xz') as tar:
        members = tar.getmembers()
        assert len(members) == len({m.name for m in members})
        assert all(m.isfile() for m in members)
        manifest_raw = tar.extractfile('ARCHIVE_MANIFEST.json').read()
        assert digest(manifest_raw) == MANIFEST_SHA256
        manifest = json.loads(manifest_raw)
        assert set(m.name for m in members) == {'ARCHIVE_MANIFEST.json'} | {
            x['member'] for x in manifest['files'].values()}
        for name, entry in manifest['files'].items():
            path = PurePosixPath(name)
            assert not path.is_absolute() and '..' not in path.parts
            assert entry['member'] == 'payload/' + name
            raw = original_bytes(tar.extractfile(entry['member']).read(), entry)
            if root:
                dest = root / name
                dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                with dest.open('xb') as stream:
                    stream.write(raw)
                    stream.flush()
                    os.fsync(stream.fileno())
                dest.chmod(0o600)
            count += 1
            size += len(raw)
            converted += entry['transcoded_gzip']
        assert count == manifest['original_files'] == 1138
        assert size == manifest['original_bytes'] == 12315092
    result = dict(archive_sha256=ARCHIVE_SHA256, manifest_sha256=MANIFEST_SHA256,
        all_original_bytes_verified=True, original_files=count, original_bytes=size,
        transcoded_gzip_files=converted, restored=bool(root),
        CPU_seconds=time.process_time()-cpu, wall_seconds=time.monotonic()-wall,
        python=sys.version, zlib=zlib.ZLIB_RUNTIME_VERSION,
        new_forward_calls=0, new_parameter_updates=0, new_worlds=0)
    text = json.dumps(result, sort_keys=True, indent=2) + '\n'
    if args.receipt:
        with Path(args.receipt).open('x') as stream:
            stream.write(text)
    print(text, end='')

if __name__ == '__main__':
    main()
