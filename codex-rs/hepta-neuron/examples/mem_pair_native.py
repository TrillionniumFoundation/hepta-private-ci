"""One bounded call to the frozen HIA MEM ABI; used by the Rust qualification exit."""

import ctypes
import hashlib
import json
from pathlib import Path
import sys
import time


FROZEN_LIBRARY_SHA256 = "22eb4b16ef2102a866361c76cbbbb9d06b936dfb9b3192b4d1d084e3507844b8"


def frame(value):
    if not isinstance(value, list) or len(value) != 68:
        raise ValueError("expected exactly 68 byte values")
    if any(type(x) is not int or not 0 <= x <= 255 for x in value):
        raise ValueError("invalid byte value")
    return bytes(value)


def main():
    if len(sys.argv) != 2:
        raise ValueError("usage: mem_pair_native.py FROZEN_LIBRARY")
    library_path = Path(sys.argv[1]).resolve(strict=True)
    if not library_path.is_file() or not 1 <= library_path.stat().st_size <= 8 * 1024 * 1024:
        raise ValueError("library file bound")
    library_sha = hashlib.sha256(library_path.read_bytes()).hexdigest()
    if library_sha != FROZEN_LIBRARY_SHA256:
        raise ValueError("library identity differs from the qualified frozen MEM ABI")
    raw_request = sys.stdin.buffer.read(4097)
    if len(raw_request) > 4096:
        raise ValueError("request exceeds its byte bound")
    request = json.loads(raw_request)
    if set(request) != {"source", "command"}:
        raise ValueError("unexpected request fields")
    source, command = frame(request["source"]), frame(request["command"])
    library = ctypes.CDLL(str(library_path))
    function = library.f0
    function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
    function.restype = ctypes.c_uint32
    if hashlib.sha256(library_path.read_bytes()).hexdigest() != library_sha:
        raise ValueError("library changed during load")
    guard = b"\xa7" * 16
    initial_output = b"\x6d" * 88
    originals = (source, initial_output, command)
    buffers = [ctypes.create_string_buffer(guard + raw + guard) for raw in originals]
    arguments = [value for buf, raw in zip(buffers, originals, strict=True)
                 for value in (ctypes.addressof(buf) + 16, len(raw))]
    started = time.perf_counter_ns()
    status = function(*arguments)
    native_ns = time.perf_counter_ns() - started
    after = [bytes(buf)[16:16 + len(raw)] for buf, raw in zip(buffers, originals, strict=True)]
    if any(bytes(buf)[:16] != guard or bytes(buf)[16 + len(raw):32 + len(raw)] != guard
           for buf, raw in zip(buffers, originals, strict=True)):
        raise ValueError("native guard modification")
    if after[0] != source or after[2] != command:
        raise ValueError("native input modification")
    if status in {0xFFFFFFFF, 0xFFFFFFFE, 0xFFFFFFFD, 0xFFFFFFFC}:
        if after[1] != initial_output:
            raise ValueError("native rejection modified output")
    elif status != 88:
        raise ValueError("unknown native status")
    print(json.dumps({
        "library_sha256": library_sha,
        "bridge_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "source": list(source), "command": list(command),
        "status": status, "output": list(after[1]), "native_ns": native_ns,
        "buffers_preserved": True,
    }, separators=(",", ":")))


if __name__ == "__main__":
    main()
