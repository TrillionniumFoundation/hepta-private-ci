"""Bounded local binary pipes with one absolute deadline per complete frame."""

import json
import os
from pathlib import Path
import select
import struct
import time

import numpy as np

from field_core import canonical, digest_bytes


class Channel:
    def __init__(self, read_fd, write_fd, model_id, owner, trace):
        self.read_fd, self.write_fd = read_fd, write_fd
        self.model_id, self.owner = model_id, owner
        self.trace = Path(trace)
        self.events = []
        self.read_bytes, self.written_bytes = 0, 0
        os.set_blocking(read_fd, False)
        os.set_blocking(write_fd, False)

    @staticmethod
    def _remaining(deadline):
        remaining = deadline - time.perf_counter()
        if remaining <= 0:
            raise TimeoutError('absolute frame deadline expired')
        return remaining

    def _read(self, size, deadline):
        pieces, left = [], size
        while left:
            ready, _, _ = select.select([self.read_fd], [], [], self._remaining(deadline))
            if not ready:
                raise TimeoutError('pipe receive timeout')
            try:
                block = os.read(self.read_fd, min(left, 65536))
            except BlockingIOError:
                continue
            if not block:
                raise EOFError('incomplete pipe frame')
            pieces.append(block)
            self.read_bytes += len(block)
            left -= len(block)
        return b''.join(pieces)

    def _write(self, value, deadline):
        view = memoryview(value)
        while view:
            _, ready, _ = select.select([], [self.write_fd], [], self._remaining(deadline))
            if not ready:
                raise TimeoutError('pipe send timeout')
            try:
                count = os.write(self.write_fd, view)
            except BlockingIOError:
                continue
            if count <= 0:
                raise BrokenPipeError('empty pipe write')
            self.written_bytes += count
            view = view[count:]

    def _record(self, direction, meta, wire_bytes, start_wall, start_cpu):
        event = {'direction': direction, 'metadata': meta, 'wire_bytes': wire_bytes,
                 'payload_bytes': meta['payload_bytes'],
                 'wall_seconds': time.perf_counter() - start_wall,
                 'cpu_seconds': time.process_time() - start_cpu,
                 'completed_monotonic_seconds': time.perf_counter()}
        with self.trace.open('ab') as output:
            output.write(canonical(event) + b'\n')
        self.events.append(event)

    def send(self, op, probe, payload=None, details=None, category='control', deadline=None):
        wall, cpu = time.perf_counter(), time.process_time()
        deadline = deadline if deadline is not None else wall + 30
        array = None if payload is None else np.ascontiguousarray(payload, dtype='<f8')
        body = b'' if array is None else array.tobytes()
        if len(body) > 8 * 1024 * 1024:
            raise ValueError('frame payload exceeds registered bound')
        meta = {'model_id': self.model_id, 'owner': self.owner, 'op': op, 'probe': probe,
                'category': category, 'payload_bytes': len(body),
                'payload_sha256': digest_bytes(body), 'dtype': None if array is None else '<f8',
                'shape': None if array is None else list(array.shape), 'details': details or {}}
        header = canonical(meta)
        if len(header) > 65536:
            raise ValueError('frame metadata exceeds registered bound')
        packet = struct.pack('!II', len(header), len(body)) + header + body
        self._write(packet, deadline)
        self._record('send', meta, len(packet), wall, cpu)

    def receive(self, expected_op, expected_probe, shape=None, deadline=None):
        wall, cpu = time.perf_counter(), time.process_time()
        deadline = deadline if deadline is not None else wall + 30
        hsize, bsize = struct.unpack('!II', self._read(8, deadline))
        if hsize > 65536 or bsize > 8 * 1024 * 1024:
            raise ValueError('incoming frame exceeds bound')
        meta = json.loads(self._read(hsize, deadline))
        body = self._read(bsize, deadline)
        if (meta['model_id'] != self.model_id or meta['owner'] != self.owner
                or meta['op'] != expected_op or meta['probe'] != expected_probe
                or meta['payload_bytes'] != bsize or meta['payload_sha256'] != digest_bytes(body)):
            raise ValueError('identity, phase, probe, size or digest mismatch: ' + repr(meta))
        if shape is None:
            if bsize or meta['shape'] is not None or meta['dtype'] is not None:
                raise ValueError('unexpected numeric payload')
            array = None
        else:
            if meta['shape'] != list(shape) or meta['dtype'] != '<f8' or bsize != int(np.prod(shape)) * 8:
                raise ValueError('numeric shape/dtype mismatch')
            array = np.frombuffer(body, dtype='<f8').reshape(shape).copy()
            if not np.isfinite(array).all():
                raise ValueError('nonfinite numeric frame')
        self._record('receive', meta, 8 + hsize + bsize, wall, cpu)
        return meta['details'], array
