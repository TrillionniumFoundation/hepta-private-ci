"""Direct two-peer fixed binary frames with bounded, fail-closed phases."""

import math
import json
from pathlib import Path
import struct
import time

from math_core import sha

HEADER = struct.Struct('<8sHHIQQ32s32s')
MAGIC = b'PFTPEER1'
LENGTHS = {1: 768, 2: 768, 3: 80, 4: 32, 5: 48}


class Channel:
    def __init__(self, connection, peer, run_id, journal=None):
        self.connection, self.peer, self.run_id = connection, peer, run_id
        self.sent = self.received = 0
        self.events = []
        self.journal = journal

    def record(self, event):
        self.events.append(event)
        if self.journal is not None:
            with Path(self.journal).open('a') as stream:
                stream.write(json.dumps(event, sort_keys=True, allow_nan=False) + '\n')
                stream.flush()

    def send(self, phase, step, state, payload, deadline):
        if len(payload) != LENGTHS[phase]:
            raise ValueError('outgoing payload length')
        packet = HEADER.pack(MAGIC, 1, phase, self.peer, step, len(payload), self.run_id, state) + payload
        view = memoryview(packet)
        started, before, completed = time.monotonic(), self.sent, False
        try:
            while view:
                self.connection.settimeout(max(0.001, deadline - time.monotonic()))
                if time.monotonic() >= deadline:
                    raise TimeoutError('absolute exchange deadline')
                n = self.connection.send(view)
                if n <= 0:
                    raise EOFError('outgoing peer closure')
                self.sent += n
                view = view[n:]
            completed = True
        finally:
            self.record({'direction': 'send', 'phase': phase, 'step': step,
                         'state': state.hex(), 'payload_sha256': sha(payload).hex(),
                         'bytes': self.sent - before, 'expected_bytes': len(packet), 'completed': completed,
                         'started_monotonic': started, 'wall_seconds': time.monotonic() - started})

    def read_exact(self, size, deadline):
        parts = []
        while size:
            if time.monotonic() >= deadline:
                raise TimeoutError('absolute exchange deadline')
            self.connection.settimeout(max(0.001, deadline - time.monotonic()))
            block = self.connection.recv(size)
            if not block:
                raise EOFError('incomplete peer frame')
            self.received += len(block)
            parts.append(block)
            size -= len(block)
        return b''.join(parts)

    def receive(self, phase, step, state, deadline):
        started, before, completed, payload = time.monotonic(), self.received, False, None
        try:
            header = self.read_exact(HEADER.size, deadline)
            magic, version, op, sender, number, size, run, received_state = HEADER.unpack(header)
            if (magic, version, op, sender, number, size, run, received_state) != (
                    MAGIC, 1, phase, 1 - self.peer, step, LENGTHS[phase], self.run_id, state):
                raise ValueError('peer identity, version, phase, round, length or state mismatch')
            payload = self.read_exact(size, deadline)
            completed = True
            return payload
        finally:
            self.record({'direction': 'receive', 'phase': phase, 'step': step, 'state': state.hex(),
                         'payload_sha256': sha(payload).hex() if payload is not None else None,
                         'bytes': self.received - before, 'expected_bytes': HEADER.size + LENGTHS[phase],
                         'completed': completed, 'started_monotonic': started,
                         'wall_seconds': time.monotonic() - started})

    def exchange(self, phase, step, own_state, remote_state, payload):
        deadline = time.monotonic() + 30
        if self.peer == 0:
            self.send(phase, step, own_state, payload, deadline)
            return self.receive(phase, step, remote_state, deadline)
        value = self.receive(phase, step, remote_state, deadline)
        self.send(phase, step, own_state, payload, deadline)
        return value


def scalars(value):
    a, b = struct.unpack('<dd', value)
    if not math.isfinite(a) or not math.isfinite(b) or b < 0:
        raise ValueError('nonfinite objective or invalid gradient norm')
    return a, b
