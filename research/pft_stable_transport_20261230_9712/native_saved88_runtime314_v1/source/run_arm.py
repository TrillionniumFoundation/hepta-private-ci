"""One finite route-only arm. Not executed during preparation."""
import argparse
import ctypes
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bench_contract import (ARM_NAMES, FOREIGN, RESULT_CAP, SIGNATURES, WRITE_CAP,
    Closure, Rejected, accept_many, canonical, load_inputs, need, pin,
    runtime_gate, verify_freeze)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--mode', choices=ARM_NAMES, required=True)
    parser.add_argument('--source-root', required=True)
    parser.add_argument('--hepta-root', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--parent', type=int, required=True)
    parser.add_argument('--freeze-bytes', type=int, required=True)
    parser.add_argument('--freeze-sha256', required=True)
    args = parser.parse_args()
    output = Path(args.output)
    need(output.is_absolute() and output.resolve(strict=True) == output and
         not list(output.iterdir()), 'EMPTY_ARM_OUTPUT')
    report = {'schema': 'pft.native-saved88-arm.v1', 'mode': args.mode, 'status': 'started',
        'runner_attempted': 0, 'runner_returned': 0, 'runner_validated': 0,
        'route_calls_planned': 88, 'route_calls_validated': 0, 'raw_results': [],
        'io': {}, 'model_calls': 0, 'VM_calls': 0, 'builds': 0, 'adoption': False,
        'automatic_retries': 0, 'terminal_unknown': False, 'error': None}
    started_wall, started_cpu = time.monotonic(), time.process_time()
    retained = 0

    def write(name, raw, cap):
        nonlocal retained
        need(len(raw) <= cap and retained + len(raw) <= WRITE_CAP, 'RETAINED_BYTES_CAP')
        report['io']['writes_attempted'] = report['io'].get('writes_attempted', 0) + 1
        with (output / name).open('xb') as f:
            offset = 0
            while offset < len(raw):
                count = f.write(raw[offset:])
                need(type(count) is int and count > 0, 'WRITE_PROGRESS')
                offset += count
                report['io']['written_bytes'] = report['io'].get('written_bytes', 0) + count
            f.flush()
            os.fsync(f.fileno())
        retained += len(raw)
        report['io']['writes_completed'] = report['io'].get('writes_completed', 0) + 1
        return {'path': name, **pin(raw)}

    def alarm_handler(_signum, _frame):
        raise Rejected('ARM_WALL_LIMIT')

    code = 1
    try:
        report['runtime_before'] = runtime_gate(report['io'])
        libc = ctypes.CDLL(None, use_errno=True)
        need(libc.prctl(1, signal.SIGKILL, 0, 0, 0) == 0 and os.getppid() == args.parent,
             'PARENT_DEATH_CUSTODY')
        resource.setrlimit(resource.RLIMIT_AS, (512 << 20, 512 << 20))
        signal.signal(signal.SIGXCPU, signal.SIG_DFL)
        resource.setrlimit(resource.RLIMIT_CPU, (20, 88))
        resource.setrlimit(resource.RLIMIT_FSIZE, (8 << 20, 8 << 20))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        signal.signal(signal.SIGALRM, alarm_handler)
        signal.setitimer(signal.ITIMER_REAL, 105.0)
        freeze_pin = {'bytes': args.freeze_bytes, 'sha256': args.freeze_sha256}
        verify_freeze(args.source_root, freeze_pin, report['io'])
        elf, cases, buffers, expected = load_inputs(args.source_root, report['io'])
        report['inputs_validated'] = True
        closure = Closure(args.source_root, args.hepta_root, report['io'])
        scratch = output / 'helper-scratch'
        scratch.mkdir(mode=0o700)
        schedule = [[i] for i in range(88)] if args.mode == 'single88' else [list(range(88))]
        call_start_wall, call_start_cpu = time.monotonic_ns(), time.process_time_ns()
        call_start_children = resource.getrusage(resource.RUSAGE_CHILDREN)
        for number, indices in enumerate(schedule, 1):
            selected_cases = [cases[i] for i in indices]
            timeout_ms = 1000 if args.mode == 'single88' else 88000
            intent = {'schema': 'pft.native-saved88-call-intent.v1', 'arm': args.mode,
                'helper_call': number, 'ordinals': [i + 1 for i in indices],
                'case_bytes_identity': pin(canonical(selected_cases)),
                'timeout_ms': timeout_ms, 'memory_bytes': 256 << 20,
                'warmup': 0, 'repetitions': 1, 'retry_allowed': False}
            write(f'{number:03d}.intent.json', canonical(intent) + b'\n', 8192)
            report['runner_attempted'] += 1
            result = closure.runner(elf, SIGNATURES, selected_cases, warmup=0, repetitions=1,
                timeout_ms=timeout_ms, memory_bytes=256 << 20,
                foreign_buffer_exports=FOREIGN, capture_buffers=False, _temporary_root=scratch)
            report['runner_returned'] += 1
            terminal = type(result) is dict and result.get('termination_confirmed') is True
            record = {'helper_call': number, 'ordinals': [i + 1 for i in indices],
                'raw_result': None, 'termination_confirmed': terminal, 'accepted': False,
                'result_retention_complete': False}
            report['raw_results'].append(record)
            if not terminal:
                report['terminal_unknown'] = True
            result_raw = canonical(result) + b'\n'
            # Full bounded failure object is saved before the normal size gate.
            result_ref = write(f'{number:03d}.runner.json', result_raw, 3 << 20)
            record.update(raw_result=result_ref, result_retention_complete=True)
            need(len(result_raw) <= RESULT_CAP[args.mode], 'NORMAL_RESULT_CAP')
            acceptance = accept_many(result, [buffers[i] for i in indices], [expected[i] for i in indices])
            record.update(accepted=True, acceptance=acceptance)
            report['runner_validated'] += 1
            report['route_calls_validated'] += len(indices)
            write(f'{number:03d}.accepted.json', canonical(record) + b'\n', 4096)
        after_children = resource.getrusage(resource.RUSAGE_CHILDREN)
        report['helper_interval'] = {'wall_ns': time.monotonic_ns() - call_start_wall,
            'parent_process_cpu_ns': time.process_time_ns() - call_start_cpu,
            'waited_children_user_seconds': after_children.ru_utime - call_start_children.ru_utime,
            'waited_children_system_seconds': after_children.ru_stime - call_start_children.ru_stime,
            'waited_children_peak_rss_kib': after_children.ru_maxrss,
            'scope': 'Fresh arm process; interval includes intent/result fsync and acceptance. Child rusage is collected only for waited children; owner wait4 is the enclosing complete scope.'}
        need(not list(scratch.iterdir()), 'HELPER_SCRATCH_NOT_EMPTY')
        closure.check()
        verify_freeze(args.source_root, freeze_pin, report['io'])
        report['runtime_after'] = runtime_gate(report['io'])
        need(report['runtime_before'] == report['runtime_after'], 'RUNTIME_CHANGED')
        need(report['runner_attempted'] == report['runner_returned'] == report['runner_validated'] ==
             (88 if args.mode == 'single88' else 1) and report['route_calls_validated'] == 88,
             'FINAL_COUNTS')
        need(time.monotonic() - started_wall < 105.0, 'ARM_LATE_COMPLETION')
        report['status'] = 'completed_matched_saved_routes'
        code = 0
    except BaseException as error:
        report['status'] = 'failed_or_interrupted'
        if report['runner_attempted'] > report['runner_returned']:
            report['terminal_unknown'] = True
        report['error'] = {'type': type(error).__name__, 'message': str(error),
            'traceback': traceback.format_exc()}
    finally:
        signal.setitimer(signal.ITIMER_REAL, 0)
        report['compute_cutoff'] = {'wall_seconds': time.monotonic() - started_wall,
            'self_cpu_seconds': time.process_time() - started_cpu}
        report['io_cutoff'] = 'Before final ARM_RESULT write/fsync/stdout; those operations are not included in this snapshot.'
        raw = canonical(report) + b'\n'
        try:
            write('ARM_RESULT.json', raw, 262144)
            sys.stdout.buffer.write(raw)
            sys.stdout.buffer.flush()
        except BaseException as error:
            code = 1
            sys.stderr.write(json.dumps({'status': 'final_retention_failed',
                'type': type(error).__name__, 'traceback': traceback.format_exc()}) + '\n')
            sys.stderr.flush()
    return code


if __name__ == '__main__':
    raise SystemExit(main())
