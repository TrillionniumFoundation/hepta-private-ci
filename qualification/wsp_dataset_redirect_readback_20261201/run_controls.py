"""One bounded offline test process; complete original streams and wait4 receipt."""
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import subprocess
import sys
import time


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def save(path, value):
    raw = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
    with path.open('xb') as f:
        f.write(raw); f.flush(); os.fsync(f.fileno())
    fd = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
    try: os.fsync(fd)
    finally: os.close(fd)


def main():
    started = time.monotonic(); cpu = time.process_time()
    os.umask(0o077)
    root = Path(__file__).resolve().parent
    plan_raw = (root / 'CONTROL_PLAN.json').read_bytes()
    plan = json.loads(plan_raw)
    if plan['status'] != 'FROZEN_FOR_ONE_OFFLINE_CONTROL_INVOCATION':
        raise ValueError('unfrozen public control plan')
    for name, expected in plan['source_files'].items():
        if pin((root / name).read_bytes()) != expected:
            raise ValueError('complete public control source identity')
    output = Path(sys.argv[1]).resolve()
    output.mkdir(mode=0o700, exist_ok=False)
    save(output / 'CLAIM.json', dict(plan=pin(plan_raw), source_files=plan['source_files'],
         control_names=plan['controls'], automatic_retry=False))
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', PYTHONHASHSEED='0',
               CONTINUATION_CONTROL_OUTPUT=str(output))
    child_code = '''import runpy,sys
def guard(event,args):
    if event.startswith("socket.") or event in ("os.fork","os.forkpty","os.posix_spawn","os.exec","os.system","subprocess.Popen"):
        raise PermissionError("Offline control forbids network and child execution: "+event)
sys.addaudithook(guard)
runpy.run_path(sys.argv[1],run_name="__main__")
'''
    def limits():
        resource.setrlimit(resource.RLIMIT_CPU, (5, 6))
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
        resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20, 8 << 20))
    process = None; pidfd = None; status = None; usage = None; error = None; killed = False
    try:
        with (output / 'stdout.log').open('xb') as out, (output / 'stderr.log').open('xb') as err:
            process = subprocess.Popen([sys.executable, '-B', '-c', child_code, str(root / 'test_redirect.py')],
                cwd=root, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                preexec_fn=limits, close_fds=True)
            pidfd = os.pidfd_open(process.pid)
            deadline = started + 15
            while True:
                pid, observed, cost = os.wait4(process.pid, os.WNOHANG)
                if pid:
                    status, usage = observed, cost
                    process.returncode = os.waitstatus_to_exitcode(status)
                    break
                if time.monotonic() >= deadline:
                    signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                    killed = True
                    break
                time.sleep(0.01)
            if status is None:
                cleanup = time.monotonic() + 3
                while time.monotonic() < cleanup:
                    pid, observed, cost = os.wait4(process.pid, os.WNOHANG)
                    if pid:
                        status, usage = observed, cost
                        process.returncode = os.waitstatus_to_exitcode(status)
                        break
                    time.sleep(0.01)
            out.flush(); os.fsync(out.fileno()); err.flush(); os.fsync(err.fileno())
    except BaseException as exc:
        error = dict(type=type(exc).__name__, message=str(exc)[:1024])
        if process is not None and status is None:
            try:
                if pidfd is not None:
                    signal.pidfd_send_signal(pidfd, signal.SIGKILL)
                else:
                    os.kill(process.pid, signal.SIGKILL)  # Never reaped: PID is still anchored.
                killed = True
                cleanup = time.monotonic() + 3
                while time.monotonic() < cleanup:
                    pid, observed, cost = os.wait4(process.pid, os.WNOHANG)
                    if pid:
                        status, usage = observed, cost
                        process.returncode = os.waitstatus_to_exitcode(status)
                        break
                    time.sleep(0.01)
            except BaseException as cleanup_error:
                error['cleanup_error'] = type(cleanup_error).__name__
    finally:
        if pidfd is not None:
            os.close(pidfd)
    child_cpu = None if usage is None else usage.ru_utime + usage.ru_stime
    receipt = dict(schema='hepta-dataset-http302-readback-offline-wait4-v1',
        exit_code=None if status is None else os.waitstatus_to_exitcode(status),
        reaped=status is not None, cleanup_certain=status is not None,
        error=error, timeout_or_cleanup_kill=killed, waited_child_cpu_seconds=child_cpu,
        parent_self_cpu_before_receipt=time.process_time()-cpu,
        inclusive_cpu_before_receipt=None if child_cpu is None else child_cpu+time.process_time()-cpu,
        wall_before_receipt=time.monotonic()-started,
        streams_complete=status is not None, source_plan=pin(plan_raw),
        no_scientific_calls=True, no_provider_calls=True,
        scope='Two public HTTP302/anonymous-GET transport and real journal controls; explicit original-auth and SDK fixture seams. The child audit hook forbids sockets and new processes. Not general provider or numerical qualification.')
    if status is not None:
        receipt['streams'] = {n: pin((output/n).read_bytes()) for n in ('stdout.log','stderr.log')}
    receipt['within_budget'] = (receipt['inclusive_cpu_before_receipt'] is not None
        and receipt['inclusive_cpu_before_receipt'] <= 8 and receipt['wall_before_receipt'] <= 20)
    save(output / 'EXTERNAL_WAIT.json', receipt)
    print(json.dumps(receipt, sort_keys=True, allow_nan=False), flush=True)
    return 0 if receipt['exit_code'] == 0 and not killed and error is None and receipt['within_budget'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
