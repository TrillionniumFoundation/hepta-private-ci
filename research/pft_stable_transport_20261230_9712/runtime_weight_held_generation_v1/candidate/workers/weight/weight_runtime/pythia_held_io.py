"""Live-worker transport derived from the accepted R2 pipe owner; no native startup."""
import hashlib
import os
import selectors
import struct
import time
import traceback
import stat

from . import pythia_held_wire as wire
from . import pythia_held_owned as owned
from .pythia_held_wire import need
from .pythia_field_contract import blob_identity as pin
from .errors import WeightError

class Rejected(WeightError):
    def __init__(self, code):
        super().__init__(code, "Held transport rejected")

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

