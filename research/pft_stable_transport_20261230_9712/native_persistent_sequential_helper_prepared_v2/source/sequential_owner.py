"""One real Linux child and delayed acceptance. No automatic restart or replay."""
import argparse
import hashlib
import os
from pathlib import Path
import resource
import selectors
import signal
import stat
import struct
import subprocess
import sys
import time
import traceback

sys.path.insert(0, str(Path(__file__).resolve().parent))
import owned_children as owned
from bench_contract import (BODY_PIN, CAPSULE_PIN, CLOSURE_PIN, ELF_PIN,
    RUNTIME_PROFILE_ID, Closure, Rejected, canonical, load_inputs, need, parse,
    pin, read_exact, runtime_gate)
import sequential_wire as wire


def error_record(error, phase):
    out = wire.err(error, phase)
    text = traceback.format_exc()
    out.update(traceback=text[:16384], traceback_truncated=len(text) > 16384)
    return out


def stat_identity(path):
    st = path.lstat()
    need(stat.S_ISREG(st.st_mode) and st.st_uid == os.geteuid() and
         stat.S_IMODE(st.st_mode) == 0o600 and st.st_nlink == 1, 'SNAPSHOT_IDENTITY')
    return [st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns, st.st_ctime_ns]


class PipeOwner:
    """Bounded raw capture and one frame in flight; never Popen.wait/poll/communicate."""
    def __init__(self, process, output, io, process_record):
        self.process, self.io, self.record = process, io, process_record
        self.selector = selectors.DefaultSelector()
        self.rx, self.consumed, self.eof = bytearray(), 0, set()
        self.fds = {'stdout': process.stdout.fileno(), 'stderr': process.stderr.fileno()}
        self.sinks = {}
        self.stdin_closed = False
        self.capture_errors = []
        self.read_counts = {'stdout': 0, 'stderr': 0}
        self.last_send = None
        self.last_receive = None
        try:
            for name, cap in (('stdin', 1 << 20), ('stdout', wire.LIMITS['stdout_bytes']),
                              ('stderr', wire.LIMITS['stderr_bytes'])):
                self.sinks[name] = wire.Sink(output / ('helper.' + name + '.raw'), cap, io)
            for name, fd in self.fds.items():
                os.set_blocking(fd, False)
                self.selector.register(fd, selectors.EVENT_READ, name)
            os.set_blocking(process.stdin.fileno(), False)
        except BaseException:
            self.selector.close()
            for sink in self.sinks.values():
                sink.close()
            raise

    def observe_terminal(self):
        if not self.record.get('primary_terminal_received'):
            waited = os.wait4(self.process.pid, os.WNOHANG)
            if waited[0]:
                owned.retain_wait(self.record, waited, 'stream_observation')
                self.record['terminal_observed_monotonic_ns'] = time.monotonic_ns()
                self.process.returncode = self.record['primary_exit_code']

    def pump(self, deadline, *, tolerate_capture_error=False):
        need(time.monotonic() < deadline, 'PIPE_DEADLINE')
        self.observe_terminal()
        events = self.selector.select(min(0.02, max(0, deadline - time.monotonic())))
        for key, _mask in events:
            name = key.data
            if name == 'stdin':
                continue
            self.io['pipe_read_attempted'] = self.io.get('pipe_read_attempted', 0) + 1
            try:
                raw = os.read(key.fd, 65536)
            except BlockingIOError:
                self.io['pipe_read_would_block'] = self.io.get('pipe_read_would_block', 0) + 1
                continue
            self.io['pipe_read_returned'] = self.io.get('pipe_read_returned', 0) + 1
            self.io['pipe_read_bytes_returned'] = self.io.get('pipe_read_bytes_returned', 0) + len(raw)
            if not raw:
                self.eof.add(name)
                self.selector.unregister(key.fd)
                continue
            self.read_counts[name] += len(raw)
            sink = self.sinks[name]
            if not sink.complete:
                self.io['uncaptured_pipe_bytes_observed'] = self.io.get('uncaptured_pipe_bytes_observed', 0) + len(raw)
                if not tolerate_capture_error:
                    raise Rejected('RAW_CAPTURE_ALREADY_INCOMPLETE')
                continue
            try:
                # Retain original stdout/stderr bytes before interpreting any frame.
                sink.append(raw)
            except BaseException as error:
                sink.complete = False
                self.capture_errors.append(error_record(error, 'capture_' + name))
                if not tolerate_capture_error:
                    raise
                continue
            if name == 'stdout':
                self.rx.extend(raw)
                need(len(self.rx) <= wire.LIMITS['stdout_bytes'], 'RX_BUFFER_CAP')
        self.observe_terminal()
        need(time.monotonic() < deadline, 'PIPE_DEADLINE_AFTER_OBSERVATION')

    def prepare_frame(self, value, kind, global_deadline):
        """Persist the complete intention before starting a local pipe window."""
        need(time.monotonic() < global_deadline, 'PREPARE_FRAME_DEADLINE')
        need(not self.stdin_closed and not self.record.get('primary_terminal_received'),
             'SEND_AFTER_TERMINAL')
        raw = wire.encode_frame(value, kind)
        sink = self.sinks['stdin']
        sink.append(raw)
        sink.sync()
        self.io['stdin_frames_prepared'] = self.io.get('stdin_frames_prepared', 0) + 1
        need(time.monotonic() < global_deadline, 'PREPARE_FRAME_DEADLINE_AFTER_SYNC')
        return raw

    def send_prepared(self, raw, deadline):
        """One send, no encoding or fsync; full-write and in-time counts differ."""
        need(type(raw) is bytes and len(raw) > 4, 'PREPARED_FRAME_BYTES')
        self.last_receive = None
        self.last_send = {'frame': pin(raw), 'pipe_bytes_returned': 0,
            'frame_fully_written': False, 'first_write_attempted_monotonic_ns': None,
            'completed_monotonic_ns': None, 'completed_within_deadline': False}
        need(time.monotonic() < deadline, 'SEND_DEADLINE')
        need(not self.stdin_closed and not self.record.get('primary_terminal_received'),
             'SEND_AFTER_TERMINAL')
        fd = self.process.stdin.fileno()
        self.selector.register(fd, selectors.EVENT_WRITE, 'stdin')
        offset = 0
        try:
            while offset < len(raw):
                need(time.monotonic() < deadline, 'SEND_DEADLINE')
                if self.last_send['first_write_attempted_monotonic_ns'] is None:
                    self.last_send['first_write_attempted_monotonic_ns'] = str(time.monotonic_ns())
                self.io['pipe_write_attempted'] = self.io.get('pipe_write_attempted', 0) + 1
                try:
                    n = os.write(fd, raw[offset:])
                except BlockingIOError:
                    self.io['pipe_write_would_block'] = self.io.get('pipe_write_would_block', 0) + 1
                    self.pump(deadline)
                    continue
                self.io['pipe_write_returned'] = self.io.get('pipe_write_returned', 0) + 1
                self.io['pipe_write_bytes_returned'] = self.io.get('pipe_write_bytes_returned', 0) + n
                need(n > 0, 'PIPE_WRITE_NO_PROGRESS')
                offset += n
                self.last_send['pipe_bytes_returned'] = offset
                if offset == len(raw):
                    self.last_send['frame_fully_written'] = True
                    self.last_send['completed_monotonic_ns'] = str(time.monotonic_ns())
                    self.io['stdin_frames_sent'] = self.io.get('stdin_frames_sent', 0) + 1
                need(time.monotonic() < deadline, 'SEND_DEADLINE_AFTER_WRITE')
            self.last_send['completed_within_deadline'] = True
            self.io['stdin_frames_sent_in_time'] = self.io.get('stdin_frames_sent_in_time', 0) + 1
        finally:
            self.selector.unregister(fd)
        return self.last_send['frame']

    def receive(self, kind, deadline):
        """Return only an in-time decoded frame; durability is a separate phase."""
        self.last_receive = None
        while True:
            need(time.monotonic() < deadline, 'RECEIVE_DEADLINE')
            if len(self.rx) >= 4:
                n = struct.unpack('<I', self.rx[:4])[0]
                need(0 < n <= wire.CAPS[kind], 'REPLY_FRAME_CAP')
                if len(self.rx) >= 4 + n:
                    observed_ns = time.monotonic_ns()
                    raw = bytes(self.rx[:4 + n])
                    frame = {'offset': self.consumed, 'bytes': len(raw),
                        'sha256': hashlib.sha256(raw).hexdigest(),
                        'complete_frame_observed_monotonic_ns': str(observed_ns)}
                    self.last_receive = {'frame': frame, 'decoded_monotonic_ns': None,
                        'return_monotonic_ns': None, 'returned_within_deadline': False}
                    value = wire.decode_payload(raw[4:], kind)
                    decoded_ns = time.monotonic_ns()
                    self.io['stdout_frames_decoded'] = self.io.get('stdout_frames_decoded', 0) + 1
                    self.last_receive['decoded_monotonic_ns'] = str(decoded_ns)
                    need(time.monotonic() < deadline, 'RECEIVE_DEADLINE_AFTER_DECODE')
                    del self.rx[:4 + n]
                    self.consumed += len(raw)
                    frame['decoded_monotonic_ns'] = str(decoded_ns)
                    returned_ns = time.monotonic_ns()
                    frame['return_monotonic_ns'] = str(returned_ns)
                    self.last_receive['return_monotonic_ns'] = str(returned_ns)
                    need(returned_ns / 1000000000 < deadline, 'RECEIVE_RETURN_DEADLINE')
                    self.last_receive['returned_within_deadline'] = True
                    return value, frame
            need('stdout' not in self.eof, 'OUTPUT_EOF_BEFORE_FRAME')
            self.pump(deadline)

    def durable_stdout(self, global_deadline):
        need(time.monotonic() < global_deadline, 'STDOUT_DURABILITY_DEADLINE')
        self.sinks['stdout'].sync()
        need(time.monotonic() < global_deadline, 'STDOUT_DURABILITY_DEADLINE_AFTER_SYNC')

    def close_stdin(self):
        if not self.stdin_closed:
            self.stdin_closed = True
            self.process.stdin.close()

    def await_exit(self, deadline):
        while not (self.record.get('primary_terminal_received') and
                   self.eof == {'stdout', 'stderr'}):
            self.pump(deadline)
        need(time.monotonic() < deadline, 'LATE_TERMINAL')
        need(not self.rx, 'TRAILING_HELPER_OUTPUT')

    def finish_capture(self, deadline):
        """After owned cleanup only: drain remaining pipe bytes without reexecution."""
        while self.eof != {'stdout', 'stderr'} and time.monotonic() < deadline:
            self.pump(deadline, tolerate_capture_error=True)
        need(self.eof == {'stdout', 'stderr'}, 'PIPE_EOF_NOT_OBSERVED')
        for sink in self.sinks.values():
            sink.sync()

    def close(self):
        errors = []
        for close in (self.close_stdin, self.selector.close, self.process.stdout.close,
                      self.process.stderr.close, *(s.close for s in self.sinks.values())):
            try:
                close()
            except BaseException as error:
                errors.append(type(error).__name__)
        need(not errors, 'TRANSPORT_CLOSE_FAILED:' + ','.join(errors))


def admission_gate(admission, source, upstream, output):
    keys = {'schema', 'authorized', 'namespace', 'source_root', 'upstream_root',
        'output_path', 'source_freeze', 'input_capsule', 'elf', 'body', 'closure',
        'limits', 'runtime_profile_id', 'max_helper_children', 'max_native_calls',
        'retry_allowed', 'adoption', 'model_calls', 'vm_calls', 'builds'}
    wire.exact_keys(admission, keys, 'ADMISSION_FIELDS')
    need(admission['schema'] == 'pft.native-sequential-root-admission.v1' and
         admission['authorized'] is True and admission['namespace'] == wire.NAMESPACE and
         admission['source_root'] == str(source) and admission['upstream_root'] == str(upstream) and
         admission['output_path'] == str(output), 'ADMISSION_IDENTITY')
    for key, expected in (('input_capsule', CAPSULE_PIN), ('elf', ELF_PIN),
                          ('body', BODY_PIN), ('closure', CLOSURE_PIN)):
        need(admission[key] == expected, 'ADMISSION_INPUT_BINDING')
    wire.validate_pin(admission['source_freeze'])
    need(admission['limits'] == wire.LIMITS and
         all(type(v) is int for v in admission['limits'].values()) and
         admission['runtime_profile_id'] == RUNTIME_PROFILE_ID and
         admission['retry_allowed'] is False and admission['adoption'] is False,
         'ADMISSION_POLICY')
    for k, v in (('max_helper_children', 1), ('max_native_calls', 88),
                  ('model_calls', 0), ('vm_calls', 0), ('builds', 0)):
        wire.exact_int(admission[k], v, v, 'ADMISSION_EXACT_COUNT')


def inventory(root, io):
    record = {'complete': False, 'files': [], 'bytes': 0,
              'scope': 'All current output files before final OWNER_RESULT.json serialization.'}
    try:
        for directory, dirs, files in os.walk(root, followlinks=False):
            dirs.sort()
            files.sort()
            wire.checked_directory(directory)
            for name in dirs:
                wire.checked_directory(Path(directory) / name)
            for name in files:
                path = Path(directory) / name
                st = path.lstat()
                need(stat.S_ISREG(st.st_mode) and not path.is_symlink() and
                     st.st_uid == os.geteuid() and not st.st_mode & 0o022 and
                     st.st_size <= wire.LIMITS['file_bytes'] and
                     len(record['files']) < wire.LIMITS['files'] - 1, 'INVENTORY_FILE')
                fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW)
                h, size = hashlib.sha256(), 0
                try:
                    before = os.fstat(fd)
                    need((before.st_dev, before.st_ino) == (st.st_dev, st.st_ino), 'INVENTORY_REPLACED')
                    while size <= st.st_size:
                        raw = os.read(fd, min(65536, st.st_size + 1 - size))
                        io['inventory_read_bytes_returned'] = io.get('inventory_read_bytes_returned', 0) + len(raw)
                        if not raw:
                            break
                        size += len(raw)
                        h.update(raw)
                    after = os.fstat(fd)
                    need(size == st.st_size and
                         (before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns, before.st_ctime_ns) ==
                         (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns, after.st_ctime_ns),
                         'INVENTORY_CHANGED')
                finally:
                    os.close(fd)
                record['bytes'] += size
                need(record['bytes'] <= wire.LIMITS['output_bytes'], 'INVENTORY_TOTAL_CAP')
                record['files'].append({'path': path.relative_to(root).as_posix(),
                                       'bytes': size, 'sha256': h.hexdigest()})
        record['complete'] = True
    except BaseException as error:
        record['error'] = error_record(error, 'final_inventory')
    return record


def main():
    parser = argparse.ArgumentParser()
    for name in ('source-root', 'upstream-root', 'output', 'admission', 'admission-sha256'):
        parser.add_argument('--' + name, required=True)
    parser.add_argument('--admission-bytes', required=True, type=int)
    args = parser.parse_args()
    start_ns, start_cpu_ns = time.monotonic_ns(), time.process_time_ns()
    started = start_ns / 1000000000
    main_deadline = started + wire.LIMITS['main_seconds']
    outer_deadline = started + wire.LIMITS['outer_seconds']
    source, upstream, output = map(Path, (args.source_root, args.upstream_root, args.output))
    io = {}
    report = {'schema': 'pft.native-sequential-owner.v2', 'namespace': wire.NAMESPACE,
        'status': 'preflight', 'accepted': False, 'io': io, 'errors': [],
        'terminal_unknown': False, 'native_invocation_unknown': False,
        'automatic_retries': 0, 'retry_allowed': False, 'adoption': False,
        'new_model_calls': 0, 'new_VM_calls': 0, 'new_builds': 0,
        'native_internal_Q16_executed_if_called': True,
        'parent_new_F32_decode_or_candidate_RNE': 0,
        'helper_count_limit': 1, 'native_call_limit': 88,
        'external_Runtime_generation_lease_implemented': False,
        'session_scope': 'Standalone held session; no Runtime probe/weight adoption.',
        'queries': [], 'postexit_snapshots': [], 'final_gate': {}}
    child = {'start_attempted': False, 'handle_returned': False,
        'primary_terminal_received': False, 'terminal_unknown': False, 'wait4': []}
    report['child'] = child
    process = channel = closure = None
    created = enabled = protocol_done = False
    source_before = runtime_before = freeze_pin = None
    snapshots, ctypes_sum = [], 0
    phase = 'preflight'

    wall_alarm_seen = False
    def deadline_handler(_sig, _frame):
        nonlocal wall_alarm_seen
        if wall_alarm_seen:
            # Absolute failure boundary. A killed owner has no accepted final receipt.
            # The direct helper's fixed PDEATHSIG is SIGKILL; no restart is allowed.
            os._exit(124)
        wall_alarm_seen = True
        raise Rejected('OWNER_MAIN_WALL_LIMIT')

    def cpu_handler(_sig, _frame):
        raise Rejected('OWNER_CPU_SOFT_LIMIT')

    def failed(error, where):
        need(len(report['errors']) < 32, 'OWNER_ERROR_RECORD_CAP')
        report['errors'].append(error_record(error, where))

    try:
        signal.signal(signal.SIGALRM, deadline_handler)
        signal.setitimer(signal.ITIMER_REAL, max(0.000001, main_deadline - time.monotonic()),
                         wire.LIMITS['cleanup_seconds'])
        wire.checked_directory(source)
        wire.checked_directory(upstream)
        need(output.is_absolute() and output.parent.resolve(strict=True) == output.parent and
             not output.exists() and not output.is_symlink(), 'CREATE_ONLY_OUTPUT')
        output.mkdir(mode=0o700)
        created = True
        for name in ('snapshots', 'pending', 'replies'):
            (output / name).mkdir(mode=0o700)
        wire.fsync_directory(output.parent, io)
        wire.create_json(output / 'INTENT.json', {'namespace': wire.NAMESPACE,
            'argv': sys.argv, 'pid': os.getpid(), 'retry_allowed': False,
            'state': 'pending', 'final_acceptance_requires_wait4_and_full_snapshots': True}, 16384, io)
        admission_pin = {'bytes': args.admission_bytes, 'sha256': args.admission_sha256}
        wire.validate_pin(admission_pin)
        need(admission_pin['bytes'] <= 65536, 'ADMISSION_CAP')
        admission_raw = read_exact(Path(args.admission), admission_pin, io)
        admission = parse(admission_raw)
        admission_gate(admission, source, upstream, output)
        report['admission'] = admission_pin
        wire.create_bytes(output / 'ROOT_ADMISSION.json', admission_raw, 65536, io)
        freeze_pin = admission['source_freeze']
        affinity = os.sched_getaffinity(0)
        need(bool(affinity), 'AFFINITY_AVAILABLE')
        os.sched_setaffinity(0, {min(affinity)})
        if os.getpriority(os.PRIO_PROCESS, 0) < 15:
            os.setpriority(os.PRIO_PROCESS, 0, 15)
        resource.setrlimit(resource.RLIMIT_AS, (wire.LIMITS['owner_as'],) * 2)
        signal.signal(signal.SIGXCPU, cpu_handler)
        resource.setrlimit(resource.RLIMIT_CPU,
                           (wire.LIMITS['owner_cpu_soft'], wire.LIMITS['owner_cpu_hard']))
        resource.setrlimit(resource.RLIMIT_FSIZE, (wire.LIMITS['file_bytes'],) * 2)
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        source_before = wire.verify_source(source, freeze_pin, io)
        runtime_before = runtime_gate(io)
        closure = Closure(upstream, upstream / 'vendor/Hepta', io)
        _elf, cases, expected_buffers, expected_codes = load_inputs(upstream, io)
        body = read_exact(upstream / 'inputs/PACKED_BODY_6272.bin', BODY_PIN, io)
        report['source_before'] = {'freeze': freeze_pin, 'closure': CLOSURE_PIN}
        report['runtime_before'] = runtime_before
        report['limits'] = dict(wire.LIMITS)
        report['ownership'] = owned.enable()
        enabled = True
        session = pin(canonical({'namespace': wire.NAMESPACE, 'admission': admission_pin,
            'output': str(output), 'owner_pid': os.getpid()}))['sha256']
        report['session'] = session
        wire.create_json(output / 'SESSION_PENDING.json', {
            'session': session, 'generation': '2', 'source_freeze': freeze_pin,
            'closure': CLOSURE_PIN, 'runtime': runtime_before, 'elf': ELF_PIN,
            'body': BODY_PIN, 'input_capsule': CAPSULE_PIN, 'planned': 88,
            'retry_allowed': False, 'external_Runtime_lease': False}, 16384, io)
        phase = 'one_helper_start'
        argv = [sys.executable, '-I', '-B', '-S', str(source / 'source/sequential_helper.py'),
            '--source-root', str(source), '--upstream-root', str(upstream), '--output', str(output),
            '--session', session, '--parent', str(os.getpid()),
            '--freeze-bytes', str(freeze_pin['bytes']), '--freeze-sha256', freeze_pin['sha256']]
        child['argv'] = argv
        child['start_attempted'] = True
        process = subprocess.Popen(argv, stdin=subprocess.PIPE, stdout=subprocess.PIPE,
            stderr=subprocess.PIPE, cwd=str(source), start_new_session=True, bufsize=0)
        child['handle_returned'], child['pid'] = True, process.pid
        channel = PipeOwner(process, output, io, child)
        phase = 'bootstrap_durable_prepare'
        bootstrap_prepared = channel.prepare_frame(wire.bootstrap(session, freeze_pin),
                                                   'bootstrap', main_deadline)
        phase = 'bootstrap_transport'
        bootstrap_started_ns = time.monotonic_ns()
        deadline = min(main_deadline, bootstrap_started_ns / 1000000000 +
                       wire.LIMITS['bootstrap_seconds'])
        channel.send_prepared(bootstrap_prepared, deadline)
        message, frame = channel.receive('ready', deadline)
        need(time.monotonic() < deadline, 'BOOTSTRAP_RETURN_DEADLINE')
        report['bootstrap_transport_wall_ns'] = str(time.monotonic_ns() - bootstrap_started_ns)
        phase = 'bootstrap_retention'
        wire.validate_ready(message, session, freeze_pin, process.pid)
        need(not channel.rx, 'UNSOLICITED_READY_OUTPUT')
        channel.durable_stdout(main_deadline)
        wire.create_json(output / 'READY.json', {'reply': message, 'frame': frame,
                         'accepted': False}, 16384, io)
        need(time.monotonic() < main_deadline, 'BOOTSTRAP_RETENTION_DEADLINE')
        for ordinal, (case, expected_bufs, expected_code) in enumerate(
                zip(cases, expected_buffers, expected_codes), 1):
            phase = 'query_%03d_durable_prepare' % ordinal
            query_started_ns = time.monotonic_ns()
            need(time.monotonic() < main_deadline, 'QUERY_PREPARATION_GLOBAL_DEADLINE')
            item = {'ordinal': ordinal, 'pending_retained': False, 'request_sent': False,
                'request_fully_written': False, 'reply_observed': False,
                'transport_within_deadline': False, 'accepted_before_session_final': False,
                'preparation_started_monotonic_ns': str(query_started_ns)}
            report['queries'].append(item)
            query_bytes = bytes.fromhex(case['arguments'][0]['bytes_hex'])
            query_pin = pin(query_bytes)
            qname, bname = wire.snapshot_names(ordinal)
            current_snapshots = []
            for name, raw, expected in ((qname, query_bytes, query_pin), (bname, body, BODY_PIN)):
                path = output / 'snapshots' / name
                wire.create_bytes(path, raw, 6272, io)
                row = {'ordinal': ordinal, 'path': path, 'pin': expected,
                       'stat_identity': stat_identity(path)}
                snapshots.append(row)
                current_snapshots.append(row)
            item['snapshots_durable_monotonic_ns'] = str(time.monotonic_ns())
            request = wire.query(session, ordinal, query_pin)
            request_frame = pin(wire.encode_frame(request, 'query'))
            pending = {'session': session, 'ordinal': ordinal, 'generation': '2',
                'request': request, 'request_frame': request_frame,
                'state': 'pending', 'retry_allowed': False}
            wire.create_json(output / 'pending' / ('%03d.json' % ordinal), pending, 8192, io)
            item['pending_retained'] = True
            item['pending_durable_monotonic_ns'] = str(time.monotonic_ns())
            prepared = channel.prepare_frame(request, 'query', main_deadline)
            item['intended_frame_durable_monotonic_ns'] = str(time.monotonic_ns())
            phase = 'query_%03d_transport' % ordinal
            send_started_ns = time.monotonic_ns()
            item['transport_started_monotonic_ns'] = str(send_started_ns)
            item['durable_preparation_wall_ns'] = str(send_started_ns - query_started_ns)
            deadline = min(main_deadline, send_started_ns / 1000000000 +
                           wire.LIMITS['query_seconds'])
            try:
                item['sent_frame'] = channel.send_prepared(prepared, deadline)
                item['request_sent'] = True
                reply, frame = channel.receive('reply', deadline)
                reply_ns = time.monotonic_ns()
                item['reply_observed'] = True
                item['reply_frame'] = frame
                need(reply_ns / 1000000000 < deadline, 'QUERY_TRANSPORT_RETURN_DEADLINE')
                item['transport_within_deadline'] = True
            finally:
                transport_stopped_ns = time.monotonic_ns()
                item['transport_stopped_monotonic_ns'] = str(transport_stopped_ns)
                item['transport_phase_wall_ns'] = str(transport_stopped_ns - send_started_ns)
                if channel.last_send is not None and channel.last_send['frame'] == request_frame:
                    item['request_fully_written'] = channel.last_send['frame_fully_written']
                    item['send_observation'] = dict(channel.last_send)
                if channel.last_receive is not None:
                    item['receive_observation'] = dict(channel.last_receive)
            phase = 'query_%03d_retention_validation' % ordinal
            channel.durable_stdout(main_deadline)
            # Retain the full decoded reply before semantic validation or another query.
            wire.create_json(output / 'replies' / ('%03d.json' % ordinal),
                {'reply': reply, 'frame': frame, 'acceptance': 'provisional_until_session_final'}, 12288, io)
            elapsed = wire.validate_reply(reply, session, ordinal, query_pin,
                                           expected_bufs, expected_code)
            need(elapsed <= reply_ns - send_started_ns, 'CTYPES_OUTSIDE_PARENT_ENCLOSURE')
            for row in current_snapshots:
                read_exact(row['path'], row['pin'], io)
                need(stat_identity(row['path']) == row['stat_identity'], 'SNAPSHOT_CHANGED_WHILE_ALIVE')
            need(not channel.rx, 'UNSOLICITED_REPLY_OUTPUT')
            need(time.monotonic() < main_deadline, 'QUERY_RETENTION_GLOBAL_DEADLINE')
            complete_ns = time.monotonic_ns()
            item.update(reply_validated=True, readbuf_while_alive=True,
                native_u64_hex=reply['native_u64_hex'], core_u32=reply['core_u32'],
                ctypes_ns=str(elapsed), send_to_reply_wall_ns=str(reply_ns - send_started_ns),
                post_reply_retention_wall_ns=str(complete_ns - transport_stopped_ns),
                query_with_retention_wall_ns=str(complete_ns - query_started_ns),
                retention_completed_monotonic_ns=str(complete_ns),
                independent_per_query_cpu_seconds=None, independent_per_query_rss_kib=None)
            ctypes_sum += elapsed
        phase = 'finish_durable_prepare'
        finish_prepared = channel.prepare_frame(wire.finish(session), 'finish', main_deadline)
        phase = 'finish_transport_and_terminal'
        finish_started_ns = time.monotonic_ns()
        deadline = min(main_deadline, finish_started_ns / 1000000000 + wire.LIMITS['finish_seconds'])
        channel.send_prepared(finish_prepared, deadline)
        channel.close_stdin()
        final, frame = channel.receive('final', deadline)
        report['helper_final'] = final
        wire.validate_final(final, session, ctypes_sum)
        need(time.monotonic() < deadline, 'FINISH_VALIDATION_DEADLINE')
        # Observe wait4 and both EOFs before final-record fsync consumes time.
        channel.await_exit(deadline)
        need(child['primary_exit_code'] == 0, 'HELPER_EXIT_NONZERO')
        need(channel.read_counts['stderr'] == 0, 'HELPER_STDERR_NONEMPTY')
        report['finish_transport_and_terminal_wall_ns'] = str(time.monotonic_ns() - finish_started_ns)
        phase = 'finish_retention'
        channel.durable_stdout(main_deadline)
        wire.create_json(output / 'HELPER_FINAL.json', {'reply': final, 'frame': frame}, 32768, io)
        need(time.monotonic() < main_deadline, 'FINISH_RETENTION_GLOBAL_DEADLINE')
        protocol_done = True
    except BaseException as error:
        failed(error, phase)
    finally:
        if channel is not None:
            try:
                channel.close_stdin()
            except BaseException as error:
                failed(error, 'close_stdin_before_cleanup')
        phase = 'owned_cleanup'
        try:
            if enabled:
                remaining = max(0.0, min(wire.LIMITS['cleanup_seconds'], outer_deadline - time.monotonic()))
                owned.cleanup(child, process, remaining)
            elif child['start_attempted']:
                child['terminal_unknown'] = True
        except BaseException as error:
            child['terminal_unknown'] = True
            failed(error, phase)
        report['terminal_unknown'] = bool(child.get('terminal_unknown'))
        report['native_invocation_unknown'] = bool(child['start_attempted'] and
            not (child.get('primary_terminal_received') and child.get('primary_exit_code') == 0 and protocol_done))
        if channel is not None:
            try:
                channel.finish_capture(outer_deadline)
            except BaseException as error:
                failed(error, 'final_raw_capture')
            report['pipe_capture'] = {'raw': {k: v.identity() for k, v in channel.sinks.items()},
                'read_bytes': channel.read_counts, 'eof': sorted(channel.eof),
                'capture_errors': channel.capture_errors,
                'stdout_consumed_frame_bytes': channel.consumed,
                'unconsumed_stdout_bytes': len(channel.rx),
                'last_send': channel.last_send, 'last_receive': channel.last_receive}
            try:
                channel.close()
            except BaseException as error:
                failed(error, 'close_transport')
        elif process is not None:
            # Constructor failure still owns this one child; never start a replacement.
            for stream in (process.stdin, process.stdout, process.stderr):
                try:
                    stream.close()
                except BaseException as error:
                    failed(error, 'close_partial_transport')
        known_empty = enabled and child.get('owned_tree_empty') is True and not report['terminal_unknown']
        if known_empty:
            try:
                for row in snapshots:
                    read_exact(row['path'], row['pin'], io)
                    need(stat_identity(row['path']) == row['stat_identity'], 'SNAPSHOT_POSTEXIT_CHANGED')
                    report['postexit_snapshots'].append({'ordinal': row['ordinal'],
                        'path': row['path'].relative_to(output).as_posix(), **row['pin']})
                report['final_gate']['postexit_snapshots_complete'] = len(snapshots) == 176
                if source_before is not None:
                    need(wire.verify_source(source, freeze_pin, io) == source_before, 'SOURCE_AFTER_CHANGED')
                    need(runtime_gate(io) == runtime_before, 'RUNTIME_AFTER_CHANGED')
                    closure.check()
                    for name, expected in (('SAVED88_INPUT.json', CAPSULE_PIN), ('ROUTER.so', ELF_PIN),
                        ('PACKED_BODY_6272.bin', BODY_PIN), ('HEPTA_SOURCE_CLOSURE_V1.json', CLOSURE_PIN)):
                        read_exact(upstream / 'inputs' / name, expected, io)
                    report['final_gate']['source_input_runtime_after'] = True
                need(time.monotonic() < main_deadline, 'FINAL_VALIDATION_MAIN_DEADLINE')
            except BaseException as error:
                failed(error, 'postexit_acceptance')
        if created:
            if known_empty or not child['start_attempted']:
                report['retained_inventory'] = inventory(output, io)
            else:
                report['retained_inventory'] = {'complete': False,
                    'reason': 'Owned termination not established; no claim of stable raw inventory.'}
            report['owner_cost'] = {'self_cpu_ns_at_receipt_snapshot': str(time.process_time_ns() - start_cpu_ns),
                'wall_ns_at_receipt_snapshot': str(time.monotonic_ns() - start_ns),
                'helper_wait4_is_separate': True,
                'scope': 'Owner process only; child wait4 includes one complete helper lifetime. '
                         'Do not add overlapping earlier microbenchmark measurements.'}
            report['counts'] = {'query_attempts': len(report['queries']),
                'queries_pending_retained': sum(x['pending_retained'] for x in report['queries']),
                'query_frames_fully_sent': sum(x['request_fully_written'] for x in report['queries']),
                'query_frames_sent_in_time': sum(x['request_sent'] for x in report['queries']),
                'replies_observed': sum(x['reply_observed'] for x in report['queries']),
                'replies_validated': sum(x.get('reply_validated', False) for x in report['queries']),
                'postexit_snapshots_validated': len(report['postexit_snapshots']),
                'ctypes_ns_sum': str(ctypes_sum), 'helper_start_attempts': int(child['start_attempted']),
                'helper_handles_returned': int(child['handle_returned'])}
            report['final_gate']['protocol_completed'] = protocol_done
            report['final_gate']['known_empty'] = known_empty
            report['final_gate']['no_errors'] = not report['errors']
            complete = (protocol_done and known_empty and not report['errors'] and
                not child.get('cleanup_errors') and child.get('complete_owned_cost_available') is True and
                report['retained_inventory'].get('complete') is True and
                report['final_gate'].get('postexit_snapshots_complete') is True and
                report['final_gate'].get('source_input_runtime_after') is True and
                channel is not None and not channel.capture_errors and
                all(v.complete for v in channel.sinks.values()) and
                time.monotonic() < outer_deadline)
            report['accepted'] = bool(complete)
            report['accepted_queries'] = 88 if complete else 0
            report['status'] = ('completed_saved88_sequential_route' if complete else
                                'terminal_unknown' if report['terminal_unknown'] else 'failed')
            report['receipt_scope'] = ('Serialized once before its own create/write/fsync and stdout. '
                'The same frozen bytes are used on successful file and stdout paths. '
                'Positive acceptance additionally requires owner exit0 and external full-byte retention. '
                'All reply files remain provisional; only this final record accepts the session.')
            try:
                raw = canonical(report) + b'\n'
                need(len(raw) <= wire.LIMITS['owner_receipt_bytes'], 'OWNER_RECEIPT_CAP')
                inv = report['retained_inventory']
                need(not complete or inv['bytes'] + len(raw) <= wire.LIMITS['output_bytes'],
                     'RECEIPT_TOTAL_CAP')
                wire.create_bytes(output / 'OWNER_RESULT.json', raw, wire.LIMITS['owner_receipt_bytes'], io)
                sys.stdout.buffer.write(raw)
                sys.stdout.buffer.flush()
            except BaseException as error:
                report['accepted'], report['accepted_queries'], report['status'] = False, 0, 'failed'
                failed(error, 'final_receipt_or_stdout')
                # A partial earlier file is never replaced. The terminal exit remains nonzero.
                try:
                    fallback = canonical(report) + b'\n'
                    if len(fallback) <= wire.LIMITS['owner_receipt_bytes']:
                        sys.stderr.buffer.write(fallback)
                        sys.stderr.buffer.flush()
                except BaseException:
                    pass
        signal.setitimer(signal.ITIMER_REAL, 0)
    return 0 if report.get('accepted') else 1


if __name__ == '__main__':
    raise SystemExit(main())
