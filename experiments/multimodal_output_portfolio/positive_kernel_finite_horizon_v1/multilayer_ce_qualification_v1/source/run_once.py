"""Create-only bounded local wrapper, source snapshot, complete streams/archive.

No retry or remote entry. Root alone is authorized to invoke this wrapper.
"""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time
import traceback
import zipfile

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'actual_v1'
WALL_LIMIT = 55
CHILD_WAIT = 45
MAX_ARCHIVE = 128 * 1024 * 1024
MAX_MEMBERS = 1024
sys.path.insert(0, str(ROOT / 'source'))
from typed_journal import identity, write_new, write_json, directory_sync


def source_state(manifest):
    result = {}
    for name in manifest['files']:
        observed = identity(ROOT / name)
        result[name] = {'bytes': observed['bytes'], 'sha256': observed['sha256']}
    return result


def child_limits():
    # Family CPU ceilings sum to soft 40 / hard 45: parent 5/5, child 35/40.
    resource.setrlimit(resource.RLIMIT_CPU, (35, 40))
    resource.setrlimit(resource.RLIMIT_AS, (448 * 1024 * 1024, 448 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_FSIZE, (64 * 1024 * 1024, 64 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    os.setsid()


def archive(deadline):
    paths = []
    total = 0
    for path in sorted(OUT.rglob('*')):
        if path.is_symlink():
            raise ValueError('Archive symlink rejected')
        if path.is_file():
            info = identity(path)
            paths.append((path, info))
            total += info['bytes']
    if len(paths) > MAX_MEMBERS or total > MAX_ARCHIVE:
        raise ValueError('Archive bounds exceeded')
    destination = ROOT / 'ACTUAL.original.zip'
    with zipfile.ZipFile(destination, 'x', compression=zipfile.ZIP_DEFLATED, compresslevel=1) as zipped:
        for path, info in paths:
            if time.monotonic() > deadline:
                raise TimeoutError('Archive deadline')
            zipped.write(path, path.relative_to(OUT).as_posix())
    with destination.open('rb') as stream:
        os.fsync(stream.fileno())
    directory_sync(ROOT)
    if destination.stat().st_size > MAX_ARCHIVE:
        raise ValueError('ZIP byte cap')
    members = []
    with zipfile.ZipFile(destination) as zipped:
        infos = zipped.infolist()
        if len(infos) != len(paths) or len({x.filename for x in infos}) != len(infos):
            raise ValueError('ZIP member count')
        for entry, (path, expected) in zip(infos, paths):
            if entry.filename != path.relative_to(OUT).as_posix():
                raise ValueError('ZIP order/name mismatch')
            digest, size = hashlib.sha256(), 0
            with zipped.open(entry) as stream:
                while True:
                    if time.monotonic() > deadline:
                        raise TimeoutError('Archive full readback deadline')
                    part = stream.read(1024 * 1024)
                    if not part:
                        break
                    digest.update(part)
                    size += len(part)
            if size != expected['bytes'] or digest.hexdigest() != expected['sha256']:
                raise ValueError('ZIP member whole SHA/CRC/EOF mismatch')
            members.append(dict(expected, name=entry.filename, complete_CRC_EOF=True))
    return {'archive': identity(destination), 'members': members, 'member_count': len(members),
            'all_members_whole_SHA_CRC_EOF_verified': True}


def main():
    began = time.monotonic()
    # These are hard per-process bounds, with an explicit aggregate split.
    resource.setrlimit(resource.RLIMIT_CPU, (5, 45))
    resource.setrlimit(resource.RLIMIT_AS, (64 * 1024 * 1024, 512 * 1024 * 1024))
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    allowed = os.sched_getaffinity(0)
    chosen = min(allowed)
    os.sched_setaffinity(0, {chosen})
    manifest_raw = (ROOT / 'SOURCE_MANIFEST.json').read_bytes()
    manifest = json.loads(manifest_raw)
    before = source_state(manifest)
    if before != manifest['files']:
        raise ValueError('Source manifest admission failed')
    OUT.mkdir(exist_ok=False)
    directory_sync(ROOT)
    args = [sys.executable, '-I', '-B', str(ROOT / 'source/qualify.py'), str(OUT)]
    request = {'argv': args, 'cwd': str(OUT), 'wrapper_wall_seconds': WALL_LIMIT,
        'child_wait_seconds': CHILD_WAIT, 'parent_CPU_soft_hard': [5, 5],
        'child_CPU_soft_hard': [35, 40], 'family_CPU_soft_hard_upper': [40, 45],
        'parent_AS_bytes': 64 * 1024 * 1024, 'child_AS_bytes': 448 * 1024 * 1024,
        'family_AS_sum_upper_bytes': 512 * 1024 * 1024, 'cpu_affinity': [chosen],
        'one_child_only': True, 'retry': False, 'candidate_calls_before_this_request': 0}
    write_json(OUT / 'REQUEST.json', request)
    write_json(OUT / 'SOURCE_BEFORE.json', before)
    write_new(OUT / 'MANIFEST.original.json', manifest_raw)
    snapshot = OUT / 'source_snapshot'
    snapshot.mkdir()
    directory_sync(OUT)
    for name in manifest['files']:
        target = snapshot / name
        target.parent.mkdir(parents=True, exist_ok=True)
        write_new(target, (ROOT / name).read_bytes())
    for directory in sorted((p for p in snapshot.rglob('*') if p.is_dir()), reverse=True):
        directory_sync(directory)
    directory_sync(snapshot)
    status, finalization = {'exit_code': None, 'timed_out': False, 'launched': False}, []
    child = None
    try:
        with (OUT / 'STDOUT.original').open('xb') as stdout, (OUT / 'STDERR.original').open('xb') as stderr:
            child = subprocess.Popen(args, cwd=OUT, stdin=subprocess.DEVNULL,
                stdout=stdout, stderr=stderr, preexec_fn=child_limits,
                env={'PATH': os.environ.get('PATH', '/usr/bin:/bin'), 'PYTHONHASHSEED': '0',
                     'PYTHONDONTWRITEBYTECODE': '1', 'OPENBLAS_NUM_THREADS': '1', 'OMP_NUM_THREADS': '1'})
            resource.setrlimit(resource.RLIMIT_CPU, (5, 5))
            resource.setrlimit(resource.RLIMIT_AS, (64 * 1024 * 1024, 64 * 1024 * 1024))
            status['launched'] = True
            status['pid'] = child.pid
            try:
                status['exit_code'] = child.wait(timeout=min(CHILD_WAIT, max(0.01, began + 45 - time.monotonic())))
            except subprocess.TimeoutExpired:
                status['timed_out'] = True
                os.killpg(child.pid, signal.SIGKILL)
                status['exit_code'] = child.wait(timeout=2)
            stdout.flush(); stderr.flush()
            os.fsync(stdout.fileno()); os.fsync(stderr.fileno())
        directory_sync(OUT)
    except BaseException as error:
        status['wrapper_error'] = {'type': type(error).__name__, 'message': str(error),
                                  'traceback': traceback.format_exc()}
        if child is not None and child.poll() is None:
            os.killpg(child.pid, signal.SIGKILL)
            child.wait(timeout=2)
    usage = resource.getrusage(resource.RUSAGE_CHILDREN)
    own = resource.getrusage(resource.RUSAGE_SELF)
    status.update({'wall_seconds_before_archive': time.monotonic()-began,
        'child_user_seconds': usage.ru_utime, 'child_system_seconds': usage.ru_stime,
        'child_max_RSS_KiB_Linux': usage.ru_maxrss, 'parent_user_seconds_before_archive': own.ru_utime,
        'parent_system_seconds_before_archive': own.ru_stime,
        'stdout': identity(OUT / 'STDOUT.original') if (OUT / 'STDOUT.original').exists() else None,
        'stderr': identity(OUT / 'STDERR.original') if (OUT / 'STDERR.original').exists() else None})
    write_json(OUT / 'PROCESS.json', status)
    after = source_state(manifest)
    write_json(OUT / 'SOURCE_AFTER.json', after)
    returned = json.loads((OUT / 'RESULT.json').read_bytes()) if (OUT / 'RESULT.json').exists() else None
    body_ok = (status['exit_code'] == 0 and not status['timed_out'] and before == after
               and returned is not None and returned.get('passed') is True)
    try:
        readback = archive(began + WALL_LIMIT)
    except BaseException as error:
        readback = None
        finalization.append({'stage': 'archive', 'type': type(error).__name__, 'message': str(error),
                             'traceback': traceback.format_exc()})
    own = resource.getrusage(resource.RUSAGE_SELF)
    final = {'schema': 'ndu.multilayer-ce.wrapper-receipt.v1',
        'passed': body_ok and readback is not None and not finalization,
        'body_passed': body_ok, 'source_unchanged': before == after,
        'process': status, 'archive_readback': readback, 'finalization_errors': finalization,
        'wall_seconds': time.monotonic()-began,
        'parent_user_seconds': own.ru_utime, 'parent_system_seconds': own.ru_stime,
        'family_CPU_seconds': own.ru_utime+own.ru_stime+usage.ru_utime+usage.ru_stime,
        'execution_retried': False}
    if final['wall_seconds'] > WALL_LIMIT or final['family_CPU_seconds'] > 45:
        final['passed'] = False
    write_json(ROOT / 'ARCHIVE_READBACK.json', final)
    print(json.dumps({'passed': final['passed'], 'process_exit': status['exit_code'],
        'archive': None if readback is None else readback['archive'],
        'wall_seconds': final['wall_seconds']}, sort_keys=True))
    return 0 if final['passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
