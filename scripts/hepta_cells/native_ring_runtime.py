"""Pinned HIA ring-delay transport; buffers and completed frames are checked.

The byte parser is not a durable state owner. A call has no persistent readback,
so an interrupted macro remains pending in the original research CellOwner.
"""

import ctypes
import hashlib
from pathlib import Path
import struct
import time

from .component_types import CellError

ABI = "hepta.hia.ring-delay-q24.v1"
LIBRARY_SHA256 = "aaaf045d53b30fdf1d6f47f9b18aa25899395b5f9c00d6f41d7997b8b57121d0"
MAGIC = 0x4845505441444C31
LIMIT, MAX = 8 << 24, (1 << 63) - 1
HEADER = struct.Struct("<8Q")
OPCODES = {"push": 1, "read": 2, "reset": 3}
REJECTIONS = {0xFFFFFFFF: "invalid_frame", 0xFFFFFFFE: "stale_kernel_state",
              0xFFFFFFFC: "counter_exhausted"}


def decode_checkpoint(raw):
    if type(raw) is not bytes or len(raw) < 64:
        raise CellError("ring checkpoint header is missing")
    magic, capacity, generation, epoch, revision, sequence, head, count = HEADER.unpack_from(raw)
    if (magic != MAGIC or not 1 <= capacity <= 64 or len(raw) != 64 + 4 * capacity
            or not 1 <= generation <= MAX or not 1 <= epoch <= MAX
            or not 0 <= revision <= sequence <= MAX
            or not 0 <= head < capacity or not 0 <= count <= capacity
            or (count < capacity and head != count)
            or epoch - 1 + (count if count < capacity else capacity + head) > revision
            or (revision == 0 and (epoch, sequence, head, count) != (1, 0, 0, 0))):
        raise CellError("ring checkpoint fields are invalid")
    slots = list(struct.unpack_from("<" + "i" * capacity, raw, 64))
    if any(abs(value) > LIMIT or (count < capacity and i >= count and value != 0)
           for i, value in enumerate(slots)):
        raise CellError("ring checkpoint slots are invalid")
    return dict(capacity=capacity, generation=generation, memory_epoch=epoch,
                revision=revision, request_sequence=sequence, head=head, count=count,
                slots_q24=slots)


def initial_checkpoint(capacity, generation):
    if (type(capacity) is not int or not 1 <= capacity <= 64
            or type(generation) is not int or not 1 <= generation <= MAX):
        raise CellError("ring capacity or generation is invalid")
    return HEADER.pack(MAGIC, capacity, generation, 1, 0, 0, 0, 0) + bytes(4 * capacity)


def validate_completed_frame(source, workspace, output):
    """Check the actual returned frame without substituting a host readout."""
    old = decode_checkpoint(source)
    capacity = old["capacity"]
    if type(output) is not bytes or len(output) != 84 + 4 * capacity:
        raise CellError("ring completed output has the wrong shape")
    magic, operation, generation, epoch, revision, sequence, target, lag = HEADER.unpack_from(workspace)
    value, reserved = struct.unpack_from("<iI", workspace, 64)
    if (magic != MAGIC or operation not in OPCODES.values() or reserved != 0
            or (generation, epoch, revision) != (old["generation"], old["memory_epoch"], old["revision"])
            or not old["request_sequence"] < sequence <= MAX or revision == MAX
            or target != epoch + (operation == OPCODES["reset"]) or target > MAX
            or not 0 <= lag < capacity or (operation != OPCODES["read"] and lag != 0)
            or abs(value) > LIMIT or (operation != OPCODES["push"] and value != 0)):
        raise CellError("ring accepted a command outside its admitted profile")
    raw = output[16:80 + 4 * capacity]
    new = decode_checkpoint(raw)
    slots, head, count = list(old["slots_q24"]), old["head"], old["count"]
    valid, read_epoch, read_value = 0, 0, 0
    if operation == OPCODES["push"]:
        slots[head] = value
        head, count = (head + 1) % capacity, min(count + 1, capacity)
    elif operation == OPCODES["reset"]:
        slots, head, count = [0] * capacity, 0, 0
    else:
        read_epoch = epoch
        if lag < count:
            history = slots[:count] if count < capacity else slots[head:] + slots[:head]
            valid, read_value = 1, history[-1 - lag]
    expected = dict(capacity=capacity, generation=generation, memory_epoch=target,
                    revision=revision + 1, request_sequence=sequence, head=head,
                    count=count, slots_q24=slots)
    actual_read = (*struct.unpack_from("<QQ", output), struct.unpack_from("<i", output, 80 + 4 * capacity)[0])
    if new != expected or actual_read != (valid, read_epoch, read_value):
        raise CellError("ring actual completed frame differs from its admitted operation")
    return raw


class NativeRingDelayRuntime:
    __slots__ = ("_library_sha256", "_library", "_function", "calls", "native_ns")

    def __init__(self, library):
        path = Path(library).resolve(strict=True)
        if not path.is_file() or not 1 <= path.stat().st_size <= 8 * 1024 * 1024:
            raise CellError("ring native artifact exceeds its file bound")
        if hashlib.sha256(path.read_bytes()).hexdigest() != LIBRARY_SHA256:
            raise CellError("ring native artifact differs from the qualified build")
        self._library_sha256 = LIBRARY_SHA256
        self._library = ctypes.CDLL(str(path))
        self._function = self._library.f0
        self._function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        self._function.restype = ctypes.c_uint32
        self.calls = self.native_ns = 0

    @property
    def library_sha256(self):
        return self._library_sha256

    def transition(self, source, workspace):
        capacity = decode_checkpoint(source)["capacity"]
        if type(workspace) is not bytes or len(workspace) != 72:
            raise CellError("ring command frame must be exactly 72 bytes")
        output = b"\x6d" * (84 + 4 * capacity)
        originals, guard = (source, output, workspace), b"\xa7" * 16
        buffers = [ctypes.create_string_buffer(guard + raw + guard) for raw in originals]
        arguments = [value for buf, raw in zip(buffers, originals, strict=True)
                     for value in (ctypes.addressof(buf) + 16, len(raw))]
        self.calls += 1
        started = time.perf_counter_ns()
        status = self._function(*arguments)
        self.native_ns += time.perf_counter_ns() - started
        after = [bytes(buf)[16:16 + len(raw)] for buf, raw in zip(buffers, originals, strict=True)]
        if (any(bytes(buf)[:16] != guard or bytes(buf)[16 + len(raw):32 + len(raw)] != guard
                for buf, raw in zip(buffers, originals, strict=True))
                or after[0] != source or after[2] != workspace):
            raise CellError("ring native call changed an input or buffer boundary")
        if status in REJECTIONS:
            if after[1] != output:
                raise CellError("ring native rejection wrote output")
        elif status == len(output):
            validate_completed_frame(source, workspace, after[1])
        else:
            raise CellError("ring native status is unknown")
        return status, after[1]
