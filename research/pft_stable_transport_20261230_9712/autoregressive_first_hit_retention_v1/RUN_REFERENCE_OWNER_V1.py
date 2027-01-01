"""Own exactly one fixed Node integer-reference call and retain its complete terminal."""
from pathlib import Path
import hashlib
import json
import os
import resource
import signal
import sys
import time

BASE = Path(__file__).resolve().parent
SOURCE = BASE / 'source'
ACTUAL = BASE / 'actual_v1'
NODE = Path('/opt/codex/runtimes/codex-primary-runtime/dependencies/node/bin/node')
NODE_PIN = {'bytes': 129068136, 'sha256': '564f3d4289b0ce68b048c6ec3555e7b37154ff4419409c7f1319ab211609d9cd'}
PINS = json.loads((BASE / 'ROOT_SOURCE_PINS_V1.json').read_text())


def identity(path):
    h = hashlib.sha256()
    n = 0
    with path.open('rb') as stream:
        while block := stream.read(262144):
            n += len(block)
            h.update(block)
    return {'bytes': n, 'sha256': h.hexdigest()}


def write_new(path, doc):
    raw = (json.dumps(doc, ensure_ascii=True, indent=2) + '\n').encode()
    if len(raw) > 131072:
        raise RuntimeError('OWNER_RECORD_CAP')
    with path.open('xb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def verify_sources():
    out = {}
    for pin in PINS:
        seen = identity(SOURCE / pin['path'])
        if seen != {'bytes': pin['bytes'], 'sha256': pin['sha256']}:
            raise RuntimeError('SOURCE_PIN:' + pin['path'])
        out[pin['path']] = seen
    return out


def main():
    owner_start = time.monotonic()
    source_before = verify_sources()
    node_before = identity(NODE)
    if node_before != NODE_PIN:
        raise RuntimeError('NODE_PIN')
    affinity = sorted(os.sched_getaffinity(0))
    if not affinity:
        raise RuntimeError('CPU_AFFINITY')
    ACTUAL.mkdir(exist_ok=False)
    runner = BASE / 'RUN_REFERENCE_ONCE_V1.cjs'
    runner_before = identity(runner)
    argv = [str(NODE), '--jitless', '--max-old-space-size=128',
            '--v8-pool-size=1', str(runner), str(SOURCE / 'zero_hit_integer_reference_v1.js'),
            str(ACTUAL / 'NODE_OBSERVATION.json')]
    started = {'schema': 'pft.first_hit.started.v1', 'source_before': source_before,
               'node_before': node_before, 'runner_before': runner_before, 'argv': argv,
               'child_cpu_seconds': [20, 25], 'child_AS_bytes': 16 << 30,
               'child_heap_MiB': 128, 'child_FSIZE_bytes': 131072,
               'affinity': [affinity[0]], 'wall_seconds': 30, 'cleanup_seconds': 5,
               'core_call_cap': 1, 'model_calls': 0, 'samples_drawn': 0,
               'source_only_records_preserved': True}
    write_new(ACTUAL / 'STARTED.json', started)
    stdout = (ACTUAL / 'stdout.json').open('xb')
    stderr = (ACTUAL / 'stderr.log').open('xb')
    pid = None
    waited = None
    killed = False
    timed_out = False
    error = None
    begun = time.monotonic()
    try:
        pid = os.fork()
        if pid == 0:
            try:
                os.setsid()
                resource.setrlimit(resource.RLIMIT_CPU, (20, 25))
                resource.setrlimit(resource.RLIMIT_AS, (16 << 30, 16 << 30))
                resource.setrlimit(resource.RLIMIT_FSIZE, (131072, 131072))
                resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
                resource.setrlimit(resource.RLIMIT_NOFILE, (128, 128))
                os.sched_setaffinity(0, {affinity[0]})
                if os.nice(0) < 15:
                    os.nice(15 - os.nice(0))
                devnull = os.open('/dev/null', os.O_RDONLY)
                os.dup2(devnull, 0)
                os.dup2(stdout.fileno(), 1)
                os.dup2(stderr.fileno(), 2)
                os.closerange(3, 128)
                os.execve(str(NODE), argv, {'LANG': 'C.UTF-8', 'TZ': 'UTC', 'PATH': str(NODE.parent) + ':/usr/bin:/bin'})
            except BaseException as exc:
                os.write(2, ('CHILD_EXEC_FAILURE:' + type(exc).__name__ + '\n').encode())
                os._exit(127)
        deadline = begun + 30
        while time.monotonic() < deadline:
            seen = os.wait4(pid, os.WNOHANG)
            if seen[0] == pid:
                waited = seen
                break
            time.sleep(0.02)
        if waited is None:
            timed_out = True
    except BaseException as exc:
        error = {'type': type(exc).__name__}
    finally:
        if pid is not None and pid > 0 and waited is None:
            end_cleanup = time.monotonic() + 5
            try:
                if os.getpgid(pid) == pid:
                    os.killpg(pid, signal.SIGKILL)
                else:
                    os.kill(pid, signal.SIGKILL)
                killed = True
            except ProcessLookupError:
                pass
            except BaseException as exc:
                error = {'type': type(exc).__name__, 'stage': 'owned_kill'}
            while time.monotonic() < end_cleanup:
                try:
                    seen = os.wait4(pid, os.WNOHANG)
                except ChildProcessError:
                    break
                if seen[0] == pid:
                    waited = seen
                    break
                time.sleep(0.02)
        observed_wall = time.monotonic() - begun
        for stream in (stdout, stderr):
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
    record = {'schema': 'pft.first_hit.owner-result.v1', 'pid': pid, 'fork_returned': pid is not None,
              'reaped': waited is not None, 'terminal_unknown': waited is None,
              'timeout': timed_out, 'kill_sent': killed, 'error': error,
              'child_wall_seconds_fork_through_terminal_observation': observed_wall,
              'source_before': source_before, 'node_before': node_before,
              'runner_before': runner_before, 'model_calls': 0, 'samples_drawn': 0,
              'whole_child_cpu_seconds': None, 'child_maxrss_kib': None, 'exit_code': None,
              'status': 'not_established'}
    if waited is not None:
        _, status, usage = waited
        record.update(wait_status=status, exit_code=os.waitstatus_to_exitcode(status),
                      whole_child_cpu_seconds=usage.ru_utime + usage.ru_stime,
                      child_user_seconds=usage.ru_utime, child_system_seconds=usage.ru_stime,
                      child_maxrss_kib=usage.ru_maxrss,
                      cost_scope='One complete child including its limit setup and Node execution through wait4; not outer Python/setup/publication CPU.')
    record['stdout'] = identity(ACTUAL / 'stdout.json')
    record['stderr'] = identity(ACTUAL / 'stderr.log')
    record['sources_unchanged'] = False
    try:
        record['source_after'] = verify_sources()
        record['node_after'] = identity(NODE)
        record['runner_after'] = identity(runner)
        record['sources_unchanged'] = record['source_after'] == source_before and record['node_after'] == node_before and record['runner_after'] == runner_before
    except BaseException as exc:
        record['source_after_error'] = type(exc).__name__
    record['logs_complete'] = waited is not None and record['stdout']['bytes'] <= 16384 and record['stderr']['bytes'] <= 131072
    if record['stdout']['bytes'] <= 16384:
        try:
            result = json.loads((ACTUAL / 'stdout.json').read_text())
            record['reference_status'] = result.get('status')
            record['reference_counts'] = result.get('counts')
            c = result.get('counts', {})
            record['literal_plan_counts_match'] = c.get('claims_validated') == 7 and c.get('relation_returned') == 12 and c.get('power_returned') == 24
            if (record['exit_code'] == 0 and not timed_out and not killed and error is None and record['logs_complete']
                    and record['sources_unchanged'] and result.get('status') == 'completed_passed'
                    and record['literal_plan_counts_match']):
                record['status'] = 'completed_passed'
        except BaseException as exc:
            record['result_parse_error'] = type(exc).__name__
    obs = ACTUAL / 'NODE_OBSERVATION.json'
    if obs.is_file():
        record['node_observation'] = identity(obs)
    own = resource.getrusage(resource.RUSAGE_SELF)
    record['owner_observation_before_final_record'] = {'wall_seconds': time.monotonic() - owner_start,
        'cpu_user_seconds': own.ru_utime, 'cpu_system_seconds': own.ru_stime,
        'maxrss_kib': own.ru_maxrss, 'cutoff': 'Before final record encode/write/fsync and stdout; excludes child CPU.'}
    write_new(ACTUAL / 'OUTER_RESULT.json', record)
    print(json.dumps(record, sort_keys=True))
    return 0 if record['status'] == 'completed_passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
