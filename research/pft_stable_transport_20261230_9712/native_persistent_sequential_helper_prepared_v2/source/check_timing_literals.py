"""Fourteen literal-clock controls; no helper/ELF/model, pipe, sleep, or fsync."""
import argparse
import os
from pathlib import Path
import resource
import signal
import sys
import time
import traceback
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bench_contract import Rejected, canonical, need, pin
import sequential_owner as owner
import sequential_wire as wire


class Clock:
    def __init__(self):
        self.ns = 0
        self.ns_calls = 0
        self.jumps = {}

    def advance(self, ns):
        need(type(ns) is int and ns >= 0, 'CONTROL_CLOCK_STEP')
        self.ns += ns

    def monotonic(self):
        return self.ns / 1000000000

    def monotonic_ns(self):
        self.ns_calls += 1
        if self.ns_calls in self.jumps:
            self.ns = self.jumps[self.ns_calls]
        return self.ns


class MemorySink:
    """Literal cost, not a measurement of a real filesystem."""
    def __init__(self, clock):
        self.clock, self.raw = clock, bytearray()
        self.complete, self.syncs, self.sync_cost_ns = True, 0, 0

    def append(self, raw):
        need(type(raw) is bytes, 'CONTROL_SINK_BYTES')
        self.raw.extend(raw)

    def sync(self):
        self.syncs += 1
        self.clock.advance(self.sync_cost_ns)


class Selector:
    def __init__(self):
        self.registered, self.calls, self.events = {}, [], []

    def register(self, fd, mask, name):
        need(fd not in self.registered, 'CONTROL_DOUBLE_REGISTER')
        self.registered[fd] = name
        self.calls.append(['register', fd, mask, name])

    def unregister(self, fd):
        self.registered.pop(fd, None)
        self.calls.append(['unregister', fd])

    def select(self, seconds):
        self.calls.append(['select', seconds])
        result, self.events = self.events, []
        return result


class PipeCalls:
    """No real file descriptor is read or written."""
    def __init__(self, clock):
        self.clock = clock
        self.write_cost_ns = self.read_cost_ns = 0
        self.written, self.to_read = bytearray(), b''
        self.read_calls = self.write_calls = 0

    def write(self, fd, raw):
        need(fd == 10, 'CONTROL_WRITE_FD')
        self.write_calls += 1
        self.clock.advance(self.write_cost_ns)
        self.written.extend(raw)
        return len(raw)

    def read(self, fd, size):
        need(fd == 11 and size == 65536, 'CONTROL_READ_FD')
        self.read_calls += 1
        self.clock.advance(self.read_cost_ns)
        raw, self.to_read = self.to_read, b''
        return raw


def json_value(value):
    if type(value) is bytes:
        return {**pin(value), 'hex': value.hex()}
    if type(value) in (tuple, list):
        return [json_value(x) for x in value]
    if type(value) is dict:
        return {k: json_value(v) for k, v in value.items()}
    need(value is None or type(value) in (str, int, bool, float), 'CONTROL_RESULT_TYPE')
    return value


def state():
    clock, selector = Clock(), Selector()
    calls = PipeCalls(clock)
    channel = owner.PipeOwner.__new__(owner.PipeOwner)
    channel.process = SimpleNamespace(stdin=SimpleNamespace(fileno=lambda: 10))
    channel.io, channel.record = {}, {}
    channel.selector = selector
    channel.rx, channel.consumed, channel.eof = bytearray(), 0, set()
    channel.fds = {'stdout': 11, 'stderr': 12}
    channel.sinks = {name: MemorySink(clock) for name in ('stdin', 'stdout', 'stderr')}
    channel.stdin_closed, channel.capture_errors = False, []
    channel.read_counts = {'stdout': 0, 'stderr': 0}
    channel.last_send = channel.last_receive = None
    channel.observe_terminal = lambda: None
    return {'clock': clock, 'calls': calls, 'channel': channel,
            'api': [], 'assertions': 0, 'decode_cost_ns': 0}


def invoke(s, name, *args):
    record = {'method': name, 'status': 'entered',
              'started_ns': str(s['clock'].ns)}
    s['api'].append(record)
    try:
        result = getattr(s['channel'], name)(*args)
        record.update(status='returned', returned=json_value(result))
        return result
    except BaseException as error:
        record.update(status='raised', error=wire.err(error, name))
        raise
    finally:
        record['stopped_ns'] = str(s['clock'].ns)


def assert_case(s, condition, code):
    s['assertions'] += 1
    need(condition, 'CONTROL_ASSERT:' + code)


def buffered(s, raw):
    s['channel'].sinks['stdout'].append(raw)
    s['channel'].rx.extend(raw)


def run(report):
    message = wire.finish('a' * 64)
    frame = wire.encode_frame(message, 'finish')

    def case(name, operation, verify, expected_error=None):
        s = state()
        row = {'name': name, 'expected_error': expected_error, 'passed': False}
        report['records'].append(row)
        original_time, original_os = owner.time, owner.os
        original_decode = wire.decode_payload
        def decode(raw, kind):
            value = original_decode(raw, kind)
            s['clock'].advance(s['decode_cost_ns'])
            return value
        try:
            owner.time, owner.os = s['clock'], s['calls']
            wire.decode_payload = decode
            try:
                row['returned'] = json_value(operation(s))
                assert_case(s, expected_error is None, 'EXPECTED_REFUSAL_MISSING')
            except Rejected as error:
                row['error'] = wire.err(error, name)
                assert_case(s, expected_error is not None and str(error) == expected_error,
                            'REFUSAL_IDENTITY')
            verify(s)
            row['passed'] = True
        finally:
            owner.time, owner.os = original_time, original_os
            wire.decode_payload = original_decode
            p = s['channel']
            row['evidence'] = {'clock_ns': str(s['clock'].ns),
                'assertions': s['assertions'], 'api': s['api'], 'io': dict(p.io),
                'pipe_write_calls': s['calls'].write_calls,
                'pipe_read_calls': s['calls'].read_calls,
                'pipe_bytes_written': json_value(bytes(s['calls'].written)),
                'raw': {k: json_value(bytes(v.raw)) for k, v in p.sinks.items()},
                'sync_counts': {k: v.syncs for k, v in p.sinks.items()},
                'selector_calls': p.selector.calls, 'rx_bytes': len(p.rx),
                'stdout_consumed': p.consumed, 'last_send': p.last_send,
                'last_receive': p.last_receive}

    def old_order(s):
        deadline = s['clock'].monotonic() + 1
        s['channel'].sinks['stdin'].sync_cost_ns = 1250000000
        raw = invoke(s, 'prepare_frame', message, 'finish', 115)
        return invoke(s, 'send_prepared', raw, deadline)
    def old_verify(s):
        assert_case(s, s['clock'].ns == 1250000000, 'OLD_PREPARATION_COST')
        assert_case(s, s['calls'].write_calls == 0, 'OLD_NO_PIPE_WRITE')
        assert_case(s, bytes(s['channel'].sinks['stdin'].raw) == frame, 'OLD_INTENTION_RETAINED')
    case('01_old_timer_order_reproduces_no_send', old_order, old_verify, 'SEND_DEADLINE')

    def split_order(s):
        s['channel'].sinks['stdin'].sync_cost_ns = 1250000000
        raw = invoke(s, 'prepare_frame', message, 'finish', 115)
        started = s['clock'].ns
        deadline = s['clock'].monotonic() + 1
        s['calls'].write_cost_ns = 100000000
        # An old observation must not be attributed to a new send.
        s['channel'].last_receive = {'stale': True}
        invoke(s, 'send_prepared', raw, deadline)
        assert_case(s, s['channel'].last_receive is None, 'STALE_RECEIVE_CLEARED')
        s['clock'].advance(100000000)
        buffered(s, frame)
        value, _ = invoke(s, 'receive', 'finish', deadline)
        return {'decoded_equal': value == message, 'preparation_ns': str(started),
                'transport_ns': str(s['clock'].ns - started)}
    def split_verify(s):
        assert_case(s, s['clock'].ns == 1450000000, 'SPLIT_ALL_COST_VISIBLE')
        assert_case(s, s['channel'].io.get('stdin_frames_sent') == 1 and
                    s['channel'].io.get('stdin_frames_sent_in_time') == 1, 'SPLIT_SEND_COUNTS')
        assert_case(s, s['channel'].last_receive['returned_within_deadline'] is True,
                    'SPLIT_RETURN_IN_TIME')
    case('02_new_window_starts_after_durable_preparation', split_order, split_verify)

    def prep_already_late(s):
        s['clock'].ns = 115000000000
        return invoke(s, 'prepare_frame', message, 'finish', 115)
    def no_intention(s):
        assert_case(s, not s['channel'].sinks['stdin'].raw and s['calls'].write_calls == 0,
                    'GLOBAL_START_NO_WRITE')
    case('03_preparation_global_start_gate', prep_already_late, no_intention,
         'PREPARE_FRAME_DEADLINE')

    def prep_sync_late(s):
        s['channel'].sinks['stdin'].sync_cost_ns = 115000000000
        return invoke(s, 'prepare_frame', message, 'finish', 115)
    def prepared_not_sent(s):
        assert_case(s, s['channel'].sinks['stdin'].syncs == 1 and
                    bytes(s['channel'].sinks['stdin'].raw) == frame, 'LATE_PREP_RETAINED')
        assert_case(s, s['calls'].write_calls == 0, 'LATE_PREP_NOT_SENT')
    case('04_preparation_global_after_sync_gate', prep_sync_late, prepared_not_sent,
         'PREPARE_FRAME_DEADLINE_AFTER_SYNC')

    def write_late(s):
        raw = invoke(s, 'prepare_frame', message, 'finish', 115)
        s['calls'].write_cost_ns = 1000000000
        return invoke(s, 'send_prepared', raw, 1)
    def full_but_late(s):
        p = s['channel']
        assert_case(s, bytes(s['calls'].written) == frame and p.last_send['frame_fully_written'],
                    'LATE_FULL_WRITE_FACT')
        assert_case(s, p.io.get('stdin_frames_sent') == 1 and
                    p.io.get('stdin_frames_sent_in_time', 0) == 0 and
                    p.last_send['completed_within_deadline'] is False, 'LATE_NOT_IN_TIME')
    case('05_full_pipe_write_can_still_be_late', write_late, full_but_late,
         'SEND_DEADLINE_AFTER_WRITE')

    def buffered_late(s):
        buffered(s, frame)
        s['clock'].ns = 1000000000
        return invoke(s, 'receive', 'finish', 1)
    def not_decoded(s):
        assert_case(s, s['channel'].io.get('stdout_frames_decoded', 0) == 0 and
                    len(s['channel'].rx) == len(frame), 'BUFFERED_START_REJECTS')
    case('06_already_buffered_late_frame', buffered_late, not_decoded, 'RECEIVE_DEADLINE')

    def decode_late(s):
        buffered(s, frame)
        s['decode_cost_ns'] = 1000000000
        return invoke(s, 'receive', 'finish', 1)
    def decoded_not_returned(s):
        p = s['channel']
        assert_case(s, p.io.get('stdout_frames_decoded') == 1 and
                    p.consumed == 0 and len(p.rx) == len(frame), 'DECODE_LATE_BYTES_RETAINED')
        assert_case(s, p.last_receive['returned_within_deadline'] is False,
                    'DECODE_LATE_NOT_RETURNED')
    case('07_postdecode_deadline_gate', decode_late, decoded_not_returned,
         'RECEIVE_DEADLINE_AFTER_DECODE')

    def return_late(s):
        buffered(s, frame)
        s['clock'].jumps[3] = 1000000000
        return invoke(s, 'receive', 'finish', 1)
    def late_return_raw(s):
        p = s['channel']
        assert_case(s, p.consumed == len(frame) and not p.rx and
                    bytes(p.sinks['stdout'].raw) == frame, 'LATE_RETURN_RAW_RETAINED')
        assert_case(s, p.last_receive['return_monotonic_ns'] == '1000000000' and
                    p.last_receive['returned_within_deadline'] is False, 'LATE_RETURN_REJECTED')
    case('08_postdecode_metadata_return_gate', return_late, late_return_raw,
         'RECEIVE_RETURN_DEADLINE')

    def read_late(s):
        s['calls'].to_read = frame
        s['calls'].read_cost_ns = 1000000000
        s['channel'].selector.events = [(SimpleNamespace(data='stdout', fd=11), 1)]
        return invoke(s, 'pump', 1)
    def read_late_verify(s):
        p = s['channel']
        assert_case(s, s['calls'].read_calls == 1 and bytes(p.sinks['stdout'].raw) == frame and
                    bytes(p.rx) == frame, 'LATE_READ_CAPTURED')
        assert_case(s, p.io.get('stdout_frames_decoded', 0) == 0, 'LATE_READ_NOT_DECODED')
    case('09_late_read_observation_rejects_after_capture', read_late, read_late_verify,
         'PIPE_DEADLINE_AFTER_OBSERVATION')

    def partial_eof(s):
        buffered(s, frame[:7])
        s['channel'].eof.add('stdout')
        return invoke(s, 'receive', 'finish', 1)
    def partial_verify(s):
        assert_case(s, s['channel'].consumed == 0 and
                    bytes(s['channel'].sinks['stdout'].raw) == frame[:7], 'PARTIAL_RAW_RETAINED')
    case('10_partial_frame_eof', partial_eof, partial_verify, 'OUTPUT_EOF_BEFORE_FRAME')

    def retention_slow(s):
        buffered(s, frame)
        value, _ = invoke(s, 'receive', 'finish', 1)
        assert_case(s, s['channel'].sinks['stdout'].syncs == 0, 'NO_FSYNC_IN_RECEIVE')
        s['channel'].sinks['stdout'].sync_cost_ns = 1250000000
        invoke(s, 'durable_stdout', 115)
        return {'decoded_equal': value == message, 'retention_ns': str(s['clock'].ns)}
    def retention_verify(s):
        assert_case(s, s['clock'].ns == 1250000000 and
                    s['channel'].sinks['stdout'].syncs == 1, 'RETENTION_CHARGED_GLOBALLY')
    case('11_stdout_durability_outside_transport_inside_global', retention_slow, retention_verify)

    def retention_late(s):
        buffered(s, frame)
        invoke(s, 'receive', 'finish', 1)
        s['channel'].sinks['stdout'].sync_cost_ns = 115000000000
        return invoke(s, 'durable_stdout', 115)
    def retention_late_verify(s):
        assert_case(s, s['clock'].ns == 115000000000 and
                    s['channel'].sinks['stdout'].syncs == 1, 'LATE_RETENTION_OBSERVED')
    case('12_stdout_durability_global_deadline', retention_late, retention_late_verify,
         'STDOUT_DURABILITY_DEADLINE_AFTER_SYNC')

    def finish_order(s):
        s['channel'].record['primary_terminal_received'] = True
        s['channel'].eof = {'stdout', 'stderr'}
        invoke(s, 'await_exit', 5)
        terminal_ns = s['clock'].ns
        s['channel'].sinks['stdout'].sync_cost_ns = 6000000000
        invoke(s, 'durable_stdout', 115)
        return {'terminal_observed_ns': str(terminal_ns),
                'retention_finished_ns': str(s['clock'].ns)}
    def finish_verify(s):
        assert_case(s, [x['method'] for x in s['api']] == ['await_exit', 'durable_stdout'],
                    'TERMINAL_BEFORE_DURABILITY')
        assert_case(s, s['clock'].ns == 6000000000, 'FINISH_COST_VISIBLE')
    case('13_finish_terminal_before_record_durability', finish_order, finish_verify)

    def finish_late(s):
        s['channel'].record['primary_terminal_received'] = True
        s['channel'].eof = {'stdout', 'stderr'}
        s['clock'].ns = 5000000000
        return invoke(s, 'await_exit', 5)
    def finish_late_verify(s):
        assert_case(s, s['channel'].sinks['stdout'].syncs == 0, 'LATE_TERMINAL_NO_ACCEPTANCE')
    case('14_terminal_observed_at_deadline_rejects', finish_late, finish_late_verify,
         'LATE_TERMINAL')

    need(len(report['records']) == 14 and all(x['passed'] for x in report['records']),
         'TIMING_CONTROL_COUNT')
    report['status'] = 'completed'
    report['expected'] = {'groups': 14, 'returns': 3, 'refusals': 11}
    return report


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', required=True)
    args = parser.parse_args()
    output = Path(args.output)
    need(output.is_absolute() and output.parent.resolve(strict=True) == output.parent,
         'CONTROL_OUTPUT_PATH')
    resource.setrlimit(resource.RLIMIT_AS, (128 << 20,) * 2)
    resource.setrlimit(resource.RLIMIT_CPU, (3, 5))
    resource.setrlimit(resource.RLIMIT_FSIZE, (65536,) * 2)
    resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
    def alarm(_sig, _frame):
        raise Rejected('CONTROL_WALL_LIMIT')
    signal.signal(signal.SIGALRM, alarm)
    signal.setitimer(signal.ITIMER_REAL, 5)
    started_ns, started_cpu_ns = time.monotonic_ns(), time.process_time_ns()
    report = {'schema': 'pft.native-sequential-timing-controls.v2', 'status': 'running',
        'records': [], 'new_helper_children': 0, 'new_native_calls': 0, 'new_model_calls': 0,
        'new_OS_pipe_calls': 0, 'new_wait4_calls': 0, 'new_sleep_calls': 0,
        'actual_cases_loaded': 0, 'source_closure_imports': 0,
        'scope': 'Literal in-memory clock/sink/pipe facade; not a live IPC or fsync measurement.'}
    code = 1
    try:
        run(report)
        code = 0
    except BaseException as error:
        tb = traceback.format_exc()
        report.update(status='failed', error=wire.err(error, 'timing_controls'),
                      traceback=tb[:8192], traceback_truncated=len(tb) > 8192)
    report['groups_entered'] = len(report['records'])
    report['groups_passed'] = sum(x['passed'] for x in report['records'])
    report['returns_observed'] = sum('returned' in x for x in report['records'])
    report['refusals_observed'] = sum('error' in x for x in report['records'])
    report['method_entries'] = sum(len(x.get('evidence', {}).get('api', []))
                                   for x in report['records'])
    report['assertions'] = sum(x.get('evidence', {}).get('assertions', 0)
                               for x in report['records'])
    report['observed_cost'] = {'wall_ns': str(time.monotonic_ns() - started_ns),
        'self_cpu_ns': str(time.process_time_ns() - started_cpu_ns),
        'scope': 'Control body snapshot; excludes startup imports and final output write/fsync/stdout.'}
    raw = canonical(report) + b'\n'
    need(len(raw) <= 65536, 'CONTROL_OUTPUT_CAP')
    wire.create_bytes(output, raw, 65536, {})
    sys.stdout.buffer.write(raw)
    sys.stdout.buffer.flush()
    signal.setitimer(signal.ITIMER_REAL, 0)
    return code


if __name__ == '__main__':
    raise SystemExit(main())
