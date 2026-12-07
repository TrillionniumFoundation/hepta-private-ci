"""Reconstruct exact transport bytes from one already verified original archive.

This never reruns an experiment. No part is published unless both the existing
raw archive and its complete compressed Git-pack substream match original SHA.
"""

import hashlib
import json
import os
from pathlib import Path
import stat
import time
import zlib


ROOT = Path('/home/qian-qi/.local/state/hepta-cell-research/git-checkpoint-ca1a-v1')
RAW = Path('/home/qian-qi/.local/state/hepta-cell-research/clock-train860201-original-subset-v2/evidence.tar.gz')
MANIFEST_SHA = '9321736b2527a1a6a07c1dc86cb07a33c847533a886f183c6a68cb6b2138c46a'
BUNDLE_SHA = '8670db4c173e1e7f99a602b7611995f11aa37115c48b87363bab589db0e8abdc'
RAW_SHA = '36833be1c7ada6974e345a75f9ea421a2efff0fafdd6b13a433c968a3adef6b0'
COMPRESSED_SHA = '9abe846a55c2baeea92438019cc08bfc2fea24716dfbd17aa4129a1a012d1f53'
COMPRESSED_OFFSET = 121035492
COMPRESSED_BYTES = 20215313


def version(info):
    return [info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns]


def original(path, expected_sha, expected_size=None):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        before = os.fstat(fd)
        if (not stat.S_ISREG(before.st_mode) or before.st_uid != os.geteuid()
                or before.st_nlink != 1 or before.st_mode & 0o022):
            raise ValueError('owned regular immutable-read source required')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            body = stream.read()
        after = os.fstat(fd)
        if version(before) != version(after) or len(body) != before.st_size:
            raise ValueError('source changed during read')
        if expected_size is not None and len(body) != expected_size:
            raise ValueError('source size differs')
        if hashlib.sha256(body).hexdigest() != expected_sha:
            raise ValueError('source hash differs')
        return body, dict(path=str(path), sha256=expected_sha, bytes=len(body),
                          version=version(before), uid=before.st_uid,
                          mode=stat.S_IMODE(before.st_mode))
    finally:
        os.close(fd)


def publish_part(target, body, expected_sha):
    if target.exists():
        _, checked = original(target, expected_sha, len(body))
        return dict(status='EXISTING_EXACT', **checked)
    temporary = target.with_name(target.name + '.exact-reuse-v1.tmp')
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    try:
        with os.fdopen(fd, 'wb', closefd=False) as stream:
            stream.write(body)
            stream.flush()
            os.fsync(fd)
    finally:
        os.close(fd)
    original(temporary, expected_sha, len(body))
    try:
        os.link(temporary, target, follow_symlinks=False)
    except FileExistsError:
        original(target, expected_sha, len(body))
    finally:
        temporary.unlink()
    _, checked = original(target, expected_sha, len(body))
    return dict(status='CREATED_EXACT', **checked)


def main():
    os.umask(0o077)
    for directory in (ROOT, ROOT/'parts'):
        info = directory.lstat()
        if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o022:
            raise ValueError('owned transport directory required')
    manifest_bytes, manifest_source = original(ROOT/'MANIFEST.v2.json', MANIFEST_SHA)
    manifest = json.loads(manifest_bytes)
    if manifest['bundle_sha256'] != BUNDLE_SHA:
        raise ValueError('original bundle commitment differs')
    raw, raw_source = original(RAW, RAW_SHA, 20209164)
    started = time.perf_counter_ns()
    compressed = zlib.compress(raw, 6)
    compressed_sha = hashlib.sha256(compressed).hexdigest()
    receipt = dict(schema='hepta.exact-original-pack-substream-reuse.v1',
        bundle_sha256=BUNDLE_SHA, raw_source=raw_source, manifest_source=manifest_source,
        zlib_version=zlib.ZLIB_VERSION, zlib_runtime=zlib.ZLIB_RUNTIME_VERSION,
        level=6, compressed_sha256=compressed_sha, compressed_bytes=len(compressed),
        compressed_offset=COMPRESSED_OFFSET, scientific_data_recomputed=False,
        source_archive_modified=False, parts=[], status='SUBSTREAM_MISMATCH_NO_PARTS_WRITTEN')
    if len(compressed) == COMPRESSED_BYTES and compressed_sha == COMPRESSED_SHA:
        expected = [part for part in manifest['parts']
                    if part['offset'] >= COMPRESSED_OFFSET
                    and part['offset']+part['size'] <= COMPRESSED_OFFSET+COMPRESSED_BYTES]
        if [p['index'] for p in expected] != list(range(471, 547)):
            raise ValueError('exact prevalidated part roster changed')
        for part in expected:
            offset = part['offset']-COMPRESSED_OFFSET
            body = compressed[offset:offset+part['size']]
            if len(body) != part['size'] or hashlib.sha256(body).hexdigest() != part['sha256']:
                raise ValueError('original manifest part differs')
            checked = publish_part(ROOT/'parts'/f"{part['index']:06d}.part", body, part['sha256'])
            receipt['parts'].append(dict(index=part['index'], bundle_offset=part['offset'], **checked))
        receipt['status'] = 'EXACT_ORIGINAL_PARTS_CREATED'
    receipt['wall_ns'] = time.perf_counter_ns()-started
    destination = ROOT/'EXACT_REUSE_RECEIPT.v1.json'
    body = (json.dumps(receipt, sort_keys=True, indent=2)+'\n').encode()
    with destination.open('xb') as stream:
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())
    print(json.dumps(dict(status=receipt['status'], part_count=len(receipt['parts']),
        bytes=sum(p['bytes'] for p in receipt['parts']), receipt=str(destination),
        receipt_bytes=len(body), receipt_sha256=hashlib.sha256(body).hexdigest(),
        scientific_data_recomputed=False, wall_ns=receipt['wall_ns'])), flush=True)


if __name__ == '__main__':
    main()
