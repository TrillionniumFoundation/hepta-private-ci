#!/usr/bin/env python3
"""Package existing evidence; do not execute any archived analytical code."""
from pathlib import Path, PurePosixPath
import hashlib
import io
import json
import tarfile
import time

HERE = Path('/tmp/hepta-upper32-zero-mass-block-delivery-d01ae8c518bc-v1')
RUN = Path('/tmp/hepta-upper32-zero-mass-block-run-d01ae8c518bc-v1')
PLAN = Path('/tmp/hepta-upper32-zero-mass-block-plan-d01ae8c518bc-v1')
PREFIX = 'upper32-zero-mass-block-v1'


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def main():
    started = time.perf_counter()
    cpu = time.process_time()
    files = {'README.md': HERE / 'README.md', 'build_package_v1.py': Path(__file__)}
    for label, source in [('run', RUN), ('plan', PLAN)]:
        for p in sorted(source.rglob('*')):
            assert not p.is_symlink(), p
            if p.is_file():
                assert '__pycache__' not in p.parts, p
                files[label + '/' + str(p.relative_to(source))] = p
    assert len(files) == len(set(files))
    entries = []
    for name, p in sorted(files.items()):
        raw = p.read_bytes()
        entries.append({'path': name, 'bytes': len(raw), 'sha256': sha(raw)})
    manifest = {'schema': 'hepta.zero-mass-block.evidence-package.v1',
                'experiment_id': 'upper32-zero-mass-block-round0-d01ae8c518bc-v1',
                'prefix': PREFIX, 'file_count': len(entries),
                'content_bytes': sum(e['bytes'] for e in entries),
                'scientific_run_count': 1, 'scientific_retries': 0,
                'model_or_training_calls': 0,
                'files': entries}
    manifest_raw = (json.dumps(manifest, ensure_ascii=False, indent=2) + '\n').encode()
    manifest_path = HERE / 'PACKAGE_MANIFEST.json'
    with manifest_path.open('xb') as h:
        h.write(manifest_raw)
    archive = HERE / 'UPPER32_ZERO_MASS_BLOCK_20261221_V1.tar.xz'
    with archive.open('xb') as sink:
        with tarfile.open(fileobj=sink, mode='w:xz', preset=6) as tar:
            for name, p in sorted(files.items()):
                raw = p.read_bytes()
                info = tarfile.TarInfo(PREFIX + '/' + name)
                info.size = len(raw)
                info.mode = 0o644
                info.mtime = 0
                tar.addfile(info, io.BytesIO(raw))
            info = tarfile.TarInfo(PREFIX + '/PACKAGE_MANIFEST.json')
            info.size = len(manifest_raw)
            info.mode = 0o644
            info.mtime = 0
            tar.addfile(info, io.BytesIO(manifest_raw))
    expected = {PREFIX + '/' + e['path']: e for e in entries}
    expected[PREFIX + '/PACKAGE_MANIFEST.json'] = {
        'bytes': len(manifest_raw), 'sha256': sha(manifest_raw)}
    with tarfile.open(archive, 'r:xz') as tar:
        members = tar.getmembers()
        assert len(members) == len(expected)
        assert {m.name for m in members} == set(expected)
        for member in members:
            assert member.isfile() and not PurePosixPath(member.name).is_absolute()
            assert '..' not in PurePosixPath(member.name).parts
            raw = tar.extractfile(member).read()
            entry = expected[member.name]
            assert len(raw) == entry['bytes'] and sha(raw) == entry['sha256']
    raw = archive.read_bytes()
    receipt = {'schema': 'hepta.zero-mass-block.package-receipt.v1',
               'archive': str(archive), 'archive_bytes': len(raw),
               'archive_sha256': sha(raw), 'prefix': PREFIX,
               'content_files': len(entries), 'total_regular_members': len(expected),
               'directory_members': 0, 'special_members': 0,
               'content_bytes': manifest['content_bytes'],
               'manifest_path': str(manifest_path), 'manifest_bytes': len(manifest_raw),
               'manifest_sha256': sha(manifest_raw),
               'all_members_read_back_and_verified': True,
               'packaging_wall_seconds': time.perf_counter() - started,
               'packaging_cpu_seconds': time.process_time() - cpu,
               'scientific_code_executed_by_packager': False}
    with (HERE / 'DELIVERY.json').open('x') as h:
        json.dump(receipt, h, indent=2)
        h.write('\n')
    print(json.dumps(receipt))


if __name__ == '__main__':
    main()
