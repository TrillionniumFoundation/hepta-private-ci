"""Explicit file/FFI bridge for the HIA deterministic archive experiment.

All ELF interpretation, symbol selection, archive headers, index offsets and
padding are implemented by archive_emit.hepta. This bridge only frames two
bounded byte strings, loads a hash-selected kernel and publishes its result.
It never invokes ar or another child process. Python/ctypes and filesystem
publication remain transitional host boundaries.
"""
import argparse
import ctypes
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import struct
import tempfile

HERE = Path(__file__).resolve().parent
OBJECT_LIMIT = 1 << 20
ARCHIVE_LIMIT = 2 * OBJECT_LIMIT + 512
INVALID = 0xFFFFFFFF
SHORT = 0xFFFFFFFE
COMPILER_SHA256 = "8aeb7481ff89ac73e4ba9fa6fb276302a967895d9d9528d456c1f541382caf0a"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class ArchiveEmitter:
    def __init__(self, receipt_path, expected_receipt_sha256):
        receipt_path = Path(receipt_path).resolve(strict=True)
        raw = receipt_path.read_bytes()
        if not re.fullmatch(r"[0-9a-f]{64}", expected_receipt_sha256) or sha(raw) != expected_receipt_sha256:
            raise ValueError("explicit kernel receipt SHA256 differs")
        receipt = json.loads(raw)
        if (receipt.get("schema") != "codex.hia.experimental-native-archive-kernel.v1"
                or receipt.get("status") != "built"
                or receipt.get("compiler_sha256") != COMPILER_SHA256
                or receipt.get("source_sha256") != sha((HERE / "archive_emit.hepta").read_bytes())
                or receipt.get("entry_profile") != "borrowed-buffers-u32-v1"
                or receipt.get("source_unchanged") is not True):
            raise ValueError("kernel receipt is not bound to this pinned HIA source")
        image = (receipt_path.parent / "native_archive.so").read_bytes()
        if sha(image) != receipt.get("library_sha256"):
            raise ValueError("kernel library SHA256 differs")
        self.receipt_sha256 = sha(raw)
        self.library_sha256 = sha(image)
        self.source_sha256 = receipt["source_sha256"]
        self.fd = -1
        fd = os.memfd_create("codex-hia-archive-kernel", os.MFD_ALLOW_SEALING)
        try:
            with os.fdopen(os.dup(fd), "wb") as stream:
                stream.write(image)
            os.fchmod(fd, 0o500)
            fcntl.fcntl(fd, fcntl.F_ADD_SEALS, 15)
            if fcntl.fcntl(fd, fcntl.F_GET_SEALS) != 15 or os.pread(fd, len(image) + 1, 0) != image:
                raise ValueError("archive kernel is not sealed and exact")
            self.library = ctypes.CDLL("/proc/self/fd/" + str(fd))
            self.function = self.library.f0
            self.function.argtypes = [ctypes.c_void_p, ctypes.c_size_t] * 3
            self.function.restype = ctypes.c_uint64
            self.fd = fd
        except BaseException:
            os.close(fd)
            raise

    def close(self):
        if self.fd >= 0:
            os.close(self.fd)
            self.fd = -1

    def archive(self, objects, profile):
        expected = {"pure": 1, "fd": 2}
        if profile not in expected or len(objects) != expected[profile]:
            raise ValueError("only pure hia.o or ordered FD adapter.o/policy.o is supported")
        if any(not isinstance(data, bytes) or not 64 <= len(data) <= OBJECT_LIMIT for data in objects):
            raise ValueError("each object must contain 64..1048576 bytes")
        first = objects[0]
        second = objects[1] if profile == "fd" else b""
        packet = struct.pack("<QQQQ", 1, expected[profile], len(first), len(second)) + first + second
        source = ctypes.create_string_buffer(packet)
        output = ctypes.create_string_buffer(ARCHIVE_LIMIT)
        workspace = ctypes.create_string_buffer(1)
        written = self.function(source, len(packet), output, ARCHIVE_LIMIT, workspace, 0)
        if written >> 32 or written in (INVALID, SHORT) or not 8 <= written <= ARCHIVE_LIMIT:
            raise ValueError("HIA archive admission or capacity rejected input: " + hex(written))
        return output.raw[:written]


def publish(path, raw):
    """Publish without replacement; invalid input is evaluated before this call."""
    path = Path(path)
    if not path.parent.is_dir():
        raise ValueError("output parent must already exist")
    fd, temporary = tempfile.mkstemp(prefix="." + path.name + ".", dir=path.parent)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(raw)
            stream.flush()
            os.fsync(stream.fileno())
            os.fchmod(stream.fileno(), 0o644)
        os.link(temporary, path)
        directory = os.open(path.parent, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(directory)
        finally:
            os.close(directory)
    finally:
        os.unlink(temporary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--kernel-build", type=Path, required=True)
    parser.add_argument("--kernel-build-sha256", required=True)
    parser.add_argument("--profile", choices=("pure", "fd"), required=True)
    parser.add_argument("--object", type=Path, action="append", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--receipt", type=Path, required=True)
    args = parser.parse_args()
    inputs = [path.read_bytes() for path in args.object]
    emitter = ArchiveEmitter(args.kernel_build, args.kernel_build_sha256)
    try:
        result = emitter.archive(inputs, args.profile)
        if any(path.read_bytes() != raw for path, raw in zip(args.object, inputs)):
            raise ValueError("input object changed before publication")
        receipt = {
            "schema": "codex.hia.experimental-archive-stage.v1", "status": "written",
            "profile": args.profile, "kernel_receipt_sha256": emitter.receipt_sha256,
            "kernel_library_sha256": emitter.library_sha256,
            "kernel_source_sha256": emitter.source_sha256,
            "bridge_sha256": sha(Path(__file__).read_bytes()),
            "objects": [{"path": str(path.resolve()), "sha256": sha(raw), "bytes": len(raw)}
                        for path, raw in zip(args.object, inputs)],
            "archive_sha256": sha(result), "archive_bytes": len(result),
            "native_owner": "ELF admission, symbol extraction, GNU symbol index, headers, decimal fields, padding and copies",
            "host_owner": "Python packet framing, ctypes loader, sealed memfd and no-replace filesystem publication",
            "ar_invoked": False, "whole_native_delivery_qualified": False,
        }
        publish(args.output, result)
        publish(args.receipt, (json.dumps(receipt, indent=2, sort_keys=True) + "\n").encode())
        print(json.dumps({"archive": str(args.output), "sha256": sha(result), "bytes": len(result)}))
    finally:
        emitter.close()


if __name__ == "__main__":
    main()
