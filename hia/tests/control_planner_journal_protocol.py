"""Decode complete actual caller captures without computing Journal semantics."""
from dataclasses import dataclass
import struct
from control_planner_journal_native_probe import normalize

def q(value): return struct.pack('<Q', value)
def word(raw, offset): return struct.unpack_from('<Q', raw, offset)[0]
def record(raw): return q(len(raw)) + raw

def split_records(raw):
    result, cursor = [], 0
    while cursor < len(raw):
        assert cursor + 8 <= len(raw)
        count = word(raw, cursor)
        cursor += 8
        assert count <= len(raw) - cursor
        result.append(raw[cursor:cursor + count])
        cursor += count
    assert cursor == len(raw)
    return result

@dataclass(frozen=True)
class Frame:
    raw: bytes
    mode: int
    records: int
    capacity: int
    written: int
    source: bytes
    output: bytes
    workspace: bytes

    @property
    def status(self): return word(self.output, 8)

def decode(raw):
    assert len(raw) >= 64 and word(raw, 0) == 1
    mode, count, capacity, written = struct.unpack_from('<4Q', raw, 8)
    fields = split_records(raw[40:])
    assert len(fields) == 3
    source, output, workspace = fields
    assert mode < 4 and count <= 4096 and len(source) >= 160
    assert mode == word(source, 8)
    assert len(output) == capacity and 320 <= written <= capacity
    assert len(workspace) == 608 and output[written:] == bytes(capacity - written)
    assert workspace[192:320] == bytes(128)
    if mode != 0:
        assert count == word(source, 16)
    assert capacity == (320 + 144 * count if mode == 0 else
                        464 if mode == 1 else 332 + 137 * count if mode == 2 else 320)
    return Frame(raw, mode, count, capacity, written, source, output, workspace)

def capture_rows(raw, requests, semantics):
    values = split_records(raw)
    assert len(values) == len(requests) == len(semantics) == 3478
    frames = []
    for actual, request, semantic in zip(values, requests, semantics, strict=True):
        frame = decode(actual)
        assert frame.source == request
        assert normalize(frame.source, frame.output[:frame.written], frame.written) == semantic
        frames.append(frame)
    first, largest = {}, {}
    for index, frame in enumerate(frames):
        key = (frame.mode, frame.status, word(frame.output, 80),
               word(frame.output, 120), word(frame.output, 128))
        first.setdefault(key, index)
        old = largest.get(frame.mode)
        if old is None or (frame.records, len(frame.source), frame.capacity) > (
                frames[old].records, len(frames[old].source), frames[old].capacity):
            largest[frame.mode] = index
    selected = sorted(set(first.values()) | set(largest.values()))
    return frames, selected
