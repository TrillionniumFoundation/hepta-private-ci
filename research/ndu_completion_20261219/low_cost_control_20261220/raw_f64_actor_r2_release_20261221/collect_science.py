"""External actual-wait collector for one root-authorized raw96 qualification."""
import argparse
import ctypes as C
from datetime import datetime, timezone
import errno
import hashlib
import json
import os
from pathlib import Path
import platform
import signal
import shutil
import subprocess
import sys
import time
import traceback


ROOT = Path('/home/qian-qi/hepta-raw96-282018167c22/r2')
RELATIVE = Path('research/ndu_completion_20261219/low_cost_control_20261220/raw_f64_actor_native_20261221')


def require(ok, message):
    if not ok:
        raise ValueError(message)


def identity(path):
    digest, size = hashlib.sha256(), 0
    with path.open('rb') as source:
        for block in iter(lambda: source.read(1024 * 1024), b''):
            digest.update(block)
            size += len(block)
    return dict(bytes=size, sha256=digest.hexdigest())


def write(path, value):
    with path.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(value, sort_keys=True, indent=2) + '\n')
        stream.flush()
        os.fsync(stream.fileno())


def inventory(root):
    result = {}
    for path in sorted(root.rglob('*')):
        require(not path.is_symlink(), 'No symlink in closed collector or outer artifacts')
        if path.is_file():
            result[str(path.relative_to(root))] = identity(path)
    return result


class SigSet(C.Structure):
    _fields_ = [('words', C.c_ulong * 16)]


class SigAction(C.Structure):
    _fields_ = [('handler', C.c_void_p), ('mask', SigSet), ('flags', C.c_int), ('restorer', C.c_void_p)]


def namespace_identity():
    return {name: os.readlink('/proc/self/ns/' + name) for name in ('pid', 'pid_for_children')}


def require_single_waiter():
    status = Path('/proc/self/status').read_text().splitlines()
    require(int(next(line.split()[1] for line in status if line.startswith('Threads:'))) == 1,
            'One collector thread and one waiter required')


def wait_preconditions():
    require(platform.system() == 'Linux' and platform.machine().lower() in ('x86_64', 'amd64')
            and platform.libc_ver()[0] == 'glibc' and C.sizeof(C.c_void_p) == 8, 'Fixed Linux/glibc wait contract')
    require(C.sizeof(SigSet) == 128 and C.sizeof(SigAction) == 152
            and SigAction.flags.offset == 136 and SigAction.restorer.offset == 144, 'Fixed sigaction ABI')
    require(signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL, 'Default Python SIGCHLD disposition')
    libc = C.CDLL(None, use_errno=True)
    libc.sigaction.argtypes = [C.c_int, C.POINTER(SigAction), C.POINTER(SigAction)]
    libc.sigaction.restype = C.c_int
    disposition = SigAction()
    require(libc.sigaction(signal.SIGCHLD, None, C.byref(disposition)) == 0, 'Read kernel SIGCHLD disposition')
    require(disposition.handler is None and not disposition.flags & 2, 'No ignored SIGCHLD or SA_NOCLDWAIT')
    require_single_waiter()
    namespace = namespace_identity()
    require(namespace['pid'] == namespace['pid_for_children'], 'Parent and child PID namespace coordinate')
    try:
        unexpected = os.waitid(os.P_ALL, 0, os.WEXITED | os.WNOHANG | os.WNOWAIT)
    except ChildProcessError as error:
        require(error.errno == errno.ECHILD, 'Expected initial kernel ECHILD')
    else:
        raise RuntimeError('Collector already has a child: ' + str(unexpected))
    return dict(namespace=namespace, sigchld_flags=disposition.flags, initial_waitid='ECHILD',
                threads=1, collector_subreaper_enabled=False)


def observe_and_wait(process, contract, record):
    require(namespace_identity() == contract['namespace'], 'Unchanged PID namespace before wait')
    require_single_waiter()
    require(signal.getsignal(signal.SIGCHLD) == signal.SIG_DFL, 'Unchanged default SIGCHLD')
    info = os.waitid(os.P_PID, process.pid, os.WEXITED | os.WNOWAIT)
    require(info is not None and info.si_pid == process.pid
            and info.si_code in (os.CLD_EXITED, os.CLD_KILLED, os.CLD_DUMPED), 'Actual unreaped kernel terminal')
    record['outer_waitid_terminal'] = {name: getattr(info, name) for name in
        ('si_pid', 'si_uid', 'si_signo', 'si_status', 'si_code')}
    expected = info.si_status if info.si_code == os.CLD_EXITED else -info.si_status
    record['kernel_expected_returncode'] = expected
    record['actual_outer_exit_code'] = process.wait()
    require(record['actual_outer_exit_code'] == expected, 'Actual Popen.wait must match kernel terminal')
    record['actual_outer_wait_confirmed'] = True


def source_inventory(plan, freeze_sha):
    files = {}
    for name, row in plan['members'].items():
        if name.startswith('repo/'):
            path = ROOT / 'input' / name
            actual = identity(path)
            require(actual == {k: row[k] for k in ('bytes', 'sha256')}, 'Transferred source identity changed')
            files[name] = actual
    freeze = ROOT / 'input/repo' / RELATIVE / 'SOURCE_FREEZE.json'
    files['repo/' + str(RELATIVE / 'SOURCE_FREEZE.json')] = identity(freeze)
    require(len(files) == 21 and identity(freeze)['sha256'] == freeze_sha, 'Exact 21 sources and complete freeze')
    return files


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--plan', type=Path, required=True)
    for name in ('plan-sha256', 'freeze-sha256', 'collector-sha256', 'publication'):
        parser.add_argument('--' + name, required=True)
    for name in ('output', 'execution'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    require(identity(args.plan)['sha256'] == args.plan_sha256
            and identity(Path(__file__))['sha256'] == args.collector_sha256, 'Fixed collector and migration plan')
    plan = json.loads(args.plan.read_bytes())
    require(plan['schema'] == 'hepta.raw96.transport-plan.v1' and plan['remote_root'] == str(ROOT), 'Owned task plan')
    require(json.loads((ROOT / 'TASK.json').read_bytes())['plan_sha256'] == args.plan_sha256, 'Owned task marker')
    require(len(args.publication) == 40 and all(c in '0123456789abcdef' for c in args.publication), 'Exact published commit')
    output, execution = args.output.resolve(), args.execution.resolve()
    require(output == ROOT / 'raw_f64_actor_native_run_20261221'
            and execution == ROOT / 'execution/science_v1'
            and not output.exists() and not execution.exists(), 'Unique, fresh run and collector destinations')
    require(Path(sys.executable).resolve() == Path('/usr/bin/python3.12')
            and list(sys.version_info[:3]) == [3, 12, 3] and not sys.flags.optimize, 'C2 Python collector')
    require(shutil.disk_usage(ROOT).free >= 512 * 1024**2, 'Required remote initial disk reserve')
    before = source_inventory(plan, args.freeze_sha256)
    command = list(plan['identity_only_freeze_command'])
    require(command[0:2] == ['/usr/bin/python3.12', '-B']
            and command[2] == str(ROOT / 'input/repo' / RELATIVE / 'vector_identity.py'), 'Original freeze argument template')
    command[2] = str(ROOT / 'input/repo' / RELATIVE / 'outer_vectors.py')
    command += ['--freeze-sha256', args.freeze_sha256, '--publication', args.publication, '--output', str(output)]
    execution.mkdir(mode=0o700)
    started = time.monotonic()
    record = dict(schema='hepta.raw96.external-collector.v1', command=command, publication=args.publication,
                  source_freeze_sha256=args.freeze_sha256, source=identity(Path(__file__)),
                  plan=identity(args.plan), identity_before=before, automatic_retry=False,
                  host_timeout_seconds=4500, host_timeout_scope='Whole HeptaRuntime job, separate from frozen 3600-second driver wait',
                  started_utc=datetime.now(timezone.utc).isoformat(), actual_outer_exit_code=None,
                  actual_outer_wait_confirmed=False, outer_closed_confirmed=False,
                  external_tool_terminal_still_required=True)
    write(execution / 'START.json', record)
    passed = False
    try:
        record['wait_preconditions'] = wait_preconditions()
        with (execution / 'outer.stdout').open('xb') as stdout, (execution / 'outer.stderr').open('xb') as stderr:
            process = subprocess.Popen(command, cwd=ROOT / 'input/repo', stdin=subprocess.DEVNULL,
                                       stdout=stdout, stderr=stderr)
            try:
                write(execution / 'LAUNCH.json', dict(pid=process.pid, command=command, wait_called=True))
            finally:
                observe_and_wait(process, record['wait_preconditions'], record)
            code = record['actual_outer_exit_code']
            stdout.flush()
            stderr.flush()
            os.fsync(stdout.fileno())
            os.fsync(stderr.fileno())
        write(execution / 'OUTER_TERMINAL.json', dict(actual_popen_wait_return=code, pid=process.pid,
              kernel_terminal=record['outer_waitid_terminal'], kernel_expected_returncode=record['kernel_expected_returncode'],
              stdout=identity(execution / 'outer.stdout'), stderr=identity(execution / 'outer.stderr'),
              elapsed_seconds=time.monotonic() - started, publication=args.publication))
        record['identity_after'] = source_inventory(plan, args.freeze_sha256)
        require(before == record['identity_after'], 'Source changed during outer execution')
        manifest_path, result_path = output / 'MANIFEST.json', output / 'RESULT.json'
        manifest, result = json.loads(manifest_path.read_bytes()), json.loads(result_path.read_bytes())
        actual = inventory(output)
        actual.pop('MANIFEST.json')
        require(manifest['output_complete'] is True and manifest['files'] == actual, 'Complete unchanged outer artifact inventory')
        cleanup = result.get('descendant_cleanup', {})
        require(result['schema'] == 'hepta.raw-f64-actor-native.overall.v1' and result['output_complete'] is True
                and cleanup.get('complete') is True and cleanup.get('final_waitid') == 'ECHILD'
                and result['publication'] == args.publication
                and result['source_freeze_sha256'] == args.freeze_sha256, 'Closed outer runtime gate')
        record.update(outer_closed_confirmed=True, outer_manifest=identity(manifest_path), outer_result=identity(result_path))
        require(code == 0 and result['passed'] is True and result['exit_code'] == result['driver_exit_code'] == 0
                and result['timed_out'] is False and cleanup.get('observed') == [], 'Successful outer scientific result')
        record['scientific_counts'] = result['scientific']['counts']
        passed = True
    except BaseException:
        record['failure'] = traceback.format_exc()
    complete = record['actual_outer_wait_confirmed'] and record['outer_closed_confirmed']
    record.update(passed=passed, collector_exit_code=0 if passed else 1, output_complete=complete, snapshot_only=not complete,
                  elapsed_seconds=time.monotonic() - started, ended_utc=datetime.now(timezone.utc).isoformat(),
                  free_bytes_after=shutil.disk_usage(ROOT).free)
    write(execution / 'RESULT.json', record)
    write(execution / 'MANIFEST.json', dict(files=inventory(execution), output_complete=complete, snapshot_only=not complete))
    print(json.dumps(dict(passed=passed, collector_exit_code=record['collector_exit_code'],
                         actual_outer_exit_code=record['actual_outer_exit_code'],
                         output_complete=complete, snapshot_only=not complete,
                         counts=record.get('scientific_counts'), external_tool_terminal_still_required=True)), flush=True)
    return record['collector_exit_code']


if __name__ == '__main__':
    raise SystemExit(main())
