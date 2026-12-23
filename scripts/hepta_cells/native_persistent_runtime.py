"""Pinned synchronous HIA transport and exact persistent-register wire codec.

No durable native readback exists: interruption before owner commit stays pending.
The caller supplies separate buffers; their aliasing is outside this ABI profile.
"""

import ctypes
import hashlib
from pathlib import Path
import struct
import time

from .component_types import CellError, _hex

ABI = "hepta.hia.persistent-register-q24.v1"
LIMIT, MAX = 8 << 24, (1 << 63) - 1
HEADER = struct.Struct("<8Q")
OPCODES = {"write": 1, "hold": 2, "read": 3, "reset": 4}
REJECTIONS = {
    0xFFFFFFFF: "invalid_frame",
    0xFFFFFFFE: "stale_kernel_state",
    0xFFFFFFFD: "occupied_write",
    0xFFFFFFFC: "counter_exhausted",
}


def decode_checkpoint(raw):
    if type(raw) is not bytes or len(raw) < 64:
        raise CellError("persistent checkpoint header is missing")
    schema, width, generation, epoch, revision, sequence, present, reserved = (
        HEADER.unpack_from(raw)
    )
    if (
        schema != 1
        or not 1 <= width <= 64
        or len(raw) != 64 + 4 * width
        or not 1 <= generation <= MAX
        or not 1 <= epoch <= MAX
        or not 0 <= revision <= MAX
        or not revision <= sequence <= MAX
        or epoch > revision + 1
        or present not in (0, 1)
        or reserved != 0
        or (revision == 0 and (epoch, sequence, present) != (1, 0, 0))
    ):
        raise CellError("persistent checkpoint fields are invalid")
    values = list(struct.unpack_from("<" + "i" * width, raw, 64))
    if any(abs(value) > LIMIT or (not present and value != 0) for value in values):
        raise CellError("persistent checkpoint values are invalid")
    return dict(
        width=width,
        generation=generation,
        memory_epoch=epoch,
        revision=revision,
        request_sequence=sequence,
        present=present,
        values_q24=values,
    )


def initial_checkpoint(width, generation):
    if (
        type(width) is not int
        or not 1 <= width <= 64
        or type(generation) is not int
        or not 1 <= generation <= MAX
    ):
        raise CellError("persistent register shape or generation is invalid")
    return HEADER.pack(1, width, generation, 1, 0, 0, 0, 0) + bytes(4 * width)


def validate_completed_frame(source, workspace, output):
    """Check all returned bytes against the admitted register operation.

    This validates the actual native proposal; it never replaces that proposal
    with a host-produced state or readout and never commits owner state.
    """
    old = decode_checkpoint(source)
    width = old["width"]
    if (
        type(workspace) is not bytes
        or len(workspace) != len(source)
        or type(output) is not bytes
        or len(output) != 80 + 8 * width
    ):
        raise CellError("persistent completed frame has the wrong shape")
    schema, operation, generation, epoch, revision, sequence, target, reserved = (
        HEADER.unpack_from(workspace)
    )
    values = list(struct.unpack_from("<" + "i" * width, workspace, 64))
    if (
        schema != 1
        or operation not in OPCODES.values()
        or reserved != 0
        or (generation, epoch, revision)
        != (old["generation"], old["memory_epoch"], old["revision"])
        or revision == MAX
        or not old["request_sequence"] < sequence <= MAX
        or target != epoch + (operation == OPCODES["reset"])
        or target > MAX
        or any(
            abs(value) > LIMIT or (operation != OPCODES["write"] and value != 0)
            for value in values
        )
        or (operation == OPCODES["write"] and old["present"])
    ):
        raise CellError("persistent accepted a command outside its admitted profile")
    retained, present = old["values_q24"], old["present"]
    if operation == OPCODES["write"]:
        retained, present = values, 1
    elif operation == OPCODES["reset"]:
        retained, present = [0] * width, 0
    checkpoint = HEADER.pack(
        1, width, generation, target, revision + 1, sequence, present, 0
    )
    checkpoint += struct.pack("<" + "i" * width, *retained)
    read_valid, read_epoch, read_values = 0, 0, [0] * width
    if operation == OPCODES["read"]:
        read_valid, read_epoch, read_values = old["present"], epoch, old["values_q24"]
    expected = struct.pack("<QQ", read_valid, read_epoch) + checkpoint
    expected += struct.pack("<" + "i" * width, *read_values)
    if output != expected:
        raise CellError(
            "persistent actual completed frame differs from its admitted operation"
        )
    return output[16 : 80 + 4 * width]


class NativePersistentRuntime:
    __slots__ = ("_library_sha256", "_library", "_function", "calls", "native_ns")

    def __init__(self, library, expected_sha256):
        _hex(expected_sha256)
        path = Path(library).resolve(strict=True)
        if not path.is_file() or not 1 <= path.stat().st_size <= 8 * 1024 * 1024:
            raise CellError("persistent native artifact exceeds its file bound")
        if hashlib.sha256(path.read_bytes()).hexdigest() != expected_sha256:
            raise CellError("persistent native artifact differs from the pinned build")
        self._library_sha256 = expected_sha256
        self._library = ctypes.CDLL(str(path))
        self._function = self._library.f0
        self._function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
        self._function.restype = ctypes.c_uint32
        self.calls = self.native_ns = 0

    @property
    def library_sha256(self):
        return self._library_sha256

    def transition(self, source, workspace):
        state = decode_checkpoint(source)
        width = state["width"]
        if type(workspace) is not bytes or len(workspace) != len(source):
            raise CellError("persistent command frame length differs")
        output = b"\x6d" * (80 + 8 * width)
        originals, guard = (source, output, workspace), b"\xa7" * 16
        buffers = [
            ctypes.create_string_buffer(guard + raw + guard) for raw in originals
        ]
        args = [
            value
            for buf, raw in zip(buffers, originals, strict=True)
            for value in (ctypes.addressof(buf) + 16, len(raw))
        ]
        self.calls += 1
        started = time.perf_counter_ns()
        status = self._function(*args)
        self.native_ns += time.perf_counter_ns() - started
        after = [
            bytes(buf)[16 : 16 + len(raw)]
            for buf, raw in zip(buffers, originals, strict=True)
        ]
        if (
            any(
                bytes(buf)[:16] != guard
                or bytes(buf)[16 + len(raw) : 32 + len(raw)] != guard
                for buf, raw in zip(buffers, originals, strict=True)
            )
            or after[0] != source
            or after[2] != workspace
        ):
            raise CellError(
                "persistent native call changed an input or buffer boundary"
            )
        if status in REJECTIONS:
            if after[1] != output:
                raise CellError("persistent native rejection wrote output")
        elif status == len(output):
            validate_completed_frame(source, workspace, after[1])
        else:
            raise CellError("persistent native status is unknown")
        return status, after[1]
