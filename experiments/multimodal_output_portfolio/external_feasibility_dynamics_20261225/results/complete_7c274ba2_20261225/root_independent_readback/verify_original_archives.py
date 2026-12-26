"""Read only: retained source/result integrity, without importing science code."""
from pathlib import Path
import hashlib
import json
import os
import time
import zipfile

ROOT = Path('/tmp/hepta_theory_29c21622cfa1/external_feasibility_continuation_7c274ba2_20261225')
OUT = Path(__file__).resolve().parent / 'ROOT_ARCHIVE_READBACK.json'
PIN = '3f7b3450a43544e44a2bde86a1a76c3eb901e816'
PHASES = ('qualification', *(f'segment{i:02d}' for i in range(1, 9)),
          'assembly', 'selection', 'evaluation')


def sha_file(path):
    value = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(block)
    return value.hexdigest()


def main():
    started = time.perf_counter()
    result = {'scope': 'read-only originals; no science import or numerical rerun',
              'execution_source_commit': PIN, 'phases': [], 'errors': [],
              'model_calls': 0, 'solver_calls': 0, 'optimizer_updates': 0}
    for name in PHASES:
        directory = ROOT / (name + '_attempt1')
        record = {'phase': name}
        result['phases'].append(record)
        try:
            archive = directory / 'external_feasibility.original.zip'
            receipt = json.loads((directory / 'ARCHIVE_RECEIPT.json').read_text())
            outer = json.loads((directory / 'OUTER_RECEIPT.json').read_text())
            manifest_path = directory / 'OUTER_FILE_MANIFEST.json'
            manifest_bytes = manifest_path.read_bytes()
            manifest = json.loads(manifest_bytes)['files']
            archive_sha = sha_file(archive)
            if archive.stat().st_size != receipt['archive']['bytes']:
                raise AssertionError('archive size differs from original receipt')
            if archive_sha != receipt['archive']['sha256']:
                raise AssertionError('archive SHA differs from original receipt')
            if outer['source_commit'] != PIN or outer['exit_code'] != 0:
                raise AssertionError('unexpected execution pin or process outcome')
            if outer['automatic_retries'] != 0 or outer['timeout']:
                raise AssertionError('unexpected retry or timeout')
            verified = 0
            total_payload_bytes = 0
            with zipfile.ZipFile(archive) as container:
                names = container.namelist()
                if len(names) != len(set(names)):
                    raise AssertionError('duplicate ZIP member')
                if set(names) != set(manifest) | {'OUTER_FILE_MANIFEST.json'}:
                    raise AssertionError('ZIP membership differs from original manifest')
                if container.read('OUTER_FILE_MANIFEST.json') != manifest_bytes:
                    raise AssertionError('archived manifest differs from local original')
                for path, expected in manifest.items():
                    if path.startswith('/') or '..' in Path(path).parts:
                        raise AssertionError('unsafe manifest member')
                    digest, size = hashlib.sha256(), 0
                    with container.open(path) as stream:
                        for block in iter(lambda: stream.read(1024 * 1024), b''):
                            digest.update(block)
                            size += len(block)
                    if (size, digest.hexdigest()) != (expected['bytes'], expected['sha256']):
                        raise AssertionError('archived payload differs: ' + path)
                    local = directory / path
                    if local.stat().st_size != size or sha_file(local) != expected['sha256']:
                        raise AssertionError('local original differs: ' + path)
                    verified += 1
                    total_payload_bytes += size
            attrs = {key: os.getxattr(archive, key).decode('utf-8')
                     for key in os.listxattr(archive) if key.startswith('user.')}
            if not attrs.get('user.library-file-id'):
                raise AssertionError('retained archive lacks Library identity attribute')
            phase_manifest = directory / 'results/FILE_MANIFEST.json'
            phase_files = json.loads(phase_manifest.read_text())['files']
            for path, expected in phase_files.items():
                actual = manifest.get('results/' + path)
                if actual != expected:
                    raise AssertionError('inner/outer manifests disagree: ' + path)
            record.update({'status': 'passed', 'archive_bytes': archive.stat().st_size,
                           'archive_sha256': archive_sha,
                           'archive_members': verified + 1,
                           'payloads_crc_sha_and_local_identity_verified': verified,
                           'payload_bytes': total_payload_bytes,
                           'phase_files': len(phase_files),
                           'phase_manifest_sha256': sha_file(phase_manifest),
                           'library_file_id': attrs['user.library-file-id'],
                           'library_attribute_names': sorted(attrs),
                           'outer_exit_code': outer['exit_code'],
                           'outer_child_seconds': outer['child_wall_seconds'],
                           'automatic_retries': outer['automatic_retries']})
        except Exception as exc:
            record['status'] = 'failed'
            record['error'] = type(exc).__name__ + ': ' + str(exc)
            result['errors'].append({'phase': name, 'error': record['error']})
    result['status'] = 'passed' if not result['errors'] else 'failed'
    result['readback_wall_seconds'] = time.perf_counter() - started
    result['reader_sha256'] = sha_file(Path(__file__).resolve())
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n')
    print(json.dumps({'status': result['status'], 'phases': len(result['phases']),
                      'payloads': sum(r.get('payloads_crc_sha_and_local_identity_verified', 0)
                                      for r in result['phases']),
                      'errors': result['errors'],
                      'readback_wall_seconds': result['readback_wall_seconds']}))
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
