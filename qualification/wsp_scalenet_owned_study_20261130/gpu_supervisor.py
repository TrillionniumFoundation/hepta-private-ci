"""One cooperative scientific worker in the original official job group.

No setsid/setpgid, provider operations, GPU imports, or artifact-success claims.
The formal runner still owns final group cleanup, terminal status and fetching.
"""
import ctypes
import errno
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import stat
import sys
import time

LIMITS = dict(soft_cpu_seconds=3000, hard_cpu_seconds=3300,
              hard_wall_seconds=3300, provider_wall_seconds=3600)


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def exact_read(path, expected, cap):
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, 'rb') as stream:
        before = os.fstat(stream.fileno())
        if not stat.S_ISREG(before.st_mode) or not 0 <= before.st_size <= cap:
            raise ValueError('bounded regular whole input')
        raw = stream.read(cap + 1)
        after = os.fstat(stream.fileno())
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if identity(before) != identity(after) or pin(raw) != expected:
        raise ValueError('whole source/config/request changed or differs')
    return raw


def sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def save(path, value):
    raw = canonical(value) + b'\n'
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, 'wb') as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    sync_directory(path.parent)
    if exact_read(path, pin(raw), 1 << 20) != raw:
        raise ValueError('owned receipt complete readback')
    return pin(raw)


def children():
    # This supervisor admits only a single Python thread and a single reaper.
    return [int(x) for x in Path('/proc/self/task/%d/children' % os.getpid()).read_text().split()]


def subreaper():
    if signal.getsignal(signal.SIGCHLD) != signal.SIG_DFL:
        raise ValueError('default SIGCHLD disposition required')
    if len(list(Path('/proc/self/task').iterdir())) != 1 or children():
        raise ValueError('isolated single-thread supervisor with no prior children')
    libc = ctypes.CDLL(None, use_errno=True)
    if libc.prctl(36, 1, 0, 0, 0) != 0:  # PR_SET_CHILD_SUBREAPER
        raise OSError(ctypes.get_errno(), 'set child subreaper')
    flag = ctypes.c_int()
    if libc.prctl(37, ctypes.byref(flag), 0, 0, 0) != 0 or flag.value != 1:
        raise OSError(ctypes.get_errno(), 'verify child subreaper')


def worker_argv(executable, entry, config, config_sha256):
    # science_profile explicitly requires this interpreter flag; inherited
    # environment alone is not its qualification contract.
    return [str(executable), '-B', '-u', entry, config, config_sha256]


def observe(argv, limits, deadline=None):
    """Process core. Production main supplies the exact fixed LIMITS.

Short process controls may pass smaller limits directly; they do not run the
scientific entry or create an execution admission.
"""
    subreaper()
    group = os.getpgrp()
    state = dict(worker_started=False, worker_reaped=False, worker_exit_code=None,
        worker_signal=None, cleanup_certain=False, scientific_cost_complete=False,
        scientific_cpu_seconds=None, scientific_wall_seconds=None,
        waited_cpu_seconds=0.0, same_official_process_group=True,
        unexpected_descendants=[], errors=[], reason=None)
    usage = []
    pid, pidfd, pipe_r, pipe_w = None, None, None, None
    stopped = []
    handlers = {sig: signal.getsignal(sig) for sig in (signal.SIGTERM, signal.SIGINT)}
    for sig in handlers:
        signal.signal(sig, lambda number, frame: stopped.append(number))
    started = time.monotonic()
    end = started + limits['hard_wall_seconds'] if deadline is None else deadline
    reaping_certain, no_children = True, False

    def error(where, exc):
        state['error_count'] = state.get('error_count', 0) + 1
        if len(state['errors']) < 32:
            state['errors'].append(dict(where=where, type=type(exc).__name__, message=str(exc)[:240]))

    def record(found, status, ru):
        usage.append(dict(pid=found, user_cpu_seconds=ru.ru_utime,
            system_cpu_seconds=ru.ru_stime, max_rss_kib=ru.ru_maxrss))
        if found == pid:
            state['worker_reaped'] = True
            if os.WIFEXITED(status):
                state['worker_exit_code'] = os.WEXITSTATUS(status)
            elif os.WIFSIGNALED(status):
                state['worker_signal'] = os.WTERMSIG(status)
            else:
                error('worker_status', ValueError('unknown waited status'))
        else:
            state['unexpected_descendants'].append(dict(pid=found, wait_status=status))

    def wait_one(target):
        if len(usage) >= 64:
            raise ValueError('bounded waited-child ledger exhausted; outer cleanup required')
        found, status, ru = os.wait4(target, os.WNOHANG)
        if found:
            record(found, status, ru)
        return found

    def kill_owned(target, owned_fd=None):
        # No PID signal after reaping. In the fallback, wait4 proves this PID
        # remains our unreaped child; single-reaper ownership prevents reuse.
        try:
            if owned_fd is not None:
                signal.pidfd_send_signal(owned_fd, signal.SIGKILL)
            elif not wait_one(target):
                os.kill(target, signal.SIGKILL)
        except ProcessLookupError:
            pass
        except BaseException as exc:
            error('kill_owned', exc)

    try:
        pipe_r, pipe_w = os.pipe2(os.O_CLOEXEC)
        pid = os.fork()
        if pid == 0:
            try:
                os.close(pipe_w)
                if os.read(pipe_r, 1) != b'1' or os.getpgrp() != group:
                    os._exit(125)
                os.close(pipe_r)
                for sig in handlers:
                    signal.signal(sig, signal.SIG_DFL)
                resource.setrlimit(resource.RLIMIT_CPU,
                    (limits['soft_cpu_seconds'], limits['hard_cpu_seconds']))
                # Official RLIMIT_FSIZE and GPU-compatible address space are
                # inherited. No session/group or address-space override.
                os.execv(argv[0], argv)
            except BaseException as exc:
                os.write(2, (json.dumps(dict(worker_preexec_error=type(exc).__name__)) + '\n').encode())
                os._exit(126)
        state['worker_started'] = True
        state['worker_pid'] = pid
        os.close(pipe_r)
        pipe_r = None
        pidfd = os.pidfd_open(pid)
        if os.getpgid(pid) != group:
            state['same_official_process_group'] = False
            raise ValueError('worker left official group before exec')
        os.write(pipe_w, b'1')
        os.close(pipe_w)
        pipe_w = None
        while not state['worker_reaped']:
            if wait_one(pid):
                break
            if stopped or time.monotonic() >= end:
                state['reason'] = 'official_signal' if stopped else 'worker_wall_limit'
                break
            if os.getpgid(pid) != group:
                state['same_official_process_group'] = False
                raise ValueError('worker changed the official process group')
            time.sleep(0.01)
    except ChildProcessError as exc:
        reaping_certain = False
        error('worker_wait4', exc)
    except BaseException as exc:
        error('launch_or_observe', exc)
    finally:
        for label in ('pipe_r', 'pipe_w'):
            fd = pipe_r if label == 'pipe_r' else pipe_w
            if fd is not None:
                try:
                    os.close(fd)
                except BaseException as exc:
                    error('close_' + label, exc)
        if pid is not None and not state['worker_reaped'] and reaping_certain:
            kill_owned(pid, pidfd)
        cleanup_end = time.monotonic() + 10.0
        while pid is not None and reaping_certain and time.monotonic() < cleanup_end:
            try:
                found = wait_one(-1)
                if found:
                    continue
                pending = children()
                if len(pending) > 64:
                    raise ValueError('unexpected child census cap; outer cleanup required')
                for child in pending:
                    if child == pid:
                        continue
                    fd = None
                    try:
                        fd = os.pidfd_open(child)
                        if os.getpgid(child) != group:
                            state['same_official_process_group'] = False
                        kill_owned(child, fd)
                    except BaseException as exc:
                        error('descendant_cleanup', exc)
                    finally:
                        if fd is not None:
                            try:
                                os.close(fd)
                            except BaseException as exc:
                                error('close_descendant_pidfd', exc)
                time.sleep(0.01)
            except ChildProcessError:
                no_children = True
                break
            except BaseException as exc:
                reaping_certain = False
                error('cleanup_wait4', exc)
                break
        if pid is None:
            no_children = True
        if pidfd is not None:
            try:
                os.close(pidfd)
            except BaseException as exc:
                error('close_worker_pidfd', exc)
        for sig, previous in handlers.items():
            signal.signal(sig, previous)
    elapsed = time.monotonic() - started
    cpu = sum(row['user_cpu_seconds'] + row['system_cpu_seconds'] for row in usage)
    complete = reaping_certain and no_children and state['worker_reaped']
    state.update(waited_usage=usage, waited_cpu_seconds=cpu,
        scientific_cost_complete=complete,
        scientific_cpu_seconds=cpu if complete else None,
        scientific_wall_seconds=elapsed if complete else None,
        observed_wall_seconds=elapsed,
        cleanup_certain=complete and not state['errors'],
        official_process_group=group,
        official_outer_group_cleanup_verified_here=False)
    success = (complete and state['cleanup_certain'] and state['worker_exit_code'] == 0
        and state['worker_signal'] is None and not state['reason']
        and not state['unexpected_descendants'] and state['same_official_process_group']
        and cpu <= limits['soft_cpu_seconds'] and elapsed <= limits['hard_wall_seconds'])
    state['status'] = ('SUCCEEDED' if success else 'UNKNOWN_CLEANUP' if not complete
        or not state['cleanup_certain'] else 'TIMED_OUT' if state['reason'] else 'FAILED')
    return state


def execute(request_path, request_pin, output):
    started = time.monotonic()
    raw = exact_read(request_path, request_pin, 1 << 20)
    request = json.loads(raw)
    if (request.get('schema') != 'hepta-scalenet-worker-request-v1'
            or request.get('phase') not in ('A', 'B') or request.get('arm') not in ('full', 'noprice')
            or request.get('limits') != LIMITS):
        raise ValueError('fixed scientific phase, parent and outer resource contract')
    source_pin = pin(Path(__file__).read_bytes())
    if source_pin['sha256'] != request['runtime']['supervisor_source_sha256']:
        raise ValueError('exact original supervisor source')
    executable = Path(sys.executable).resolve()
    exact_read(executable, request['python_executable_pin'], 128 << 20)
    for name in ('entry', 'config'):
        exact_read(request[name]['path'], request[name]['pin'], 1 << 20)
    output = Path(output)
    output.mkdir(mode=0o700)  # Parent is an already owned official job directory.
    sync_directory(output.parent)
    launch = dict(schema='hepta-scalenet-worker-launch-v1',
        request_sha256=request_pin['sha256'], phase=request['phase'], arm=request['arm'],
        protocol_sha256=request['protocol_sha256'],
        source_closure_sha256=request['source_closure_sha256'],
        supervisor_source_sha256=source_pin['sha256'], runtime=request['runtime'],
        python_executable_pin=request['python_executable_pin'],
        entry_pin=request['entry']['pin'], config_pin=request['config']['pin'],
        limits=LIMITS, official_process_group=os.getpgrp(),
        group_will_be_inherited=True, provider_authority_established_here=False)
    launch_pin = save(output / 'OWNED_LAUNCH.json', launch)
    # Durable intent precedes the fork; the exact curated files are immutable.
    try:
        result = observe(worker_argv(executable, request['entry']['path'],
                          request['config']['path'], request['config']['pin']['sha256']), LIMITS,
                         deadline=started + LIMITS['hard_wall_seconds'])
    except BaseException as exc:
        result = dict(status='UNKNOWN_CLEANUP', worker_started=None, worker_reaped=False,
            scientific_cost_complete=False, scientific_cpu_seconds=None,
            scientific_wall_seconds=None, cleanup_certain=False,
            errors=[dict(where='owner_core', type=type(exc).__name__, message=str(exc)[:240])])
    result.update(schema='hepta-scalenet-worker-final-v1', launch_pin=launch_pin,
        request_sha256=request_pin['sha256'],
        supervisor_self_cpu_prefix=time.process_time(),
        supervisor_wall_through_report_prefix=time.monotonic()-started,
        supervisor_final_receipt_and_exit_cost_included=False,
        provider_input_setup_collect_release_cost_included=False,
        provider_authentication_established_here=False)
    try:
        final_pin = save(output / 'OWNED_FINAL.json', result)
    except BaseException as exc:
        # The official stdout/stderr manifest retains the complete known cost
        # prefix even if the owned final file cannot be durably acknowledged.
        print(json.dumps(dict(status='OWNER_RECEIPT_FAILED', error=type(exc).__name__,
            original_worker_prefix=result), sort_keys=True, allow_nan=False), file=sys.stderr)
        raise
    print(json.dumps(dict(status=result['status'], owner_final_pin=final_pin), sort_keys=True))
    # A late fsync/readback failure or deadline can leave a successful-looking
    # inner receipt. The original formal terminal exit0 remains mandatory.
    return 0 if (result['status'] == 'SUCCEEDED'
        and time.monotonic() - started <= LIMITS['hard_wall_seconds']) else 1


if __name__ == '__main__':
    # This bootstrap request is bound in the official code/payload. No retries.
    try:
        if len(sys.argv) != 5:
            raise ValueError('gpu_supervisor.py REQUEST BYTES SHA256 OWNED_OUTPUT')
        code = execute(sys.argv[1], dict(bytes=int(sys.argv[2]), sha256=sys.argv[3]), sys.argv[4])
    except BaseException as exc:
        print(json.dumps(dict(status='OWNER_FAILED', error=type(exc).__name__,
            message=str(exc)[:240], self_cpu_prefix=time.process_time(),
            worker_cost_not_claimed=True), sort_keys=True), file=sys.stderr)
        code = 1
    raise SystemExit(code)
