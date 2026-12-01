"""Thin ordinary numerical-study launcher; uses the unchanged P_ALL owner.

This has no HTTP/authentication/service-recovery or interruption-study interface.
It launches one fresh read-only Python child and never retries it.
"""
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import stat
import sys
import time
import traceback
import zipfile

OWNER_SHA = '1d7f22368b547c8bdf573502e53c019b8f64453de64394904d87de87dbfd9e1a'
OWNER_BYTES = 12828
CAP = 32 << 20


def sha(body):
    return hashlib.sha256(body).hexdigest()


def read(path, limit):
    path = Path(path)
    if path.is_symlink() or not path.is_file():
        raise ValueError('regular fixed study file')
    with path.open('rb') as stream:
        body = stream.read(limit + 1)
    if len(body) > limit:
        raise ValueError('complete study file cap')
    return body


def save(path, value):
    body = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    if len(body) > 65536:
        raise ValueError('bounded owner receipt')
    with Path(path).open('xb') as stream:
        stream.write(body)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(Path(path).parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def execute(request_path, request_sha):
    start = time.monotonic()
    raw = read(request_path, 65536)
    if sha(raw) != request_sha:
        raise ValueError('unique request whole SHA')
    request = json.loads(raw)
    if (set(request) != {'schema', 'source_root', 'protocol_sha256', 'inputs', 'output'}
            or request['schema'] != 'hepta-fit53-b49-screen-owned-request-v1'):
        raise ValueError('fixed ordinary-study request')
    source = Path(request['source_root'])
    protocol_path = source / 'PROTOCOL.json'
    protocol_raw = read(protocol_path, 65536)
    if sha(protocol_raw) != request['protocol_sha256']:
        raise ValueError('protocol whole SHA')
    p = json.loads(protocol_raw)
    if p['status'] != 'FROZEN_FOR_ONE_READONLY_CERTIFICATE_SCREEN':
        raise ValueError('DRAFT does not authorize an actual child')
    python_raw = read(Path(sys.executable).resolve(), CAP)
    if {'bytes': len(python_raw), 'sha256': sha(python_raw)} != p['python_executable_pin']:
        raise ValueError('fixed ordinary Python executable')
    for name, expected in p['source_files'].items():
        relative = Path(name)
        if relative.is_absolute() or '..' in relative.parts:
            raise ValueError('source-relative fixed path')
        body = read(source / name, CAP)
        if {'bytes': len(body), 'sha256': sha(body)} != expected:
            raise ValueError('execution source changed: ' + name)
    owner_path = source / 'reference' / 'owned_process.py'
    owner_raw = read(owner_path, CAP)
    if len(owner_raw) != OWNER_BYTES or sha(owner_raw) != OWNER_SHA:
        raise ValueError('unchanged qualified ordinary P_ALL source required')
    inputs_raw = read(request['inputs'], 65536)
    if {'bytes': len(inputs_raw), 'sha256': sha(inputs_raw)} != p['execution_input_manifest']:
        raise ValueError('fixed private locator manifest')
    root = Path(request['output'])
    root.mkdir(mode=0o700, exist_ok=False)
    root_parent_fd = os.open(root.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(root_parent_fd)
    finally:
        os.close(root_parent_fd)
    save(root / 'REQUEST.values.json', request)
    save(root / 'CLAIM.json', {'schema': 'hepta-b49-screen-execution-claim-v1',
         'request_sha256': request_sha, 'protocol_sha256': request['protocol_sha256'],
         'one_child_only': True, 'automatic_retry': False, 'source_files': p['source_files']})
    result = {'schema': 'hepta-b49-screen-owned-final-v1', 'terminal': 'FAILED',
              'request_sha256': request_sha, 'protocol_sha256': request['protocol_sha256'],
              'process': None, 'archive': None, 'error': None, 'scientific_complete': False,
              'scope': 'ordinary read-only numerical screen; no services, auth recovery, models or optimization'}
    try:
        spec = importlib.util.spec_from_file_location('qualified_b49_ordinary_owner', owner_path)
        owner = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(owner)
        argv = [sys.executable, '-B', str(source / 'run.py'), str(protocol_path),
                request['protocol_sha256'], request['inputs'], str(root / 'science')]
        _, process = owner.supervise(argv, root / 'process',
            {'request_sha256': request_sha, 'protocol_sha256': request['protocol_sha256'],
             'ordinary_owner_sha256': OWNER_SHA, 'new_model_calls': 0},
            run_wall=90, cleanup_wall=3)
        result['process'] = process
        if process['cleanup_certain'] is not True or process['process_group_terminated'] is not True:
            result['terminal'] = 'UNKNOWN_CLEANUP'
            raise RuntimeError('unknown writer: no science-tree traversal or retry')
        if (process['terminal'] != 'SUCCEEDED' or process['child_reaped'] is not True
                or process['child_exit_code'] != 0 or process['child_signal'] is not None
                or process['orphan_receipts'] or process['scientific_cost_complete'] is not True):
            raise RuntimeError('ordinary child did not complete normally')
        scientific = json.loads(read(root / 'science' / 'RESULT.json', 65536))
        if (scientific['status'] != 'COMPLETE' or scientific['fit'] != 53
                or scientific['work'].get('single_rows_completed') != 19060
                or scientific['work'].get('screen_calls_completed') != 1):
            raise ValueError('whole fixed screen incomplete')
        result['scientific_complete'] = True
    except BaseException:
        result['error'] = traceback.format_exc()
        if result['process'] is None:
            result['terminal'] = 'UNKNOWN_PROCESS_RECEIPT'
    finally:
        process = result['process']
        # Completed failure prefixes may be retained only after actual writer termination.
        if process is not None and process['cleanup_certain'] is True and process['process_group_terminated'] is True:
            try:
                members, total = {}, 0
                for directory in ('science', 'process'):
                    base = root / directory
                    if not base.exists():
                        continue
                    for path in sorted(base.rglob('*')):
                        if path.is_symlink():
                            raise ValueError('no output symlinks')
                        if path.is_dir():
                            continue
                        if not stat.S_ISREG(path.stat().st_mode):
                            raise ValueError('regular retained output')
                        body = read(path, CAP)
                        total += len(body)
                        if total > CAP or len(members) >= 32:
                            raise ValueError('bounded full original output closure')
                        members[str(path.relative_to(root))] = body
                manifest = {n: {'bytes': len(b), 'sha256': sha(b)} for n, b in members.items()}
                archive_path = root / 'RESULTS.zip'
                with zipfile.ZipFile(archive_path, 'x', compression=zipfile.ZIP_DEFLATED) as archive:
                    for name, body in sorted(members.items()):
                        archive.writestr(name, body)
                    archive.writestr('ARTIFACT_MEMBERS.json', (json.dumps(manifest, sort_keys=True) + '\n').encode())
                with archive_path.open('rb') as stream:
                    os.fsync(stream.fileno())
                with zipfile.ZipFile(archive_path) as archive:
                    if archive.testzip() is not None or set(archive.namelist()) != set(members) | {'ARTIFACT_MEMBERS.json'}:
                        raise ValueError('retained complete ZIP readback')
                    for name, body in members.items():
                        if archive.read(name) != body:
                            raise ValueError('retained original member differs')
                archive_body = read(archive_path, CAP)
                result['archive'] = {'bytes': len(archive_body), 'sha256': sha(archive_body),
                                     'members': len(members) + 1}
            except BaseException:
                result['archive_error'] = traceback.format_exc()
        waited = 0 if process is None else process['waited_cpu_seconds']
        result['whole_cpu_prefix_seconds'] = time.process_time() + waited
        result['whole_wall_prefix_seconds'] = time.monotonic() - start
        result['cost_scope'] = 'Inclusive owner+waited-child prefix through packaging; nested process costs are not added again. Final receipt/exit tail remains outside this prefix.'
        if (result['error'] is None and result['scientific_complete'] and result['archive'] is not None
                and result['whole_cpu_prefix_seconds'] <= 120 and result['whole_wall_prefix_seconds'] <= 150):
            result['terminal'] = 'SUCCEEDED'
        save(root / 'OWNED_FINAL.json', result)
    print(json.dumps(result, sort_keys=True, separators=(',', ':'), allow_nan=False))
    return 0 if result['terminal'] == 'SUCCEEDED' else 1


if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('request_path request_sha256')
    raise SystemExit(execute(*sys.argv[1:]))
