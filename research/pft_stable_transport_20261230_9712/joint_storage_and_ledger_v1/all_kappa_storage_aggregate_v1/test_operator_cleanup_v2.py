"""Targeted full-main mocks for V2 cleanup; no child process/model/core execution."""
import contextlib
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import time
from unittest import mock
import aggregate_operator_v2 as op

ROOT = Path(__file__).resolve().parent
CASES = []
WORK = {'cases_attempted': 0, 'cases_completed': 0, 'cases_passed': 0, 'cases_failed': 0,
        'mock_main_calls': 0, 'mock_Popen_calls': 0, 'actual_child_processes_started': 0,
        'actual_core_calls': 0, 'NPZ_reads': 0, 'model_forwards': 0, 'candidate_constructions': 0}


class FakeProcess:
    def __init__(self, scenario, output):
        self.scenario = scenario
        self.output = output
        self.pid = 43210
        self.returncode = 0 if scenario == 'already_exited' else None
        self.poll_calls = 0
        self.wait_calls = []
        self.communicate_calls = 0

    def communicate(self, payload, timeout):
        self.communicate_calls += 1
        assert isinstance(payload, bytes) and timeout == 40
        if self.scenario == 'normal_completed':
            self.returncode = 0
            (self.output / 'AGGREGATE_RESULTS.public.json').write_text(json.dumps({
                'status': 'bounded_all_feasible_kappa_storage_family', 'work': {'mock_only': True, 'actual_core_calls': 0}}))
            return None, None
        if self.scenario == 'timeout_kill_race':
            raise subprocess.TimeoutExpired(['synthetic-child'], timeout)
        raise OSError('synthetic communication failure')

    def poll(self):
        self.poll_calls += 1
        return self.returncode

    def wait(self, timeout):
        self.wait_calls.append(timeout)
        if self.scenario == 'cleanup_unknown':
            raise subprocess.TimeoutExpired(['synthetic-child'], timeout)
        self.returncode = 0 if self.scenario in ['already_exited', 'normal_completed', 'timeout_kill_race'] else -9
        return self.returncode


def run_case(directory, scenario):
    WORK['cases_attempted'] += 1
    result = {'scenario': scenario, 'mock_only': True}
    try:
        runner_path = ROOT / 'aggregate_runner.py'; runner = runner_path.read_bytes()
        case_dir = directory / scenario; case_dir.mkdir()
        output = case_dir / 'output'
        protocol = {'request_id': 'synthetic-cleanup-' + scenario, 'profile': op.PROFILE,
                    'sources': {'runner': {'path': str(runner_path), 'bytes': len(runner), 'sha256': hashlib.sha256(runner).hexdigest()}}}
        protocol_raw = (json.dumps(protocol, sort_keys=True) + '\n').encode()
        protocol_path = case_dir / 'protocol.json'; protocol_path.write_bytes(protocol_raw)
        request = {'request_id': protocol['request_id'], 'protocol_path': str(protocol_path),
                   'protocol_bytes': len(protocol_raw), 'protocol_sha256': hashlib.sha256(protocol_raw).hexdigest(),
                   'output_directory': str(output)}
        stdin = io.TextIOWrapper(io.BytesIO(json.dumps(request).encode()), encoding='utf-8')
        fake = None if scenario == 'start_failure' else FakeProcess(scenario, output)
        kills = []
        def popen(*args, **kwargs):
            WORK['mock_Popen_calls'] += 1
            assert kwargs['preexec_fn'] is op.constrain
            if scenario == 'start_failure': raise OSError('synthetic Popen failure')
            return fake
        def killpg(pid, sig):
            kills.append([pid, sig])
            assert pid == 43210 and sig == 9
            if scenario == 'timeout_kill_race': raise ProcessLookupError('synthetic group already exited')
            if scenario == 'cleanup_unknown': raise PermissionError('synthetic kill refused')
        captured = io.StringIO()
        with mock.patch.object(op.subprocess, 'Popen', popen), mock.patch.object(op.os, 'killpg', killpg), mock.patch.object(op.sys, 'stdin', stdin), contextlib.redirect_stdout(captured):
            WORK['mock_main_calls'] += 1
            code = op.main()
        receipt = json.loads((output / 'OPERATOR_RECEIPT.private.json').read_text())
        result.update(operator_receipt=receipt, fake_kill_calls=kills,
                      fake_poll_calls=0 if fake is None else fake.poll_calls,
                      fake_wait_timeouts=[] if fake is None else fake.wait_calls,
                      captured_stdout=captured.getvalue())
        assert receipt['subprocess_attempted'] == 1
        if scenario == 'start_failure':
            assert code == 1 and receipt['subprocess_started'] == 0 and receipt['subprocess_completed'] == 0
            assert receipt['cleanup_attempted'] is False and receipt['terminal_unknown'] is False and not kills
        elif scenario == 'cleanup_unknown':
            assert code == 1 and receipt['status'] == 'failed' and receipt['subprocess_completed'] == 0
            assert receipt['cleanup_attempted'] is True and receipt['cleanup_completed'] is False
            assert receipt['terminal_unknown'] is True and receipt['child_terminal_confirmed'] is False
            assert receipt['cleanup_kill_attempted'] == 1 and receipt['cleanup_kill_sent'] == 0
            assert receipt['cleanup_wait_attempted'] == 1 and receipt['cleanup_wait_completed'] == 0
            assert receipt['whole_child_cost']['complete_child_cost_available'] is False
            assert all(receipt['whole_child_cost'][k] is None for k in ['cpu_user_seconds', 'cpu_system_seconds', 'peak_rss_kib'])
        else:
            assert receipt['subprocess_started'] == 1 and receipt['child_terminal_confirmed'] is True
            assert receipt['cleanup_completed'] is True and receipt['terminal_unknown'] is False
            assert fake.wait_calls == [5] and receipt['cleanup_wait_completed'] == 1
            assert receipt['whole_child_cost']['complete_child_cost_available'] is True
            if scenario in ['already_exited', 'normal_completed']:
                assert not kills and receipt['cleanup_kill_attempted'] == 0
            else:
                assert len(kills) == 1 and receipt['cleanup_kill_attempted'] == 1
            if scenario == 'timeout_kill_race':
                assert receipt['wall_timeout_observed'] is True and receipt['cleanup_process_group_missing'] is True
                assert receipt['cleanup_kill_sent'] == 0 and receipt['cleanup_exit_code'] == 0
            if scenario == 'normal_completed':
                assert code == 0 and receipt['status'] == 'completed' and receipt['subprocess_completed'] == 1
            else:
                assert code == 1 and receipt['status'] == 'failed' and receipt['subprocess_completed'] == 0
            if scenario == 'live_communication_error':
                assert receipt['cleanup_kill_sent'] == 1 and receipt['cleanup_exit_code'] == -9
                assert receipt['hard_termination_confirmed'] is True
        result['status'] = 'passed'; WORK['cases_passed'] += 1
    except BaseException as error:
        result.update(status='failed', error_type=type(error).__name__, error=str(error)); WORK['cases_failed'] += 1
    CASES.append(result); WORK['cases_completed'] += 1


def main():
    start = time.monotonic()
    with tempfile.TemporaryDirectory(prefix='cleanup-mock-', dir=str(ROOT)) as directory:
        for scenario in ['start_failure', 'live_communication_error', 'already_exited',
                         'timeout_kill_race', 'cleanup_unknown', 'normal_completed']:
            run_case(Path(directory), scenario)
    result = {'schema': 'hepta.all-kappa-storage.operator-v2-cleanup-controls.v1',
        'status': 'passed' if WORK['cases_failed'] == 0 else 'failed', 'work': WORK,
        'cases': CASES, 'inner_wall_seconds': time.monotonic() - start,
        'scope': 'full operator main with mocked Popen/process/killpg; no actual child or core calls',
        'old_23_binding_controls_rerun': False, 'old_22_mathematical_controls_rerun': False}
    print(json.dumps(result, sort_keys=True, indent=2))
    return 0 if result['status'] == 'passed' else 1


if __name__ == '__main__':
    raise SystemExit(main())
