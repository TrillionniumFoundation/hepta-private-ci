"""Single bounded local pure-math execution with complete durable originals."""
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import subprocess
import sys
import time
import traceback
import zipfile

SECONDS = 60
ADDRESS_SPACE = 512 * 1024 * 1024
RAW_CAP = 32 * 1024 * 1024
MAX_FILES = 200


def encoded(v):
    return (json.dumps(v, sort_keys=True, ensure_ascii=False, indent=2, allow_nan=False) + '\n').encode()


def create(path, data):
    if not isinstance(data, bytes):
        data = encoded(data)
    with open(path, 'xb') as f:
        f.write(data); f.flush(); os.fsync(f.fileno())
    return {'path': str(path), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def read_record(path):
    if not path.is_file() or path.is_symlink():
        raise ValueError('Regular immutable input/source file required: ' + str(path))
    data = path.read_bytes()
    return data, {'path': str(path), 'bytes': len(data), 'sha256': hashlib.sha256(data).hexdigest()}


def inventory(root, manifest_path):
    raw, identity = read_record(manifest_path)
    mf = json.loads(raw)
    checked = []
    for item in mf['members']:
        relative = item['name']
        p = Path(relative)
        if p.is_absolute() or '..' in p.parts:
            raise ValueError('Manifest member must stay under its declared root')
        data, record = read_record(root / p)
        if len(data) != item['bytes'] or record['sha256'] != item['sha256']:
            raise ValueError('Manifest bytes mismatch: ' + relative)
        checked.append({'name': relative, 'bytes': len(data), 'sha256': record['sha256']})
    return {'manifest': identity, 'members': checked}


def child_limits():
    resource.setrlimit(resource.RLIMIT_AS, (ADDRESS_SPACE, ADDRESS_SPACE))
    resource.setrlimit(resource.RLIMIT_CPU, (SECONDS, SECONDS))
    resource.setrlimit(resource.RLIMIT_FSIZE, (RAW_CAP, RAW_CAP))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.setsid()


def size_of(root):
    files = tuple(p for p in root.rglob('*') if p.is_file())
    if len(files) > MAX_FILES or any(p.is_symlink() for p in files):
        raise ValueError('Fixed file-count/no-symlink output admission')
    return sum(p.stat().st_size for p in files)


def main():
    if len(sys.argv) != 2:
        raise ValueError('Explicit immutable task root')
    root = Path(sys.argv[1]).resolve(strict=True)
    output = root / 'actual_v1'
    output.mkdir(exist_ok=False)
    source = root / 'source'
    source_before = inventory(source, root / 'SOURCE_MANIFEST.json')
    input_before = inventory(root / 'inputs', root / 'INPUT_MANIFEST.json')
    create(output / 'SOURCE_BEFORE.json', source_before)
    create(output / 'INPUT_BEFORE.json', input_before)
    originals = output / 'frozen_originals'
    originals.mkdir()
    for directory, info in ((source, source_before), (root / 'inputs', input_before)):
        folder = originals / directory.name
        folder.mkdir()
        for item in info['members']:
            dest = folder / item['name']
            dest.parent.mkdir(parents=True, exist_ok=True)
            create(dest, (directory / item['name']).read_bytes())
    for name in ('SOURCE_MANIFEST.json', 'INPUT_MANIFEST.json', 'PROTOCOL.json', 'THEORY_ZH.md'):
        create(originals / name, (root / name).read_bytes())
    argv = [sys.executable, '-B', str(source / 'qualify_information_v3.py'),
            str(output / 'science'), str(root / 'inputs' / 'COMPACT_SAVED_INPUTS.json')]
    environment = {'PATH': os.defpath, 'LANG': 'C.UTF-8', 'PYTHONHASHSEED': '0', 'PYTHONDONTWRITEBYTECODE': '1'}
    request = {
        'schema': 'ndu.costly-information.requalification.request.v3',
        'argv': argv, 'cwd': str(source), 'environment': environment,
        'wall_seconds': SECONDS, 'cpu_seconds': SECONDS, 'address_space_bytes': ADDRESS_SPACE,
        'raw_output_bytes': RAW_CAP, 'source_manifest': source_before['manifest'],
        'input_manifest': input_before['manifest'], 'single_execution': True,
        'old_execution_reconstruction_claimed': False,
    }
    create(output / 'REQUEST.original.json', request)
    stdout_path, stderr_path = output / 'stdout.original.txt', output / 'stderr.original.txt'
    started = time.monotonic()
    process = None
    error = None
    code = None
    try:
        with open(stdout_path, 'xb') as stdout, open(stderr_path, 'xb') as stderr:
            process = subprocess.Popen(argv, cwd=source, env=environment, stdin=subprocess.DEVNULL,
                                       stdout=stdout, stderr=stderr, preexec_fn=child_limits)
            create(output / 'START.original.json', {'pid': process.pid, 'started_monotonic': started})
            while process.poll() is None:
                if time.monotonic() - started > SECONDS:
                    raise TimeoutError('Frozen60-second wall budget')
                if size_of(output) > RAW_CAP:
                    raise RuntimeError('Frozen32MiB total raw-output budget')
                time.sleep(0.05)
            code = process.returncode
            stdout.flush(); stderr.flush(); os.fsync(stdout.fileno()); os.fsync(stderr.fileno())
    except BaseException as exc:
        error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
        if process is not None and process.poll() is None:
            os.killpg(process.pid, signal.SIGKILL)
            process.wait()
        code = None if process is None else process.returncode
    elapsed = time.monotonic() - started
    after_error = None
    try:
        source_after = inventory(source, root / 'SOURCE_MANIFEST.json')
        input_after = inventory(root / 'inputs', root / 'INPUT_MANIFEST.json')
        create(output / 'SOURCE_AFTER.json', source_after)
        create(output / 'INPUT_AFTER.json', input_after)
        if source_before != source_after or input_before != input_after:
            raise ValueError('Source/input identity changed during qualification')
    except BaseException as exc:
        after_error = {'type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc()}
    result = None
    result_path = output / 'science' / 'RESULT.json'
    if result_path.is_file():
        result = json.loads(result_path.read_bytes())
    success = code == 0 and error is None and after_error is None and result is not None and result['passed']
    status = {
        'schema': 'ndu.costly-information.local-terminal.v3',
        'status': 'SUCCEEDED' if success else 'FAILED', 'exit_code': code,
        'actual_elapsed_seconds': elapsed, 'max_child_rss_kib': resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss,
        'error': error, 'source_after_error': after_error,
        'stdout': read_record(stdout_path)[1] if stdout_path.exists() else None,
        'stderr': read_record(stderr_path)[1] if stderr_path.exists() else None,
        'raw_size_bytes_before_status': size_of(output),
        'models_targets_native_cloud_LP': 0, 'old_failed_status_unchanged': True,
    }
    create(output / 'STATUS.original.json', status)
    archive = root / 'ACTUAL_V3.original.zip'
    with zipfile.ZipFile(archive, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in sorted(output.rglob('*')):
            if p.is_file():
                z.write(p, p.relative_to(output).as_posix())
    with open(archive, 'rb') as f:
        os.fsync(f.fileno())
    archive_bytes, archive_pin = read_record(archive)
    members = []
    with zipfile.ZipFile(archive, 'r') as z:
        if z.testzip() is not None:
            raise ValueError('Archive CRC test failed')
        infos = z.infolist()
        if len({i.filename for i in infos}) != len(infos):
            raise ValueError('Archive duplicate member')
        for info in infos:
            actual = z.read(info)
            original = (output / info.filename).read_bytes()
            if actual != original or len(actual) != info.file_size:
                raise ValueError('Full archive member EOF or bytes mismatch')
            members.append({'name': info.filename, 'bytes': len(actual),
                            'sha256': hashlib.sha256(actual).hexdigest(), 'crc32': info.CRC})
    report = {
        'schema': 'ndu.costly-information.archive.v3', 'archive': archive_pin,
        'members': members, 'full_member_SHA_CRC_EOF_and_raw_identity_passed': True,
        'actual_status': status['status'], 'actual_cases': result['attempted_cases'] if result else None,
        'historical_top_level_attempts': result['historical_total_after_this_run'] if result else None,
        'old_archives_restored': False,
    }
    create(root / 'ARCHIVE_REPORT.json', report)
    create(root / 'ACTUAL_EXECUTION_HANDOFF.json', {
        'status': status['status'], 'archive': archive_pin,
        'report': read_record(root / 'ARCHIVE_REPORT.json')[1],
        'result': read_record(result_path)[1] if result_path.exists() else None,
        'normal_is_local_bounded_subprocess_not_remote_H_job': True,
        'do_not_delete_unique_workspace_originals': True,
    })
    print(json.dumps({'status': status['status'], 'archive': archive_pin,
                      'members': len(members), 'elapsed_seconds': elapsed}, sort_keys=True), flush=True)
    return 0 if success else 1


if __name__ == '__main__':
    raise SystemExit(main())
