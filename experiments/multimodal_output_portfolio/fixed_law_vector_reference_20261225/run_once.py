"""Stdlib source snapshot, one bounded child and unconditional full originals."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
import traceback
import zipfile


def identity(path):
    data = Path(path).read_bytes()
    return {'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def write(path, value):
    with Path(path).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, sort_keys=True, indent=2, allow_nan=False)
        stream.write('\n')


def snapshot(plan, destination):
    source = Path(plan['source']).resolve()
    manifest = source/'SOURCE_MANIFEST.json'
    if identity(manifest)['sha256'] != plan['source_manifest_sha256']:
        raise ValueError('Published manifest failed admission before scientific child import')
    rows = json.loads(manifest.read_bytes())['files']
    for name, expected in rows.items():
        original = source/name
        if (Path(name).is_absolute() or '..' in Path(name).parts or original.is_symlink()
                or not original.resolve().is_relative_to(source) or identity(original) != expected):
            raise ValueError('A complete frozen source member differs')
        target = destination/name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(original, target)
        if identity(target) != expected:
            raise ValueError('The source snapshot changed in transfer')
    shutil.copyfile(manifest, destination/'SOURCE_MANIFEST.json')


def main(plan):
    root = Path(plan['output']).resolve()
    root.mkdir(parents=True, exist_ok=False)
    started = time.perf_counter()
    write(root/'ORIGINAL_PLAN.json', plan)
    receipt = {'schema': 'hepta.fixed-law-vector.outer.v1', 'status': 'admitting',
               'child_launched': False, 'automatic_retries': 0, 'child_limit_seconds': 90}
    stdout = stderr = b''
    archive = root/'fixed_law_vector_first.original.zip'
    try:
        snapshot(plan, root/'source')
        argv = [sys.executable, str(root/'source/verify_vector_reference.py'),
                '--source-manifest-sha256', plan['source_manifest_sha256'],
                '--source-commit', plan['source_commit'], '--runtime-profile', plan['runtime_profile'],
                '--output', str(root/'science')]
        env = os.environ.copy()
        for key in ('OMP_NUM_THREADS', 'OPENBLAS_NUM_THREADS', 'MKL_NUM_THREADS', 'NUMEXPR_NUM_THREADS'):
            env[key] = '1'
        env['PYTHONDONTWRITEBYTECODE'] = '1'
        receipt.update(child_launched=True, argv=argv)
        write(root/'PREIMPORT_ADMISSION.json', receipt)
        try:
            result = subprocess.run(argv, cwd=root/'source', env=env, capture_output=True,
                                    timeout=90, check=False)
            stdout, stderr = result.stdout, result.stderr
            receipt.update(status='passed' if result.returncode == 0 else 'child_failed',
                           exit_code=result.returncode, timeout=False)
        except subprocess.TimeoutExpired as error:
            stdout, stderr = error.stdout or b'', error.stderr or b''
            receipt.update(status='child_timeout', exit_code=None, timeout=True)
    except Exception as error:
        receipt.update(status='outer_failed', error=repr(error), traceback=traceback.format_exc())
    finally:
        (root/'stdout.original.txt').write_bytes(stdout)
        (root/'stderr.original.txt').write_bytes(stderr)
        receipt['wall_seconds_before_archive'] = time.perf_counter()-started
        write(root/'OUTER_RECEIPT.json', receipt)
        members = {str(p.relative_to(root)): identity(p) for p in sorted(root.rglob('*'))
                   if p.is_file() and p != archive}
        write(root/'OUTER_FILE_MANIFEST.json', {'files': members})
        with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as bundle:
            for name in [*members, 'OUTER_FILE_MANIFEST.json']:
                bundle.write(root/name, name)
        result = {'archive': identity(archive), 'science_status': receipt['status'],
                  'no_files_removed': True, 'wall_seconds': time.perf_counter()-started}
        write(root/'ARCHIVE_RECEIPT.json', result)
    print(json.dumps(result, sort_keys=True))
    if receipt['status'] != 'passed' or result['archive']['bytes'] > 32*1024*1024:
        raise SystemExit(1)


if __name__ == '__main__':
    if len(sys.argv) != 2:
        raise SystemExit('One immutable plan JSON is required')
    main(json.loads(Path(sys.argv[1]).read_bytes()))
