"""Independent ordinary GD32 owner; new FSIZE profile, unchanged process lifecycle."""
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
    if q['schema'] != 'hepta-fixed-gd32-ordinary-request-v1' or set(q['inputs']) != {'fixed48_package', 'GD128_archive'}:
        raise ValueError('fixed two complete original ZIPs')
    owner_source = Path(__file__).resolve().parent
    source = Path(q['source_root']).resolve(strict=True)
    if not source.is_dir() or owner_source != source.parent / 'owner_source':
        raise ValueError('fixed package and owner sibling layout')
    p_raw = (source / 'PROTOCOL.json').read_bytes()
    if pin(p_raw)['sha256'] != q['protocol_sha256']:
        raise ValueError('fixed protocol')
    p = json.loads(p_raw)
    if p['status'] != 'FROZEN_FOR_ONE_FIXED_GD32_QUALITY_REPLAY' or q['study_identity'] != 'wsp-fixed-gd32-quality-4cbd-v1':
        raise ValueError('DRAFT and changed identity refused')
    if set(p['source_files']) != {'source/run.py','source/replay.py','source/binary64_literal49.py','source/exact_dag_certificate.py'}:
        raise ValueError('fixed four science sources')
    for name, expected in p['source_files'].items():
        path = source / name
        if path.is_symlink() or pin(path.read_bytes()) != expected:
            raise ValueError('whole source closure')
    if set(p['owner_source_files']) != {'owner.py','external_wait.py','entry.py','owned_process.py'}:
        raise ValueError('fixed four owner sources')
    for name, expected in p['owner_source_files'].items():
        path = owner_source / name
        if path.is_symlink() or pin(path.read_bytes()) != expected:
            raise ValueError('whole owner source closure')
    if p['owner_source_files']['owned_process.py'] != {'bytes': 12828, 'sha256': 'bea542a0c57917be9363efd976acc41846f7be508c2159ba710befac60bc7539'}:
        raise ValueError('new FSIZE-only supervisor identity')
    expected_profile = {'body_cpu_seconds': 90, 'body_wall_seconds': 120, 'entry_cpu_limits': [90, 95], 'entry_address_space_bytes': 2147483648, 'entry_file_size_bytes': 67108864, 'owner_file_size_bytes': 100663296, 'owner_limits': {'child_wall_seconds': 125, 'cleanup_wall_seconds': 5, 'whole_cpu_seconds': 100, 'whole_wall_seconds': 150}, 'external_observer': {'wall_deadline_seconds': 155, 'termination_wait_seconds': 5, 'whole_cpu_acceptance_seconds': 100, 'whole_wall_acceptance_seconds': 150}, 'retention': {'science_total_bytes': 67108864, 'science_journal_bytes': 50331648, 'science_result_bytes': 2097152, 'process_stream_bytes': 2097152, 'process_metadata_bytes': 65536, 'archive_bytes': 83886080, 'archive_members_max': 12, 'required_free_bytes': 268435456}, 'bootstrap_cpu_limits': [480, 485], 'whole_budget_is_measured_acceptance': True, 'scope': 'Authenticated cooperative no-spawn science; new independent FSIZE profile, not old byte-identical P_ALL qualification.'}
    limits = expected_profile['owner_limits']
    if p['execution_profile'] != expected_profile:
        raise ValueError('fixed independent GD32 resource profile')
    for kind, limit in ((resource.RLIMIT_AS, 2147483648), (resource.RLIMIT_FSIZE, 100663296)):
        inherited_hard = resource.getrlimit(kind)[1]
        if inherited_hard != resource.RLIM_INFINITY and inherited_hard < limit:
            raise ValueError('owner inherited resource ceiling too small')
        resource.setrlimit(kind, (limit, limit))
    hard = resource.getrlimit(resource.RLIMIT_CPU)[1]
    if hard != resource.RLIM_INFINITY and hard < 485:
        raise ValueError('unchanged supervisor needs bootstrap hard CPU485')
    allowed = sorted(os.sched_getaffinity(0))
    if not allowed:
        raise ValueError('nonempty CPU set')
    os.sched_setaffinity(0, {allowed[0]})
    sys.path.insert(0, str(owner_source))
    import owned_process as O
    if Path(O.__file__).resolve() != owner_source / 'owned_process.py':
        raise ValueError('owner import origin')
    output = Path(q['output'])
    if not output.is_absolute():
        raise ValueError('absolute once-only output')
    space = os.statvfs(output.parent)
    if space.f_bavail * space.f_frsize < 256 << 20:
        raise ValueError('256MiB capacity before child')
    output.mkdir(mode=0o700, exist_ok=False)
    write(output / 'CLAIM.json', {'request_sha256': request_sha, 'protocol_sha256': q['protocol_sha256'],
                                'study_identity': q['study_identity'], 'source_files': p['source_files'], 'owner_source_files': p['owner_source_files'],
                                'selected_cpu': allowed[0], 'automatic_retry': False})
    write(output / 'REQUEST.original.json', q)
    process = None
    final = {'schema': 'hepta-fixed-gd32-owner-final-v1', 'status': 'FAILED',
             'process': None, 'archive': None, 'whole_cpu_seconds': None, 'whole_wall_seconds': None,
             'source_files': p['source_files'], 'owner_source_files': p['owner_source_files'], 'request_sha256': request_sha,
             'protocol_sha256': q['protocol_sha256'], 'whole_budget_is_measured_acceptance': True,
             'bootstrap_cpu_limits': [480, 485], 'entry_cpu_limits': [90, 95],
             'body_cpu_seconds': 90, 'body_wall_seconds': 120,
             'owner_file_size_bytes': 100663296, 'science_file_size_bytes': 67108864,
             'original_GD128_strict_cell_rejection': 'UNCHANGED', 'production_authority': False}
    try:
        argv = [sys.executable, '-I', '-B', '-S', str(owner_source / 'entry.py'),
                str(source / 'source/run.py'), str(request_path), request_sha]
        env = {k: os.environ[k] for k in ('PATH', 'LANG', 'LC_ALL', 'TZ') if k in os.environ}
        _, process = O.supervise(argv, output / 'process',
                                 {'request_sha256': request_sha, 'protocol_sha256': q['protocol_sha256'],
                                  'new_resource_profile': limits}, environment=env, run_wall=125, cleanup_wall=5)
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
                limits_by_name = ({'RETURNED_ARTIFACTS.jsonl': 50331648, 'RESULT.json': 2097152,
                                  'INPUT_FIXED48.original.zip': 13368828, 'INPUT_GD128.original.zip': 355210}
                                 if prefix == 'science' else
                                 {'OWNED_LAUNCH.json': 65536, 'OWNED_PROCESS.json': 65536,
                                  'PROCESS_RESULT.json': 65536, 'STDOUT.log': 2097152, 'STDERR.log': 2097152})
                if not {path.name for path in paths} <= set(limits_by_name):
                    raise ValueError('fixed flat original prefix file names')
                total = 0
                for path in paths:
                    info = path.lstat()
                    if not stat.S_ISREG(info.st_mode) or info.st_nlink != 1 or info.st_size > limits_by_name[path.name]:
                        raise ValueError('bounded ordinary completed prefix')
                    body = path.read_bytes()
                    total += len(body)
                    members[prefix + '/' + path.name] = body
                if prefix == 'science' and total > 67108864:
                    raise ValueError('whole science64MiB bound')
            for name in ('CLAIM.json', 'REQUEST.original.json'):
                members[name] = (output / name).read_bytes()
            if len(members) > 11 or sum(map(len, members.values())) > 80 << 20:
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
            if len(body) > 80 << 20:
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
        if final['status'] == 'COMPLETE' and (final['whole_cpu_seconds'] is None or final['whole_cpu_seconds'] > 100 or final['whole_wall_seconds'] > 150):
            final['status'] = 'FAILED'
            final['budget_exceeded'] = True
        final['unmeasured_tail'] = 'Final owner record/write/exit belongs to external wait4.'
        write(output / 'OWNER_FINAL.json', final)
        print(json.dumps(final, sort_keys=True), flush=True)
    return 0 if final['status'] == 'COMPLETE' else 1


if __name__ == '__main__':
    raise SystemExit(main())
