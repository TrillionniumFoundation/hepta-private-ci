"""Create-only one-child owner for the frozen bridge controls, SOURCE_ONLY."""
import hashlib
import json
import os
from pathlib import Path
import re
import resource
import signal
import stat
import sys
import time

WALL_SECONDS, CLEANUP_SECONDS = 15, 5
TOTAL_OUTPUT_CAP, FILE_COUNT_CAP = 1048576, 16
FILE_CAP = 262144
IO = {'reads_attempted': 0, 'reads_returned': 0, 'bytes_read_returned': 0,
      'reads_validated': 0, 'writes_attempted': 0, 'writes_returned': 0,
      'bytes_written_returned': 0, 'writes_completed': 0}


class OwnerFailure(ValueError):
    pass


def need(ok, code):
    if not ok:
        raise OwnerFailure(code)


def pin(raw):
    return {'bytes': len(raw), 'sha256': hashlib.sha256(raw).hexdigest()}


def encoded(obj):
    return (json.dumps(obj, ensure_ascii=False, allow_nan=False,
                       sort_keys=True, indent=2) + '\n').encode()


def read_bound(path, cap, expected=None):
    need(path.is_absolute() and path.resolve(strict=True) == path, 'CANONICAL_READ')
    IO['reads_attempted'] += 1
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW)
    try:
        st = os.fstat(fd)
        need(stat.S_ISREG(st.st_mode) and 0 <= st.st_size <= cap, 'READ_TYPE_CAP')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            raw = stream.read(cap + 1)
            IO['reads_returned'] += 1
            IO['bytes_read_returned'] += len(raw)
        after = os.fstat(fd)
        key = lambda x: (x.st_dev, x.st_ino, x.st_size, x.st_mtime_ns, x.st_ctime_ns)
        need(key(st) == key(after) and len(raw) == st.st_size, 'STABLE_READ')
        got = pin(raw)
        need(expected is None or got == expected, 'READ_IDENTITY')
        IO['reads_validated'] += 1
        return raw
    finally:
        os.close(fd)


def write_new(path, raw, cap=FILE_CAP):
    need(type(raw) is bytes and len(raw) <= cap, 'WRITE_CAP')
    IO['writes_attempted'] += 1
    with path.open('xb') as stream:
        n = stream.write(raw)
        IO['writes_returned'] += 1; IO['bytes_written_returned'] += n
        need(n == len(raw), 'SHORT_WRITE')
        stream.flush(); os.fsync(stream.fileno())
    IO['writes_completed'] += 1
    return pin(raw)


def verify(package, expected_sha):
    raw = read_bound(package/'SOURCE_FREEZE_V1.json', 65536)
    need(re.fullmatch('[0-9a-f]{64}', expected_sha) and
         pin(raw)['sha256'] == expected_sha, 'FREEZE_SHA')
    obj = json.loads(raw)
    need(obj['schema'] == 'pft.native176.bridge.controls.source-freeze.v1' and
         type(obj['files']) is dict and 1 <= len(obj['files']) <= 20, 'FREEZE_SCHEMA')
    files, size = {}, 0
    for name, p in obj['files'].items():
        path = Path(name)
        need(type(name) is str and not path.is_absolute() and '..' not in path.parts and
             str(path) == name and '\\' not in name, 'FREEZE_RELATIVE')
        need(type(p) is dict and set(p) == {'bytes', 'sha256'} and
             type(p['bytes']) is int and 0 <= p['bytes'] <= 131072 and
             type(p['sha256']) is str and re.fullmatch('[0-9a-f]{64}', p['sha256']),
             'FREEZE_ENTRY')
        size += p['bytes']; need(size <= 1048576, 'FREEZE_TOTAL')
        files[name] = pin(read_bound(package/path, p['bytes'], p))
    return {'freeze': pin(raw), 'files': files}


def inventory(root):
    records, total = {}, 0
    for directory, dirs, names in os.walk(root, followlinks=False):
        for name in dirs:
            need(not (Path(directory)/name).is_symlink(), 'OUTPUT_DIRECTORY_LINK')
        for name in sorted(names):
            path = Path(directory)/name
            need(not path.is_symlink(), 'OUTPUT_FILE_LINK')
            need(len(records) < FILE_COUNT_CAP, 'OUTPUT_COUNT_CAP')
            raw = read_bound(path, FILE_CAP)
            total += len(raw); need(total <= TOTAL_OUTPUT_CAP, 'OUTPUT_TOTAL_CAP')
            records[str(path.relative_to(root))] = pin(raw)
    return {'files': records, 'bytes': total, 'complete': True}


def rusage_record(usage):
    if usage is None:
        return None
    return {'user_seconds': usage.ru_utime, 'system_seconds': usage.ru_stime,
            'cpu_seconds': usage.ru_utime+usage.ru_stime,
            'max_rss_kib': usage.ru_maxrss, 'minor_faults': usage.ru_minflt,
            'major_faults': usage.ru_majflt, 'voluntary_context_switches': usage.ru_nvcsw,
            'involuntary_context_switches': usage.ru_nivcsw,
            'scope': 'single direct child wait4, including imports, controls and final writes'}


def main():
    start, parent_cpu = time.monotonic(), time.process_time()
    deadline = start + WALL_SECONDS
    result = {'schema': 'pft.native176.bridge.controls.owner.v1', 'status': 'entered',
        'fork_attempted': False, 'fork_returned': False, 'wait4_returned': False,
        'unknown': False, 'errors': [], 'cleanup': {'kill_attempted': False, 'reap_calls': 0},
        'native_runner_calls': 0, 'Core_VM_ELF_calls': 0, 'model_calls': 0,
        'output_inventory_complete': False, 'source_prepost_equal': False}
    output = package = None
    output_owned = False
    expected_sha = None
    child = None
    status = usage = ended = launched = None
    stdout_fd = stderr_fd = None
    exit_value = 1
    try:
        need(sys.platform == 'linux' and len(sys.argv) == 3, 'LINUX_AND_ARGUMENTS')
        package = Path(__file__).resolve(strict=True).parent.parent
        output, expected_sha = Path(sys.argv[1]), sys.argv[2]
        need(output.is_absolute() and output.parent.resolve(strict=True) == output.parent and
             output.name not in ('', '.', '..'), 'OUTPUT_ABSOLUTE_PARENT')
        # mkdir is the durable one-attempt exclusion; an existing output is never reused.
        output.mkdir(mode=0o700)
        output_owned = True
        (output/'science').mkdir(mode=0o700)
        result['source_before'] = verify(package, expected_sha)
        runtime = json.loads(read_bound(package/'RUNTIME_BINDING_V1.json', 65536))
        exe = Path(sys.executable).resolve(strict=True)
        observed_exe = pin(read_bound(exe, 16777216))
        need(sys.version == runtime['sys_version'] and observed_exe == runtime['executable'],
             'FROZEN_PYTHON_RUNTIME')
        result['runtime_before'] = {'sys_version': sys.version, 'executable_path': str(exe),
                                    'executable': observed_exe}
        command = [str(exe), '-I', '-B', '-S', str(package/'source/run_controls.py'),
                   str(package), str(output/'science'), expected_sha]
        result['intent_identity'] = write_new(output/'INTENT_V1.json', encoded({
            'schema': 'pft.native176.bridge.controls.intent.v1', 'command': command,
            'one_child_only': True, 'generation': '2', 'source_freeze_sha256': expected_sha,
            'wall_seconds': 15, 'cleanup_seconds': 5, 'cpu_soft_hard': [9, 10],
            'as_bytes': 134217728, 'affinity_cpus': 1,
            'permission_scope': 'geometry packing and synthetic transport controls only'}))
        stdout_fd = os.open(output/'child.stdout', os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        stderr_fd = os.open(output/'child.stderr', os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        cpus = sorted(os.sched_getaffinity(0)); need(bool(cpus), 'AVAILABLE_CPU')
        need(time.monotonic() < deadline, 'PRELAUNCH_WALL_BUDGET')
        launched = time.monotonic()
        result['fork_attempted'] = True
        child = os.fork()
        if child == 0:
            try:
                os.setsid()
                os.sched_setaffinity(0, {cpus[0]})
                resource.setrlimit(resource.RLIMIT_CPU, (9, 10))
                resource.setrlimit(resource.RLIMIT_AS, (134217728, 134217728))
                resource.setrlimit(resource.RLIMIT_FSIZE, (262144, 262144))
                resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
                os.dup2(stdout_fd, 1); os.dup2(stderr_fd, 2)
                os.close(stdout_fd); os.close(stderr_fd)
                os.chdir(output/'science')
                os.execv(exe, command)
            except BaseException as exc:
                msg = encoded({'child_setup_failed': type(exc).__name__, 'message': str(exc)[:2048]})
                os.write(2, msg[:8192]); os._exit(125)
        result['fork_returned'] = True; result['pid'] = child
        os.close(stdout_fd); stdout_fd = None
        os.close(stderr_fd); stderr_fd = None
        while True:
            pid, s, u = os.wait4(child, os.WNOHANG)
            if pid == child:
                status, usage, ended = s, u, time.monotonic()
                result['wait4_returned'] = True
                break
            need(time.monotonic() < deadline, 'CHILD_WALL_TIMEOUT')
            for filename, cap in (('child.stdout', FILE_CAP), ('child.stderr', 16384)):
                need((output/filename).stat().st_size <= cap, 'CHILD_LOG_CAP')
            time.sleep(0.01)
        need(ended <= deadline, 'CHILD_LATE_TERMINAL')
        need(os.WIFEXITED(status) and os.WEXITSTATUS(status) == 0, 'CHILD_EXIT')
        result['status'] = 'CHILD_RETURNED'
    except BaseException as exc:
        result['errors'].append({'type': type(exc).__name__, 'message': str(exc)[:4096]})
        result['status'] = 'FAILED'
    finally:
        cleanup_deadline = time.monotonic() + CLEANUP_SECONDS
        for fd in (stdout_fd, stderr_fd):
            if fd is not None:
                try: os.close(fd)
                except OSError: pass
        if child is not None and child > 0 and not result['wait4_returned']:
            result['cleanup']['kill_attempted'] = True
            for target in ('group', 'direct_child'):
                try:
                    if target == 'group': os.killpg(child, signal.SIGKILL)
                    else: os.kill(child, signal.SIGKILL)
                except ProcessLookupError:
                    pass
                except BaseException as exc:
                    result['errors'].append({'point': 'kill_'+target, 'type': type(exc).__name__})
            while time.monotonic() < cleanup_deadline:
                try:
                    result['cleanup']['reap_calls'] += 1
                    pid, s, u = os.wait4(child, os.WNOHANG)
                    if pid == child:
                        status, usage, ended = s, u, time.monotonic()
                        result['wait4_returned'] = True
                        break
                except BaseException as exc:
                    result['errors'].append({'point': 'cleanup_wait4', 'type': type(exc).__name__})
                    break
                time.sleep(0.01)
        result['unknown'] = bool(result['fork_attempted'] and not result['wait4_returned'])
        group_absent = False
        if child is not None and child > 0 and result['wait4_returned']:
            try:
                os.killpg(child, 0)
            except ProcessLookupError:
                group_absent = True
            except BaseException as exc:
                result['errors'].append({'point': 'group_observation', 'type': type(exc).__name__})
            else:
                result['cleanup']['kill_attempted'] = True
                try: os.killpg(child, signal.SIGKILL)
                except ProcessLookupError: group_absent = True
                except BaseException as exc:
                    result['errors'].append({'point': 'remaining_group_kill', 'type': type(exc).__name__})
                while not group_absent and time.monotonic() < cleanup_deadline:
                    try: os.killpg(child, 0)
                    except ProcessLookupError: group_absent = True
                    except BaseException: break
                    if not group_absent: time.sleep(0.01)
            if not group_absent:
                result['unknown'] = True
        result['owned_group_absent'] = group_absent
        result['complete_owned_child_cost_available'] = bool(result['wait4_returned'] and group_absent)
        result['whole_child_cost'] = rusage_record(usage)
        result['child_wall_seconds'] = None if launched is None or ended is None else ended-launched
        result['wait_status'] = status
        result['exit_code'] = (os.WEXITSTATUS(status) if status is not None and os.WIFEXITED(status)
                               else -os.WTERMSIG(status) if status is not None and os.WIFSIGNALED(status)
                               else None)
        if output_owned:
            try:
                result['source_after'] = verify(package, expected_sha)
                result['source_prepost_equal'] = result.get('source_before') == result['source_after']
                need(result['source_prepost_equal'], 'SOURCE_PREPOST_IDENTITY')
                exe = Path(sys.executable).resolve(strict=True)
                result['runtime_after'] = {'sys_version': sys.version, 'executable_path': str(exe),
                                          'executable': pin(read_bound(exe, 16777216))}
                need(result.get('runtime_before') == result['runtime_after'], 'RUNTIME_PREPOST_IDENTITY')
            except BaseException as exc:
                result['errors'].append({'point': 'post_identity', 'type': type(exc).__name__,
                                         'message': str(exc)[:4096]})
            if result['wait4_returned'] and group_absent:
                try:
                    inv = inventory(output)
                    result['observed_artifacts'] = inv
                    result['output_inventory_complete'] = True
                    stdout = read_bound(output/'child.stdout', FILE_CAP)
                    stderr = read_bound(output/'child.stderr', 16384)
                    raw = read_bound(output/'science/CONTROL_RESULTS_V1.json', FILE_CAP)
                    receipt, observed = json.loads(stdout), json.loads(raw)
                    need(receipt['result'] == pin(raw) and receipt['status'] == 'CONTROLS_PASSED',
                         'STDOUT_FILE_BINDING')
                    need(observed['status'] == 'CONTROLS_PASSED' and observed['errors'] == [] and
                         len(observed['cases']) == 40 and all(x['validated'] is True for x in observed['cases']),
                         'FULL_CONTROL_RESULTS')
                    led = observed['ledger']
                    need(tuple(led[k] for k in ('api_attempted', 'api_returned', 'api_raised',
                                               'cases_validated')) == (40, 16, 24, 40),
                         'CONTROL_COUNT_GATE')
                    need(observed['native_runner_calls'] == observed['Core_VM_ELF_calls'] ==
                         observed['model_calls'] == 0, 'NO_NATIVE_SCOPE')
                    need(observed['source_and_inputs_before'] == observed['source_and_inputs_after'] ==
                         result['source_before'], 'CHILD_SOURCE_PREPOST')
                    packed = read_bound(output/'science/PACKED_BODY_6272.bin', 6272,
                                        observed['packed_body'])
                    need(len(packed) == 6272 and len(observed['geometry_trace']['pair_certificates']) == 66,
                         'COMPLETE_PACKING_OUTPUT')
                    result['child_stdout'] = pin(stdout); result['child_stderr'] = pin(stderr)
                    result['control_results'] = pin(raw); result['packed_body'] = pin(packed)
                    result['controls'] = {'attempted': 40, 'returned': 16, 'rejected': 24,
                                          'validated': 40, 'actual_runner_calls': 0}
                    need(time.monotonic() <= deadline, 'OWNER_LATE_VALIDATION')
                except BaseException as exc:
                    result['errors'].append({'point': 'saved_output_gate', 'type': type(exc).__name__,
                                             'message': str(exc)[:4096]})
            if (result['status'] == 'CHILD_RETURNED' and not result['unknown'] and
                    result['source_prepost_equal'] and result['output_inventory_complete'] and
                    not result['errors']):
                result['status'] = 'QUALIFICATION_COMPLETED'; exit_value = 0
            else:
                result['status'] = 'UNKNOWN' if result['unknown'] else 'FAILED'
            result['owner_prefix_cost'] = {'cpu_seconds': time.process_time()-parent_cpu,
                'wall_seconds': time.monotonic()-start,
                'cutoff': 'before final owner JSON/manifest serialization, writes and stdout'}
            result['io_prefix'] = dict(IO)
            try:
                raw = encoded(result)
                previous = result.get('observed_artifacts', {}).get('bytes', 0)
                need(previous + len(raw) + 65536 <= TOTAL_OUTPUT_CAP, 'FINAL_OUTPUT_BUDGET')
                result_pin = write_new(output/'OWNER_RESULT_V1.json', raw)
                # Never call a partial inventory complete; UNKNOWN files may still change.
                if result['wait4_returned'] and group_absent:
                    final_inventory = inventory(output)
                    manifest = encoded({'schema': 'pft.native176.bridge.controls.output-manifest.v1',
                        **final_inventory, 'excludes': ['OUTPUT_MANIFEST_V1.json']})
                    need(final_inventory['bytes'] + len(manifest) <= TOTAL_OUTPUT_CAP, 'MANIFEST_TOTAL_CAP')
                    write_new(output/'OUTPUT_MANIFEST_V1.json', manifest, 65536)
                final = encoded({'status': result['status'], 'owner_result': result_pin,
                                 'output': str(output), 'unknown': result['unknown']})
                need(os.write(1, final) == len(final), 'OWNER_STDOUT_SHORT_WRITE')
            except BaseException as exc:
                exit_value = 1
                os.write(2, encoded({'status': 'OWNER_RETENTION_FAILED',
                                    'type': type(exc).__name__, 'message': str(exc)[:2048]}))
        else:
            os.write(1, encoded(result))
    return exit_value


if __name__ == '__main__':
    raise SystemExit(main())
