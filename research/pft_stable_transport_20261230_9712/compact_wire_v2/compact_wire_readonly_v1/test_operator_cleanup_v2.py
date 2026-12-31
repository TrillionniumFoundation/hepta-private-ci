"""Six targeted full-main cleanup mocks; no actual runner/science calls."""
import argparse
from contextlib import ExitStack, redirect_stdout
import io
import json
import os
from pathlib import Path
import resource
from types import SimpleNamespace
import time
from unittest.mock import patch
import run_wire_operator_v2 as op
import wire_process_cleanup_v2 as cleanup

SCENARIOS = ('start_failure', 'normal_terminal', 'monitor_error_live',
             'monitor_error_already_exited', 'wall_timeout_kill_race', 'cleanup_unknown')
RESULT = {'schema': 'hepta.compact-wire.operator-cleanup-controls.v2', 'status': 'running',
          'cases': [], 'mock_main_calls': 0, 'mock_Popen_calls': 0,
          'actual_runner_processes_started': 0, 'actual_codec_calls': 0,
          'actual_private_JSON_reads': 0, 'actual_NPZ_reads': 0, 'model_forwards': 0,
          'candidate_constructions': 0, 'optimizer_calls': 0, 'physical_network_experiments': 0,
          'old_16_binding_cases_rerun': 0, 'old_codec_cases_rerun': 0, 'old_ledger_cases_rerun': 0}


class FakeProcess:
    def __init__(self):
        self.pid = 43210
        self.returncode = None


def run_case(root, scenario):
    row = {'scenario': scenario, 'scope': 'full operator main with mock owned child', 'passed': False}
    RESULT['cases'].append(row)
    started, cpu = time.perf_counter(), time.process_time()
    try:
        directory = root / scenario
        directory.mkdir()
        output = directory / 'output'
        files = {}
        for module in (op, cleanup):
            path = Path(module.__file__).resolve(); data = path.read_bytes()
            files[path.name] = {'path': str(path), 'bytes': len(data), 'sha256': op.digest(data)}
        for name in ('run_wire_instance.py', 'wire_bindings.py', 'wire_operations.py'):
            path = Path(op.__file__).with_name(name).resolve(); data = path.read_bytes()
            files[name] = {'path': str(path), 'bytes': len(data), 'sha256': op.digest(data)}
        frozen = {'schema': 'hepta.compact-wire.readonly-freeze.v1',
                  'qualification': {'passed': True}, 'files': files}
        freeze_path = directory / 'SYNTHETIC_FREEZE.json'
        data = json.dumps(frozen, sort_keys=True).encode() + b'\n'
        freeze_path.write_bytes(data)
        expected_sha = op.digest(data)
        fake = FakeProcess()
        kills, waits, reads = [], [], []
        usage = SimpleNamespace(ru_utime=0.2, ru_stime=0.05, ru_maxrss=1234)
        terminal0 = (fake.pid, 0, usage)
        terminal9 = (fake.pid, 9, usage)
        zero = (0, 0, None)
        steps = {
            'normal_terminal': [terminal0],
            'monitor_error_live': [OSError('synthetic monitor error'), zero, terminal9],
            'monitor_error_already_exited': [OSError('synthetic monitor error'), terminal0],
            'wall_timeout_kill_race': [zero, zero, terminal0],
            'cleanup_unknown': [zero]}[scenario] if scenario != 'start_failure' else []
        def fake_wait4(pid, flags):
            assert pid == fake.pid and flags == os.WNOHANG
            waits.append([pid, flags])
            answer = steps.pop(0) if steps else zero
            if isinstance(answer, BaseException):
                raise answer
            return answer
        def fake_killpg(pid, sig):
            assert pid == fake.pid and sig == 9
            kills.append([pid, sig])
            if scenario == 'wall_timeout_kill_race':
                raise ProcessLookupError('synthetic process group already disappeared')
            if scenario == 'cleanup_unknown':
                raise PermissionError('synthetic kill refused')
        def fake_popen(command, **kwargs):
            RESULT['mock_Popen_calls'] += 1
            assert kwargs['preexec_fn'] is op.restrictions and kwargs['start_new_session'] is True
            if scenario == 'start_failure':
                raise OSError('synthetic Popen failure')
            audit = Path(command[-1]); audit.mkdir()
            expected = {'context_parse': 1, 'legacy_message_restore': 5, 'binary_encode': 5,
                        'binary_decode_rebuild': 5, 'initial_state_restore': 1, 'ledger_apply': 12}
            public = {'status': 'passed', 'freeze_sha256': expected_sha, 'freeze_unchanged': True,
                      'bound_bytes_unchanged': True,
                      'api_counts': {k: {'attempted': n, 'completed': n} for k, n in expected.items()},
                      'private_JSON_parse_attempts': 4, 'private_JSON_parse_completions': 4,
                      'experiment_attempts': 1, 'experiment_completions': 1,
                      'comparisons': [{} for _ in range(13)], 'all_exact_comparisons_passed': True,
                      'synthetic_target_projection_only': True}
            (audit / 'WIRE_PUBLIC_RESULTS.json').write_text(json.dumps(public))
            return fake
        original_read = op.explicit_read
        def observed_read(path):
            reads.append(str(path))
            return original_read(path)
        now = [0.0]
        def clock():
            now[0] += 1.0
            return now[0]
        observed_before = SimpleNamespace(ru_utime=2.0, ru_stime=1.0, ru_maxrss=37)
        observed_after = SimpleNamespace(ru_utime=2.25, ru_stime=1.125, ru_maxrss=40)
        captured = io.StringIO()
        with ExitStack() as stack:
            stack.enter_context(patch.object(op.subprocess, 'Popen', fake_popen))
            stack.enter_context(patch.object(op.os, 'wait4', fake_wait4))
            stack.enter_context(patch.object(op.os, 'killpg', fake_killpg))
            stack.enter_context(patch.object(op, 'explicit_read', observed_read))
            stack.enter_context(patch.object(op.resource, 'getrusage', side_effect=[observed_before, observed_after]))
            stack.enter_context(patch.object(cleanup.time, 'sleep', lambda _: None))
            stack.enter_context(patch.object(cleanup.time, 'monotonic', clock))
            if scenario in ('wall_timeout_kill_race', 'cleanup_unknown'):
                stack.enter_context(patch.object(op, 'WALL_LIMIT', 0))
            stack.enter_context(redirect_stdout(captured))
            RESULT['mock_main_calls'] += 1
            code = op.main(['--freeze', str(freeze_path), '--freeze-sha256', expected_sha, '--out', str(output)])
        receipt = json.loads((output / 'WIRE_OPERATOR_RECEIPT.json').read_text())
        row.update(receipt=receipt, mock_kills=kills, mock_wait4_calls=waits,
                   explicit_read_paths=reads, stdout=captured.getvalue())
        assert receipt['sources_unchanged'] and receipt['freeze_unchanged']
        assert receipt['child_attempted']
        public_reads = [x for x in reads if x.endswith('WIRE_PUBLIC_RESULTS.json')]
        if scenario == 'normal_terminal':
            assert code == 0 and receipt['status'] == 'passed' and receipt['child_wait_completed_normally']
            assert receipt['child_terminal_received'] and receipt['cleanup_completed'] and not kills
            assert len(public_reads) == 1 and receipt['whole_child_tree_cpu_seconds'] == 0.25
            assert receipt['waited_process_peak_rss_kib'] == 1234
        else:
            assert code == 1 and receipt['status'] == 'failed' and not receipt['child_wait_completed_normally']
            assert not public_reads and 'public' not in receipt
            if scenario == 'start_failure':
                assert not receipt['child_started'] and not receipt['cleanup_attempted']
                assert not receipt['terminal_unknown'] and not kills and not waits
                assert receipt['complete_child_cost_available']
            elif scenario == 'cleanup_unknown':
                assert receipt['terminal_unknown'] and not receipt['child_terminal_received']
                assert not receipt['complete_child_cost_available'] and not receipt['cleanup_completed']
                assert receipt['whole_child_tree_cpu_seconds'] is None and receipt['waited_process_peak_rss_kib'] is None
                assert receipt['cleanup_kill_attempted'] == 1 and receipt['cleanup_kill_sent'] == 0
                assert 1 <= receipt['cleanup_wait4_attempted'] <= cleanup.MAX_CLEANUP_POLLS
                assert receipt['cleanup_reap_completed'] == 0
                assert receipt['observed_reaped_child_usage']['cpu_user_seconds'] == 0.25
                assert receipt['observed_reaped_child_usage']['cpu_system_seconds'] == 0.125
                assert receipt['observed_reaped_child_usage']['cumulative_reaped_child_peak_rss_kib'] == 40
            else:
                assert receipt['child_terminal_received'] and receipt['cleanup_completed']
                assert receipt['cleanup_reap_completed'] == 1
                assert not receipt['terminal_unknown'] and receipt['complete_child_cost_available']
                assert receipt['whole_child_tree_cpu_seconds'] == 0.25 and receipt['waited_process_peak_rss_kib'] == 1234
                if scenario == 'monitor_error_already_exited':
                    assert not kills and receipt['child_exit_code'] == 0
                else:
                    assert len(kills) == 1 and receipt['cleanup_kill_attempted'] == 1
                if scenario == 'wall_timeout_kill_race':
                    assert receipt['wall_timeout'] and receipt['cleanup_process_group_missing']
                    assert receipt['cleanup_kill_sent'] == 0 and receipt['child_exit_code'] == 0
                if scenario == 'monitor_error_live':
                    assert receipt['cleanup_kill_sent'] == 1 and receipt['child_exit_code'] == -9
                    assert receipt['hard_termination_confirmed']
        row['passed'] = True
    except BaseException as error:
        row.update(error_type=type(error).__name__, error=str(error))
    finally:
        row.update(wall_seconds=time.perf_counter() - started,
                   self_cpu_seconds=time.process_time() - cpu)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    os.umask(0o077)
    args.out.mkdir(mode=0o700, parents=False, exist_ok=False)
    started, cpu = time.perf_counter(), time.process_time()
    for scenario in SCENARIOS:
        run_case(args.out, scenario)
    RESULT['named_cases'] = len(RESULT['cases'])
    RESULT['named_passed'] = sum(x['passed'] for x in RESULT['cases'])
    RESULT['status'] = 'passed' if RESULT['named_cases'] == RESULT['named_passed'] == 6 else 'failed'
    RESULT['cost'] = {'wall_seconds': time.perf_counter() - started,
                      'self_cpu_seconds': time.process_time() - cpu,
                      'self_peak_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
    data = json.dumps(RESULT, sort_keys=True, indent=2).encode() + b'\n'
    with (args.out / 'CONTROLS.json').open('xb') as handle:
        handle.write(data)
    print(json.dumps({'status': RESULT['status'], 'passed': RESULT['named_passed'],
                      'cases': RESULT['named_cases'], 'bytes': len(data), 'sha256': op.digest(data)}))
    return 0 if RESULT['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
