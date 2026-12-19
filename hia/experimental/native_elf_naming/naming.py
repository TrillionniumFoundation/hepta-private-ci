"""Load only the exact experimental HIA kernel described by a bound receipt.

This module owns borrowed-buffer setup and receipt checks. ELF validation,
renaming and output bytes are implemented exclusively by normalize.hepta.
"""
import ctypes
import hashlib
import json
from pathlib import Path
import struct

from build_kernel import COMPILER_SHA256, REVISION

HERE = Path(__file__).resolve().parent
LIMIT = 1 << 20
INVALID, SHORT = 0xFFFFFFFF, 0xFFFFFFFE


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def packet(obj, name, profile):
    return struct.pack("<QQQQ", 1, profile, len(obj), len(name)) + name + obj


def unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError("duplicate receipt key: " + key)
        result[key] = value
    return result


class Kernel:
    def __init__(self, receipt_path, receipt_sha256):
        self.receipt_path = Path(receipt_path).resolve(strict=True)
        raw = self.receipt_path.read_bytes()
        if sha(raw) != receipt_sha256:
            raise ValueError("kernel receipt SHA256 differs")
        record = json.loads(raw, object_pairs_hook=unique)
        required = {
            "schema": "codex.hia.experimental-native-elf-naming-kernel.v1",
            "status": "built", "revision": REVISION, "compiler_sha256": COMPILER_SHA256,
            "source_sha256": sha((HERE / "normalize.hepta").read_bytes()),
            "contract_sha256": sha((HERE / "contract.json").read_bytes()),
            "build_driver_sha256": sha((HERE / "build_kernel.py").read_bytes()),
            "source_unchanged": True,
        }
        for field, expected in required.items():
            if type(record.get(field)) is not type(expected) or record[field] != expected:
                raise ValueError("kernel receipt mismatch: " + field)
        self.directory = self.receipt_path.parent
        self.library = self.directory / "native_elf_naming.so"
        self.object = self.directory / "native_elf_naming.o"
        if sha(self.library.read_bytes()) != record["library_sha256"]:
            raise ValueError("kernel library bytes differ")
        if sha(self.object.read_bytes()) != record["object_sha256"]:
            raise ValueError("kernel object bytes differ")
        if sha(Path(record["compiler_path"]).read_bytes()) != COMPILER_SHA256:
            raise ValueError("qualified B3 bytes differ")
        self.record = record
        self.handle = ctypes.CDLL(str(self.library))
        self.function = self.handle.f0
        self.function.restype = ctypes.c_uint64
        self.function.argtypes = [
            ctypes.c_void_p, ctypes.c_uint64, ctypes.c_void_p, ctypes.c_uint64,
            ctypes.c_void_p, ctypes.c_uint64,
        ]
