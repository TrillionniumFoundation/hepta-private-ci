"""Bounded canonical frames for the separate same-host process-batch protocol."""
import hashlib
import json
import os

MAX_FRAME_BYTES = 64*1024
MAX_STREAM_BYTES = 32*1024*1024
MAX_FRAMES = 512
SCHEMA = "hepta.hcsn.process-batch-wire.v1"


class WireError(RuntimeError):
    pass


def require(condition, reason):
    if not condition:
        raise WireError(reason)


def hexadecimal(value, size):
    return type(value) is str and len(value) == size and all(c in "0123456789abcdef" for c in value)


def encoded(value):
    raw = (json.dumps(value, sort_keys=True, separators=(",", ":"), allow_nan=False)+"\n").encode()
    require(len(raw) <= MAX_FRAME_BYTES, "process_frame_size")
    return raw


def decoded(raw):
    require(type(raw) is bytes and 0 < len(raw) <= MAX_FRAME_BYTES and raw.endswith(b"\n"),
            "process_frame_boundary")
    value = json.loads(raw)
    require(type(value) is dict and encoded(value) == raw, "process_frame_canonical_object")
    return value


def digest(value):
    return hashlib.sha256(encoded(value)).hexdigest()


def envelope(kind, nonce, slot, task, **fields):
    require(type(kind) is str and 1 <= len(kind) <= 32 and hexadecimal(nonce, 32),
            "process_envelope_name")
    require(type(slot) is int and slot in (0, 1) and
            (task is None or type(task) is int and 0 <= task < 128), "process_envelope_coordinates")
    return dict(schema=SCHEMA, kind=kind, nonce=nonce, slot=slot, task=task, **fields)


def identity(packet, kind, nonce, slot, task, extra_keys):
    require(type(packet) is dict and set(packet) ==
            {"schema", "kind", "nonce", "slot", "task"} | set(extra_keys), "process_envelope_fields")
    require(packet["schema"] == SCHEMA and packet["kind"] == kind and packet["nonce"] == nonce
            and type(packet["slot"]) is int and packet["slot"] == slot
            and (packet["task"] is None if task is None else
                 type(packet["task"]) is int and packet["task"] == task), "process_envelope_identity")
    return packet


def write_frame(fd, packet):
    raw = encoded(packet)
    sent = 0
    try:
        while sent < len(raw):
            count = os.write(fd, memoryview(raw)[sent:])
            require(count > 0, "process_write_no_progress")
            sent += count
    except BaseException as error:
        failure = WireError("process_write_incomplete")
        failure.completed_bytes = sent
        failure.frame_bytes = len(raw)
        raise failure from error
    return raw


class FrameReader:
    def __init__(self):
        self.buffer = bytearray()
        self.total_bytes = self.frames = 0
        self.closed = False

    def feed(self, data):
        require(not self.closed and type(data) is bytes, "process_reader_closed_or_type")
        require(self.total_bytes+len(data) <= MAX_STREAM_BYTES, "process_stream_byte_limit")
        self.total_bytes += len(data)
        self.buffer.extend(data)
        packets = []
        while True:
            end = self.buffer.find(b"\n")
            if end < 0:
                break
            require(end+1 <= MAX_FRAME_BYTES and self.frames+1 <= MAX_FRAMES, "process_stream_frame_limit")
            raw = bytes(self.buffer[:end+1])
            del self.buffer[:end+1]
            packet = decoded(raw)
            self.frames += 1
            packets.append((packet, raw))
        require(len(self.buffer) < MAX_FRAME_BYTES, "process_unterminated_frame_limit")
        return packets

    def finish(self):
        self.closed = True
        require(not self.buffer, "process_partial_frame_at_EOF")
