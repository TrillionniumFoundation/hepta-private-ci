"""Single-call Linux x86-64 port. The owner records its own intent and return."""
import ctypes as ct
import hashlib
import json
import os
from pathlib import Path
import signal
import sys
import time

from kernels import INPUTS


def retain(directory, name, value):
    raw = json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    with (directory / name).open("xb") as handle:
        handle.write(raw)
        handle.flush()
        os.fsync(handle.fileno())
    fd = os.open(directory, os.O_DIRECTORY | os.O_RDONLY)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def run(kernel, directory, library_dir, index):
    signal.alarm(10)
    binary = library_dir / (kernel + ".so")
    digest = hashlib.sha256(binary.read_bytes()).hexdigest()
    if digest != INPUTS[kernel][-1]:
        raise ValueError("unexpected native object")
    size = {"trace": 832, "quarter": 128, "memory": 68}[kernel]
    request = sys.stdin.buffer.read(1025)
    memory = kernel == "memory"
    if len(request) != (2 if memory else 1) * size or not 1 <= index <= 210:
        raise ValueError("ABI request")
    function = ct.CDLL(str(binary.resolve(strict=True))).f0
    function.argtypes = [ct.c_void_p, ct.c_size_t] * 3
    function.restype = ct.c_uint32
    if hashlib.sha256(binary.read_bytes()).hexdigest() != digest:
        raise ValueError("changed native object")
    output = bytes([0x6d if memory else 0xa5]) * (88 if memory else size)
    inputs = [request[:size], output, request[size:]]
    fill = [0xa7] * 3 if memory else [0xd3, 0xa5, 0xc7]
    frames = [bytes([g]) * 16 + data + bytes([g]) * 16
              for g, data in zip(fill, inputs, strict=True)]
    buffers = [(ct.c_ubyte * len(frame)).from_buffer_copy(frame) for frame in frames]
    args = [v for b, raw in zip(buffers, inputs, strict=True)
            for v in (ct.addressof(b) + 16, len(raw))]
    before = [bytes(b) for b in buffers]
    label = f"{index:02}"
    header = {"index": index, "kernel": kernel, "library": digest,
              "before": [x.hex() for x in before]}
    retain(directory, label + ".begin", header)
    start = time.perf_counter_ns()
    status = int(function(*args))
    elapsed = time.perf_counter_ns() - start
    after = [bytes(b) for b in buffers]
    retain(directory, label + ".return", {**header, "after": [x.hex() for x in after],
                                         "status": status, "duration_ns": elapsed})
    if (before[0] != after[0] or before[2] != after[2]
            or after[1][:16] != before[1][:16] or after[1][-16:] != before[1][-16:]):
        raise ValueError("changed guard or input")
    if hashlib.sha256(binary.read_bytes()).hexdigest() != digest:
        raise ValueError("changed native object after return")
    sys.stdout.buffer.write(status.to_bytes(4, "little") + b"".join(
        item for pair in zip(before, after, strict=True) for item in pair))


if __name__ == "__main__":
    run(sys.argv[1], Path(sys.argv[2]), Path(sys.argv[3]), int(sys.argv[4]))
