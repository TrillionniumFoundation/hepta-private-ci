"""Observe one frozen account operation; native H owns timeout and process tree."""
import hashlib
import json
import os
from pathlib import Path
import resource
import subprocess
import sys
import time


def pin(raw):
    return dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest())


def checked(path, expected, cap):
    path = Path(path)
    if path.is_symlink():
        raise ValueError('OBSERVATION_INPUT_SYMLINK')
    with path.open('rb') as f:
        raw = f.read(cap + 1)
    if len(raw) > cap or pin(raw) != expected:
        raise ValueError('OBSERVATION_INPUT_PIN')
    return raw


def main():
    started = time.monotonic()
    os.umask(0o077)
    request_path = Path(sys.argv[1])
    if request_path.is_symlink():
        raise ValueError('OBSERVATION_REQUEST_SYMLINK')
    with request_path.open('rb') as f:
        raw = f.read(16385)
    if len(raw) > 16384 or hashlib.sha256(raw).hexdigest() != sys.argv[2]:
        raise ValueError('OBSERVATION_REQUEST_PIN')
    request = json.loads(raw)
    if set(request) != {'schema', 'source_commit', 'protocol', 'source_root',
            'account', 'request_id', 'operation', 'output', 'interpreter',
            'python_elf', 'observer'} or request['schema'] != 'hepta-saved-blob-observation-request-v1':
        raise ValueError('OBSERVATION_REQUEST_SCHEMA')
    if request['operation'] not in ('complete-once', 'observe'):
        raise ValueError('OBSERVATION_OPERATION')
    release = Path(request['source_root'])
    if release.resolve(strict=True) != release or release != Path(__file__).resolve().parent:
        raise ValueError('OBSERVATION_RELEASE')
    checked(__file__, request['observer'], 32768)
    protocol = json.loads(checked(release / 'PROTOCOL.json', request['protocol'], 32768))
    if (protocol['status'] != 'FROZEN_FOR_ONE_SAVED_BLOB_UPLOAD_CONTINUATION'
            or protocol['observation_source'] != request['observer']):
        raise ValueError('OBSERVATION_PROTOCOL')
    if sys.executable != request['interpreter']:
        raise ValueError('OBSERVATION_INVOCATION')
    checked(Path(sys.executable).resolve(strict=True), request['python_elf'], 16 << 20)
    for name, expected in protocol['source_files'].items():
        checked(release / name, expected, 131072)
    root = Path(request['output'])
    root.mkdir(mode=0o700, exist_ok=False)
    fd = os.open(root.parent, os.O_RDONLY | os.O_DIRECTORY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)

    def save(name, value):
        data = (json.dumps(value, sort_keys=True, indent=2, allow_nan=False) + '\n').encode()
        with (root / name).open('xb') as f:
            if f.write(data) != len(data):
                raise OSError('OBSERVATION_SHORT_WRITE')
            f.flush(); os.fsync(f.fileno())
        fd = os.open(root, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)

    save('REQUEST.json', request)
    argv = [sys.executable, '-B', str(release / 'account_upload_repair.py'),
        request['account'], '--protocol-sha256', request['protocol']['sha256'],
        '--http-timeout', '45', request['operation'], '--request-id', request['request_id']]

    def child_limits():
        resource.setrlimit(resource.RLIMIT_CPU, (18, 20))
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
        resource.setrlimit(resource.RLIMIT_FSIZE, (32 << 20, 32 << 20))

    proc = None; status = None; usage = None; error = None; reaped = False
    try:
        with (root / 'stdout.log').open('xb') as out, (root / 'stderr.log').open('xb') as err:
            proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=out, stderr=err,
                close_fds=True, preexec_fn=child_limits)
            got, status, usage = os.wait4(proc.pid, 0)
            if got != proc.pid:
                raise RuntimeError('OBSERVATION_WRONG_WAIT4')
            reaped = True
            proc.returncode = os.waitstatus_to_exitcode(status)
            out.flush(); os.fsync(out.fileno()); err.flush(); os.fsync(err.fileno())
    except BaseException as exc:
        error = dict(type=type(exc).__name__)
    result = dict(schema='hepta-saved-blob-observed-result-v1', request=pin(raw),
        child_exit_code=None if status is None else os.waitstatus_to_exitcode(status),
        reaped=reaped, error=error,
        waited_child_cpu_seconds=None if usage is None else usage.ru_utime + usage.ru_stime,
        native_owns_timeout_and_tree=True, automatic_retry=False,
        scope='One frozen operation. Child CPU soft18/hard20; whole wait4+parent acceptance20CPU/660wall. Native H separately owns hard wall/group cleanup. Final receipt and console I/O excluded from prefix costs; native terminal remains necessary.')
    stream_budget_ok = reaped
    if reaped:
        result['streams'] = {}
        try:
            for name in ('stdout.log', 'stderr.log'):
                with (root / name).open('rb') as f:
                    data = f.read((4 << 20) + 1)
                result['streams'][name] = dict(pin(data), complete=len(data) <= 4 << 20)
                if len(data) > 4 << 20:
                    stream_budget_ok = False
                elif name == 'stdout.log':
                    result['entry_result'] = json.loads(data)
        except BaseException as exc:
            stream_budget_ok = False
            result['stream_readback_error'] = dict(type=type(exc).__name__)
    parent_cpu = time.process_time()
    cpu = None if usage is None else usage.ru_utime + usage.ru_stime + parent_cpu
    wall = time.monotonic() - started
    result.update(parent_self_cpu_before_final=parent_cpu, inclusive_cpu_before_final=cpu,
        wall_before_final=wall, within_budget=stream_budget_ok and cpu is not None
        and cpu <= 20 and wall <= 660)
    save('RESULT.json', result)
    print(json.dumps(result, sort_keys=True, allow_nan=False), flush=True)
    return 0 if result['child_exit_code'] == 0 and error is None and result['within_budget'] else 4


if __name__ == '__main__':
    raise SystemExit(main())
