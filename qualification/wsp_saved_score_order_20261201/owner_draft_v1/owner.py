"""One ordinary P_ALL owner for the fixed saved-score order diagnostic."""
import hashlib
import json
import os
from pathlib import Path
import resource
import stat
import sys
import time
import traceback
import zipfile


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def write(path, value):
    raw = (json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False) + '\n').encode()
    if len(raw) > 65536:
        raise ValueError('bounded owner record')
    with path.open('xb') as f:
        if f.write(raw) != len(raw):
            raise OSError('short owner write')
        f.flush()
        os.fsync(f.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def main():
    start = time.monotonic()
    os.umask(0o077)
    request_path, request_sha = sys.argv[1:]
    request_raw = Path(request_path).read_bytes()
    if pin(request_raw)['sha256'] != request_sha:
        raise ValueError('frozen original request')
    q = json.loads(request_raw)
    if set(q) != {'schema', 'study_identity', 'source_root', 'protocol_sha256', 'inputs', 'output'}:
        raise ValueError('fixed request shape')
    if q['schema'] != 'hepta-saved-score-order-owned-request-v1' or set(q['inputs']) != {'old', 'new', 'prior'}:
        raise ValueError('fixed three inputs')
    source = Path(__file__).resolve().parent
    if source != Path(q['source_root']).resolve(strict=True):
        raise ValueError('source root identity')
    p_raw = (source / 'PROTOCOL.json').read_bytes()
    if pin(p_raw)['sha256'] != q['protocol_sha256']:
        raise ValueError('fixed protocol')
    p = json.loads(p_raw)
    if p['status'] != 'FROZEN_FOR_ONE_ORIGINAL_SAVED_SCORE_ORDER' or p['study_identity'] != q['study_identity']:
        raise ValueError('DRAFT and changed identity refused')
    for name, expected in p['source_files'].items():
        path = source / name
        if path.is_symlink() or pin(path.read_bytes()) != expected:
            raise ValueError('whole source closure')
    if p['source_files']['owned_process.py'] != {'bytes': 12828, 'sha256': '1d7f22368b547c8bdf573502e53c019b8f64453de64394904d87de87dbfd9e1a'}:
        raise ValueError('original qualified P_ALL source')
    limits = {'child_wall_seconds': 23, 'cleanup_wall_seconds': 5, 'whole_cpu_seconds': 10, 'whole_wall_seconds': 30}
    if p['owner_limits'] != limits:
        raise ValueError('fixed new small resource profile')
    hard = resource.getrlimit(resource.RLIMIT_CPU)[1]
    if hard != resource.RLIM_INFINITY and hard < 485:
        raise ValueError('unchanged supervisor needs bootstrap hard CPU485')
    allowed = sorted(os.sched_getaffinity(0))
    if not allowed:
        raise ValueError('nonempty CPU set')
    os.sched_setaffinity(0, {allowed[0]})
    sys.path.insert(0, str(source))
    import owned_process as O
    if Path(O.__file__).resolve() != source / 'owned_process.py':
        raise ValueError('owner import origin')
    output = Path(q['output'])
    if not output.is_absolute():
        raise ValueError('absolute once-only output')
    space = os.statvfs(output.parent)
    if space.f_bavail * space.f_frsize < 32 << 20:
        raise ValueError('32MiB capacity before child')
    output.mkdir(mode=0o700, exist_ok=False)
    write(output / 'CLAIM.json', {'request_sha256': request_sha, 'protocol_sha256': q['protocol_sha256'],
                                'study_identity': q['study_identity'], 'source_files': p['source_files'],
                                'selected_cpu': allowed[0], 'automatic_retry': False})
    write(output / 'REQUEST.original.json', q)
    process = None
    final = {'schema': 'hepta-saved-score-order-owner-final-v1', 'status': 'FAILED',
             'process': None, 'archive': None, 'whole_cpu_seconds': None, 'whole_wall_seconds': None,
             'source_files': p['source_files'], 'request_sha256': request_sha,
             'protocol_sha256': q['protocol_sha256'], 'whole_budget_is_measured_acceptance': True,
             'bootstrap_cpu_limits': [480, 485], 'entry_cpu_limits': [8, 9],
             'body_cpu_seconds': 5, 'body_wall_seconds': 20,
             'original_numeric235_status': 'FAILED_UNCHANGED', 'production_authority': False}
    try:
        argv = [sys.executable, '-I', '-B', '-S', str(source / 'run.py'), str(request_path), request_sha]
        env = {k: os.environ[k] for k in ('PATH', 'LANG', 'LC_ALL', 'TZ') if k in os.environ}
        _, process = O.supervise(argv, output / 'process',
                                 {'request_sha256': request_sha, 'protocol_sha256': q['protocol_sha256'],
                                  'new_resource_profile': limits}, environment=env, run_wall=23, cleanup_wall=5)
        final['process'] = process
        if not (process['cleanup_certain'] and process['child_reaped'] and process['process_group_terminated']):
            final['status'] = 'UNKNOWN_CLEANUP'
        else:
            members = {}
            for prefix in ('science', 'process'):
                directory = output / prefix
                if not directory.exists():
                    continue
                paths = sorted(directory.iterdir())
                if len(paths) > 12:
                    raise ValueError('fixed flat prefix cap')
                for path in paths:
                    info = path.lstat()
                    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > 4 << 20:
                        raise ValueError('bounded ordinary completed prefix')
                    members[prefix + '/' + path.name] = path.read_bytes()
            for name in ('CLAIM.json', 'REQUEST.original.json'):
                members[name] = (output / name).read_bytes()
            if len(members) > 31 or sum(map(len, members.values())) > 16 << 20:
                raise ValueError('whole prefix cap')
            manifest = {n: pin(b) for n, b in members.items()}
            path = output / 'RESULTS.zip'
            with zipfile.ZipFile(path, 'x', compression=zipfile.ZIP_DEFLATED) as z:
                for name, body in members.items():
                    z.writestr(name, body)
                z.writestr('ARTIFACT_MEMBERS.json', json.dumps(manifest, sort_keys=True, separators=(',', ':')))
            with path.open('rb') as f:
                os.fsync(f.fileno())
            fd = os.open(output, os.O_RDONLY | os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
            with zipfile.ZipFile(path) as z:
                if len(z.namelist()) != len(members) + 1 or z.testzip() is not None:
                    raise ValueError('whole archive CRC and count')
                if any(z.read(n) != b for n, b in members.items()):
                    raise ValueError('complete byte readback')
            body = path.read_bytes()
            if len(body) > 16 << 20:
                raise ValueError('archive cap')
            final['archive'] = dict(pin(body), members=len(members) + 1)
            result = json.loads(members['science/RESULT.json']) if 'science/RESULT.json' in members else {'status': 'MISSING'}
            final['body_status'] = result['status']
            if process['terminal'] == 'SUCCEEDED' and process['child_exit_code'] == 0 and not process['orphan_receipts'] and result['status'] == 'COMPLETE':
                final['status'] = 'COMPLETE'
    except BaseException as exc:
        final['error'] = {'type': type(exc).__name__, 'message': str(exc)[:2048]}
        final['status'] = 'UNKNOWN_CLEANUP' if process is None or not process.get('cleanup_certain') else 'FAILED'
        try:
            write(output / 'OWNER_ERROR.json', {'traceback': traceback.format_exc()})
        except BaseException as secondary:
            final['error_prefix_unavailable'] = type(secondary).__name__
    finally:
        own = resource.getrusage(resource.RUSAGE_SELF)
        final['owner_self_cpu_seconds'] = own.ru_utime + own.ru_stime
        waited = None if process is None or not process.get('scientific_cost_complete') else process['scientific_cpu_seconds']
        final['waited_child_cpu_seconds'] = waited
        if waited is not None:
            final['whole_cpu_seconds'] = waited + final['owner_self_cpu_seconds']
        final['whole_wall_seconds'] = time.monotonic() - start
        if final['status'] == 'COMPLETE' and (final['whole_cpu_seconds'] is None or final['whole_cpu_seconds'] > 10 or final['whole_wall_seconds'] > 30):
            final['status'] = 'FAILED'
            final['budget_exceeded'] = True
        final['unmeasured_tail'] = 'Final owner record/write/exit belongs to external wait4.'
        write(output / 'OWNER_FINAL.json', final)
        print(json.dumps(final, sort_keys=True), flush=True)
    return 0 if final['status'] == 'COMPLETE' else 1


if __name__ == '__main__':
    raise SystemExit(main())
