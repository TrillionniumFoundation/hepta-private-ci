"""Exercise the product FD archive against actual files, pipes and Linux EINTR."""
import argparse
from concurrent.futures import ThreadPoolExecutor
import ctypes as C
import errno
import fcntl
import hashlib
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile
import threading

from fd_admission import admit, unchanged, require, sha
from fd_eintr_fixture import native_fixture

INIT, ADVANCE, RESUME, CANCEL = range(4)
READ, WRITE = range(2)
ACTIVE, COMPLETE, EOF, AGAIN, CANCELLED, ERROR, PENDING, ZERO_WRITE = range(1, 9)
INVALID = 0xffffffff
GUARD = 0x9876543210abcdef


class State(C.Structure):
    _fields_ = [("before", C.c_uint64), ("words", C.c_uint64 * 10), ("after", C.c_uint64)]

    def __init__(self):
        super().__init__()
        self.before = self.after = GUARD

    def snapshot(self):
        return tuple(self.words)


class Buffer:
    def __init__(self, payload):
        self.size = len(payload)
        self.storage = (C.c_ubyte * (self.size + 32))(*([0xa5] * (self.size + 32)))
        C.memmove(C.addressof(self.storage) + 16, payload, self.size)

    def pointer(self):
        return C.c_void_p(C.addressof(self.storage) + 16)

    def bytes(self):
        return bytes(self.storage[16:16 + self.size])

    def guard(self):
        require(bytes(self.storage[:16]) == b"\xa5" * 16 and
                bytes(self.storage[-16:]) == b"\xa5" * 16, "FD buffer canary changed")


class Native:
    def __init__(self, directory):
        self.library = C.CDLL(str(directory / "libcodex_hia_fd_transfer.so"))
        self.entry = self.library.codex_hia_fd_transfer
        self.entry.argtypes = [C.c_void_p, C.c_uint32, C.c_uint32, C.c_int32, C.c_void_p, C.c_uint64]
        self.entry.restype = C.c_uint32
        self.calls = 0
        self.lock = threading.Lock()

    def call(self, state, action, mode, fd, buffer):
        pointer = buffer.pointer() if buffer is not None else None
        size = buffer.size if buffer is not None else 0
        result = self.entry(C.byref(state, 8), action, mode, fd, pointer, size)
        with self.lock:
            self.calls += 1
        require(state.before == state.after == GUARD, "FD state canary changed")
        if buffer is not None:
            buffer.guard()
        return result


def regular(native, size):
    payload = bytes((i * 37 + 19) % 256 for i in range(size))
    buf, state = Buffer(payload), State()
    with tempfile.TemporaryFile() as file:
        file.write(b"prefix"); file.flush()
        position = file.tell()
        status = native.call(state, INIT, WRITE, file.fileno(), buf)
        require(file.tell() == position and state.words[6] == 0, "INIT issued file I/O")
        while status == ACTIVE:
            status = native.call(state, ADVANCE, WRITE, file.fileno(), buf)
        require(status == COMPLETE and state.words[6] == size and file.tell() == position + size,
                "regular write progress/offset")
        require(os.pread(file.fileno(), position + size, 0) == b"prefix" + payload, "regular bytes")
        snapshot = state.snapshot()
        for action in (ADVANCE, RESUME, CANCEL):
            require(native.call(state, action, WRITE, file.fileno(), buf) == COMPLETE and
                    state.snapshot() == snapshot and file.tell() == position + size,
                    "terminal transfer replayed")
    return {"case": "regular", "bytes": size, "sha256": hashlib.sha256(payload).hexdigest()}


def empty_and_bindings(native):
    state = State()
    for action in (INIT, ADVANCE, RESUME, CANCEL):
        require(native.call(state, action, WRITE, -1, None) == COMPLETE, "empty transfer touched fd")
    with tempfile.TemporaryFile() as file:
        buf, state = Buffer(b"binding"), State()
        require(native.call(state, INIT, WRITE, file.fileno(), buf) == ACTIVE, "binding init")
        before = state.snapshot()
        for action, mode, fd in ((99, WRITE, file.fileno()), (ADVANCE, READ, file.fileno()),
                                 (ADVANCE, WRITE, -1)):
            require(native.call(state, action, mode, fd, buf) == INVALID and
                    state.snapshot() == before and file.tell() == 0, "invalid binding issued I/O")
        require(native.call(state, ADVANCE, WRITE, file.fileno(), buf) == COMPLETE,
                "valid binding lost after rejection")


def descriptor_errors(native):
    buf = Buffer(b"error")
    def observe(fd, expected):
        state = State()
        require(native.call(state, INIT, WRITE, fd, buf) == ACTIVE, "error init")
        require(native.call(state, ADVANCE, WRITE, fd, buf) == ERROR and
                tuple(state.words[6:9]) == (0, ERROR, expected), "descriptor error differs")
        before = state.snapshot()
        for action in (ADVANCE, RESUME, CANCEL):
            require(native.call(state, action, WRITE, fd, buf) == ERROR and
                    state.snapshot() == before, "terminal error was retried")
    observe(-1, errno.EBADF)
    fd = os.open("/dev/full", os.O_WRONLY | os.O_CLOEXEC)
    try:
        observe(fd, errno.ENOSPC)
    finally:
        os.close(fd)
    reader, writer = os.pipe2(os.O_CLOEXEC)
    os.close(reader)
    try:
        observe(writer, errno.EPIPE)
    finally:
        os.close(writer)


def write_pipe(native):
    reader, writer = os.pipe2(os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        capacity = fcntl.fcntl(writer, fcntl.F_GETPIPE_SZ)
        payload = bytes((i * 71 + 3) % 256 for i in range(capacity * 3 + 7))
        buf, state = Buffer(payload), State()
        require(native.call(state, INIT, WRITE, writer, buf) == ACTIVE, "pipe init")
        require(native.call(state, ADVANCE, WRITE, writer, buf) == ACTIVE and
                0 < state.words[6] < len(payload), "pipe did not expose a positive short write")
        first = state.words[6]
        require(native.call(state, ADVANCE, WRITE, writer, buf) == AGAIN and
                state.words[6] == first and state.words[8] == errno.EAGAIN, "pipe backpressure")
        before = state.snapshot()
        require(native.call(state, ADVANCE, WRITE, writer, buf) == AGAIN and state.snapshot() == before,
                "AGAIN advanced without explicit resume")
        require(native.call(state, CANCEL, WRITE, writer, buf) == CANCELLED and
                state.words[6] == first, "cancel lost prefix")
        before = state.snapshot()
        require(native.call(state, ADVANCE, WRITE, writer, buf) == CANCELLED and
                state.snapshot() == before, "cancelled transfer resumed implicitly")
        observed = bytearray(os.read(reader, capacity))
        status = native.call(state, RESUME, WRITE, writer, buf)
        for _ in range(100):
            while True:
                try:
                    observed.extend(os.read(reader, capacity))
                except BlockingIOError:
                    break
            if status == COMPLETE:
                break
            require(status in (ACTIVE, AGAIN), "unexpected pipe transfer state")
            status = native.call(state, RESUME if status == AGAIN else ADVANCE, WRITE, writer, buf)
        require(status == COMPLETE and bytes(observed) == payload and state.words[6] == len(payload),
                "pipe resume duplicated or lost bytes")
        return {"case": "pipe-write", "capacity": capacity, "first_write": first, "bytes": len(payload)}
    finally:
        os.close(reader); os.close(writer)


def read_pipe(native):
    reader, writer = os.pipe2(os.O_NONBLOCK | os.O_CLOEXEC)
    try:
        buf, state = Buffer(b"\xcc" * 17), State()
        os.write(writer, b"abc")
        require(native.call(state, INIT, READ, reader, buf) == ACTIVE, "read init")
        require(native.call(state, ADVANCE, READ, reader, buf) == ACTIVE and state.words[6] == 3,
                "short read")
        require(native.call(state, ADVANCE, READ, reader, buf) == AGAIN, "read EAGAIN")
        os.write(writer, b"defgh")
        require(native.call(state, RESUME, READ, reader, buf) == ACTIVE and state.words[6] == 8,
                "read continuation")
        os.close(writer); writer = -1
        require(native.call(state, ADVANCE, READ, reader, buf) == EOF and state.words[6] == 8 and
                buf.bytes() == b"abcdefgh" + b"\xcc" * 9, "EOF prefix or unread suffix")
        before = state.snapshot()
        for action in (ADVANCE, RESUME, CANCEL):
            require(native.call(state, action, READ, reader, buf) == EOF and
                    state.snapshot() == before, "terminal EOF replayed")
    finally:
        os.close(reader)
        if writer >= 0:
            os.close(writer)


def actual_eintr(directory, evidence):
    strace = shutil.which("strace")
    require(strace is not None, "FD native gate requires actual strace")
    observed_calls = 0
    for mode in (READ, WRITE):
        with tempfile.TemporaryFile() as data, tempfile.TemporaryFile() as result:
            size = 1025
            payload = bytes([0x39 if mode == READ else 0x6b]) * size
            if mode == READ:
                data.write(payload); data.flush(); data.seek(0)
            source = evidence / f"eintr-{mode}.S"
            source.write_text(native_fixture(mode, data.fileno(), result.fileno(), size))
            obj, binary = source.with_suffix(".o"), source.with_suffix(".bin")
            subprocess.run(["as", "--64", str(source), "-o", str(obj)], check=True, capture_output=True)
            subprocess.run(["ld", "-z", "noexecstack", "--build-id=none", str(obj),
                            str(directory / "libcodex_hia_fd_transfer.a"), "-o", str(binary)],
                           check=True, capture_output=True)
            trace = source.with_suffix(".strace")
            call = "read" if mode == READ else "write"
            process = subprocess.run([strace, "-qq", "-o", str(trace), "-e",
                                      f"inject={call}:error=EINTR:when=1", str(binary)],
                                     pass_fds=(data.fileno(), result.fileno()), capture_output=True,
                                     timeout=10, env={"PATH": ""})
            require((process.returncode, process.stdout, process.stderr) == (0, b"", b""),
                    "static EINTR execution failed: " + process.stderr.decode(errors="replace"))
            result.seek(0); raw = result.read()
            (evidence / f"eintr-{mode}.observed").write_bytes(raw)
            require(len(raw) == 80 + size and struct.unpack("<10Q", raw[:80])[6:9] == (size, COMPLETE, 0)
                    and raw[80:] == payload, "EINTR state/payload")
            data.seek(0)
            require(data.read() == payload, "EINTR actual file bytes")
            log = trace.read_text()
            require(log.count("(INJECTED)") == 1 and "EINTR" in log and "openat(" not in log,
                    "EINTR trace differs")
            calls = sum(line.startswith(f"{call}({data.fileno()},") for line in log.splitlines())
            require(calls == 2, "EINTR must be followed by exactly one successful transfer")
            observed_calls += 1 + calls
    return observed_calls


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--library-dir", type=Path, required=True)
    parser.add_argument("--build-profile", choices=["current-locked"], required=True)
    parser.add_argument("--report", type=Path, required=True)
    args = parser.parse_args()
    result = {"schema": "codex.hia.fd-transfer-native-test.v1", "passed": False,
              "skipped": 0, "native_calls": 0, "cases": []}
    try:
        directory = args.library_dir.resolve(strict=True)
        inputs = admit(directory)
        inputs[Path(__file__).resolve()] = sha(Path(__file__))
        fixture = Path(__file__).with_name("fd_eintr_fixture.py")
        inputs[fixture] = sha(fixture)
        native = Native(directory)
        for size in (0, 1, 65535, 65536, 65537, 131079):
            result["cases"].append(regular(native, size))
        empty_and_bindings(native); result["cases"].append({"case": "empty-and-invalid-bindings"})
        descriptor_errors(native); result["cases"].append({"case": "EBADF-ENOSPC-EPIPE"})
        result["cases"].append(write_pipe(native))
        read_pipe(native); result["cases"].append({"case": "short-read-EAGAIN-EOF"})
        with ThreadPoolExecutor(max_workers=8) as pool:
            records = list(pool.map(lambda i: regular(native, 65537 + i), range(8)))
        result["cases"].append({"case": "eight-independent-states", "workers": records})
        evidence = args.report.parent / (args.report.stem + "-native")
        evidence.mkdir(parents=True, exist_ok=False)
        static_calls = actual_eintr(directory, evidence)
        result["cases"].append({"case": "static-actual-read-write-EINTR", "native_calls": static_calls})
        result["native_calls"] = native.calls + static_calls
        result["inputs"] = {str(path): digest for path, digest in inputs.items()}
        result["evidence"] = {path.name: sha(path) for path in sorted(evidence.iterdir())}
        unchanged(inputs)
        result["passed"] = True
    finally:
        args.report.parent.mkdir(parents=True, exist_ok=True)
        args.report.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({"passed": result["passed"], "native_calls": result["native_calls"],
                      "cases": len(result["cases"]), "report": str(args.report)}))


if __name__ == "__main__":
    main()
