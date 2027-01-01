"""Finite two-arm Linux owner. SOURCE_ONLY until a distinct Root admission."""
import argparse
import hashlib
import os
from pathlib import Path
import resource
import signal
import stat
import subprocess
import sys
import time
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
import owned_children as owned
from bench_contract import (ARM_NAMES, CAPSULE_PIN, CLOSURE_PIN, ELF_PIN, Rejected,
    canonical, need, parse, pin, runtime_gate, verify_freeze)


def create_file(path, raw, cap):
    need(len(raw) <= cap, 'OWNER_FILE_CAP')
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
    try:
        offset = 0
        while offset < len(raw):
            count = os.write(fd, raw[offset:])
            need(count > 0, 'OWNER_WRITE_PROGRESS')
            offset += count
        os.fsync(fd)
    finally:
        os.close(fd)
    return pin(raw)


def small_json(path, cap):
    st = path.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_size <= cap and not path.is_symlink(), 'RESULT_FILE')
    raw = path.read_bytes()
    need(len(raw) == st.st_size, 'RESULT_EXTENT')
    return parse(raw), pin(raw)


def inventory(root, report):
    """Only after known empty owned tree; partial inventory is explicitly false."""
    record = {'complete': False, 'files': [], 'bytes': 0, 'error': None}
    report['retained_inventory'] = record
    try:
        for directory, dirs, files in os.walk(root, followlinks=False):
            dirs.sort()
            files.sort()
            for name in dirs:
                need(not (Path(directory) / name).is_symlink(), 'INVENTORY_SYMLINK_DIRECTORY')
            for name in files:
                path = Path(directory) / name
                st = path.lstat()
                need(stat.S_ISREG(st.st_mode) and not path.is_symlink() and
                     st.st_size <= 8 << 20 and len(record['files']) < 512, 'INVENTORY_FILE_CAP')
                h, total = hashlib.sha256(), 0
                with path.open('rb') as f:
                    while True:
                        b = f.read(65536)
                        if not b:
                            break
                        total += len(b)
                        h.update(b)
                after = path.lstat()
                need(total == st.st_size and
                     (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns) ==
                     (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                     'INVENTORY_CHANGED')
                record['bytes'] += total
                need(record['bytes'] <= 16 << 20, 'OUTPUT_TOTAL_CAP')
                record['files'].append({'path': path.relative_to(root).as_posix(),
                    'bytes': total, 'sha256': h.hexdigest()})
        record['complete'] = True
    except BaseException as error:
        record['error'] = {'type': type(error).__name__, 'message': str(error),
                           'traceback': traceback.format_exc()}
    return record['complete']


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--source-root', required=True)
    parser.add_argument('--hepta-root', required=True)
    parser.add_argument('--admission', required=True)
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    source, hepta, output = map(Path, (args.source_root, args.hepta_root, args.output))
    started, cpu_start = time.monotonic(), time.process_time()
    report = {'schema': 'pft.native-saved88-two-arm-owner.v1', 'status': 'preflight',
        'namespace': 'pft971240-native-saved88-spawn-batch-runtime314-v1', 'arms': [], 'io': {},
        'new_model_calls': 0, 'new_VM_calls': 0, 'new_builds': 0, 'adoption': False,
        'automatic_retries': 0, 'terminal_unknown': False, 'native_invocation_unknown': False,
        'retry_allowed': False, 'error': None}
    code, output_created, ownership_enabled = 1, False, False
    proc = active = None

    def alarm_handler(_sig, _frame):
        raise Rejected('OUTER_WALL_LIMIT')

    try:
        signal.signal(signal.SIGALRM, alarm_handler)
        signal.setitimer(signal.ITIMER_REAL, 240.0)
        need(source.is_absolute() and source.resolve(strict=True) == source and
             hepta.is_absolute() and hepta.resolve(strict=True) == hepta, 'INPUT_ROOTS')
        need(output.is_absolute() and output.parent.resolve(strict=True) == output.parent and
             not output.exists() and not output.is_symlink(), 'CREATE_ONLY_OUTPUT')
        output.mkdir(mode=0o700)
        output_created = True
        create_file(output / 'INTENT.json', canonical({'argv': sys.argv,
            'namespace': report['namespace'], 'retry_allowed': False}) + b'\n', 16384)
        admission, admission_pin = small_json(Path(args.admission), 65536)
        need(admission['schema'] == 'pft.native-saved88-root-admission.v1' and
             admission['authorized'] is True and admission['namespace'] == report['namespace'] and
             admission['arm_order'] == list(ARM_NAMES) and
             admission['input'] == CAPSULE_PIN and admission['elf'] == ELF_PIN and
             admission['hepta_closure'] == CLOSURE_PIN and
             admission['max_route_calls'] == 176 and admission['max_helper_children'] == 89 and
             admission['output_path'] == str(output),
             'ROOT_ADMISSION')
        report['admission'] = admission_pin
        affinity = os.sched_getaffinity(0)
        need(bool(affinity), 'CPU_AFFINITY')
        os.sched_setaffinity(0, {min(affinity)})
        if os.getpriority(os.PRIO_PROCESS, 0) < 15:
            os.setpriority(os.PRIO_PROCESS, 0, 15)
        report['runtime_gate_before'] = runtime_gate(report['io'])
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
        signal.signal(signal.SIGXCPU, signal.SIG_DFL)
        resource.setrlimit(resource.RLIMIT_CPU, (15, 88))
        resource.setrlimit(resource.RLIMIT_FSIZE, (16 << 20, 16 << 20))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        freeze_pin = admission['source_freeze']
        verify_freeze(source, freeze_pin, report['io'])
        report['runtime'] = {'python': sys.version,
            'executable': str(Path(sys.executable).resolve(strict=True)),
            'affinity': sorted(os.sched_getaffinity(0)), 'nice': os.getpriority(os.PRIO_PROCESS, 0),
            'platform': sys.platform, 'machine': os.uname().machine}
        report['ownership'] = owned.enable()
        ownership_enabled = True
        for mode in ARM_NAMES:
            need(time.monotonic() - started < 235.0 and not owned.children(), 'NEXT_ARM_ADMISSION')
            arm = {'mode': mode, 'start_attempted': False, 'handle_returned': False,
                'primary_terminal_received': False, 'terminal_unknown': False, 'errors': [], 'wait4': []}
            report['arms'].append(arm)
            arm_dir = output / mode
            arm_dir.mkdir(mode=0o700)
            stdout_path, stderr_path = output / (mode + '.stdout'), output / (mode + '.stderr')
            arm_started = time.monotonic()
            proc, active, out_fd, err_fd = None, arm, None, None
            try:
                out_fd = os.open(stdout_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
                err_fd = os.open(stderr_path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
                argv = [sys.executable, '-I', '-B', '-S', str(source / 'source/run_arm.py'),
                    '--mode', mode, '--source-root', str(source), '--hepta-root', str(hepta),
                    '--output', str(arm_dir), '--parent', str(os.getpid()),
                    '--freeze-bytes', str(freeze_pin['bytes']), '--freeze-sha256', freeze_pin['sha256']]
                arm['argv'] = argv
                arm['start_attempted'] = True
                proc = subprocess.Popen(argv, stdin=subprocess.DEVNULL, stdout=out_fd, stderr=err_fd,
                    cwd=str(source), start_new_session=True)
                arm['handle_returned'], arm['pid'] = True, proc.pid
                while True:
                    need(stdout_path.stat().st_size <= 262144 and stderr_path.stat().st_size <= 65536,
                         'ARM_LOG_CAP')
                    waited = os.wait4(proc.pid, os.WNOHANG)
                    if waited[0]:
                        owned.retain_wait(arm, waited, 'arm_observation')
                        proc.returncode = arm['primary_exit_code']
                        need(time.monotonic() - arm_started <= 110.0 and
                             time.monotonic() - started < 235.0, 'LATE_TERMINAL')
                        break
                    need(time.monotonic() - arm_started <= 110.0 and
                         time.monotonic() - started < 235.0, 'ARM_OWNER_DEADLINE')
                    time.sleep(0.02)
            except BaseException as error:
                arm['errors'].append({'type': type(error).__name__, 'message': str(error),
                    'traceback': traceback.format_exc()})
            finally:
                for fd in (out_fd, err_fd):
                    if fd is not None:
                        os.close(fd)
                try:
                    owned.cleanup(arm, proc, seconds=5.0)
                except BaseException as error:
                    arm['terminal_unknown'] = True
                    arm['errors'].append({'type': type(error).__name__, 'message': str(error),
                        'traceback': traceback.format_exc()})
                arm['wall_seconds_including_cleanup'] = time.monotonic() - arm_started
                active, proc = None, None
            report['terminal_unknown'] |= bool(arm['terminal_unknown'])
            for name, path in [('stdout', stdout_path), ('stderr', stderr_path)]:
                if path.exists():
                    raw = path.read_bytes()
                    arm[name] = {'path': path.name, **pin(raw)}
            result = None
            result_path = arm_dir / 'ARM_RESULT.json'
            if result_path.exists():
                try:
                    result, result_pin = small_json(result_path, 262144)
                    arm['result'] = {'path': mode + '/ARM_RESULT.json', **result_pin}
                    arm['child_outcome'] = {k: result.get(k) for k in
                        ('status', 'runner_attempted', 'runner_returned', 'runner_validated',
                         'route_calls_validated', 'terminal_unknown', 'error')}
                    report['native_invocation_unknown'] |= result.get('terminal_unknown') is not False
                except BaseException as error:
                    arm['errors'].append({'type': type(error).__name__, 'message': str(error),
                        'traceback': traceback.format_exc()})
                    report['native_invocation_unknown'] = True
            elif arm['start_attempted']:
                report['native_invocation_unknown'] = True
            need(arm.get('complete_owned_cost_available') is True and not arm['errors'] and
                 arm.get('primary_exit_code') == 0 and not arm['terminal_unknown'], 'ARM_TERMINAL_FAILED')
            need(type(result) is dict, 'MISSING_ARM_RESULT')
            need(result['mode'] == mode and result['status'] == 'completed_matched_saved_routes' and
                 result['runner_attempted'] == result['runner_returned'] == result['runner_validated'] ==
                 (88 if mode == 'single88' else 1) and result['route_calls_validated'] == 88 and
                 not result['terminal_unknown'], 'ARM_SCIENTIFIC_RECORD')
            need(stdout_path.read_bytes() == (arm_dir / 'ARM_RESULT.json').read_bytes(), 'ARM_STDOUT_FILE_DIFFER')
            arm['accepted'] = True
        verify_freeze(source, freeze_pin, report['io'])
        report['runtime_gate_after'] = runtime_gate(report['io'])
        need(report['runtime_gate_before'] == report['runtime_gate_after'], 'RUNTIME_CHANGED')
        need(len(report['arms']) == 2 and all(a.get('accepted') is True for a in report['arms']), 'TWO_ARMS')
        report['status'] = 'completed_two_arm_route_comparison'
        report['whole_owned_cpu_seconds_sum'] = sum(a['whole_owned_cpu_seconds'] for a in report['arms'])
        report['whole_owned_peak_rss_max_kib'] = max(a['raw_wait4_peak_rss_max_kib'] for a in report['arms'])
        report['cost_scope'] = ('Two fresh arm-process wait4 trees; do not add their internal children rusage again. '
            'No independent per-native wait4/raw streams are available from the unchanged helper. '
            'A then B fixed order, one observation each; no model or end-to-end speed claim.')
        code = 0
    except BaseException as error:
        report['status'] = 'failed_or_interrupted'
        report['error'] = {'type': type(error).__name__, 'message': str(error), 'traceback': traceback.format_exc()}
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        if active is not None:
            try:
                owned.cleanup(active, proc, seconds=5.0)
            except BaseException:
                active['terminal_unknown'] = True
            report['terminal_unknown'] |= bool(active.get('terminal_unknown', True))
        if output_created:
            try:
                empty = ownership_enabled and not owned.children()
            except BaseException:
                empty = False
            report['final_owned_tree_empty'] = empty
            if empty and not report['terminal_unknown']:
                if not inventory(output, report):
                    report['status'], code = 'retention_inventory_failed', 1
            else:
                report['retained_inventory'] = {'complete': False,
                    'reason': 'Ownership/terminal proof unavailable; do not claim a stable full inventory.'}
                if report['arms']:
                    code = 1
        report['outer_cutoff'] = {'wall_seconds': time.monotonic() - started,
            'self_cpu_seconds': time.process_time() - cpu_start}
        report['cutoff'] = 'Before final OWNER_RESULT serialization/write/fsync/stdout; inventory excludes this final receipt. Raw files and partial prefixes remain.'
        if output_created:
            raw = canonical(report) + b'\n'
            try:
                create_file(output / 'OWNER_RESULT.json', raw, 262144)
                sys.stdout.buffer.write(raw)
                sys.stdout.buffer.flush()
            except BaseException:
                code = 1
    return code


if __name__ == '__main__':
    raise SystemExit(main())
