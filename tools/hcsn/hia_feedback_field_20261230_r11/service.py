"""Hash-bound Linux consumer of one frozen HIA feedback artifact.

The table is a sealed read-only mapping. The separate eight-byte output is never
aliased with it. This loader provides no compiler or numerical fallback.
"""
import ctypes
import fcntl
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import struct
import sys
import time

from reference import public_word

SCHEMA = "hepta.hcsn.financial-feedback.native-service.v1"
BACKEND = "b657c65daaf6932af8847853e0952514b5ea973421d827917ef54504b2f52e98"
SOURCE = "b99d24eae0b112d53f7a061853a1a8c4ef4c3db15c32e4c58ec72f2e12af583d"
FIELD = "46ec4550742de460dd28689e6c20b4f00cb79047e107956005bd9dfc71d195f6"
TABLE_BYTES = 26456
EXPORT = "financial_feedback_g64"
S = 2**58
HEADER = (int.from_bytes(bytes((72,67,70,66,81,53,56,1)), "little"),
          1,58,157,16*S,TABLE_BYTES,0,0)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class SealedBytes:
    """Actual bytes are copied once, sealed against writes, and mapped read-only."""

    def __init__(self, raw, name, map_readonly=False):
        self.fd, self.address, self.size = None, None, len(raw)
        require(isinstance(raw, bytes) and len(raw) > 0, "Nonempty immutable bytes")
        try:
            self.fd = os.memfd_create(name, os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
            view = memoryview(raw)
            while view:
                written = os.write(self.fd, view)
                require(written > 0, "Complete memfd write")
                view = view[written:]
            seals = (fcntl.F_SEAL_WRITE | fcntl.F_SEAL_GROW |
                     fcntl.F_SEAL_SHRINK | fcntl.F_SEAL_SEAL)
            fcntl.fcntl(self.fd, fcntl.F_ADD_SEALS, seals)
            require(fcntl.fcntl(self.fd, fcntl.F_GET_SEALS) & seals == seals,
                    "Actual immutable memfd seals")
            if map_readonly:
                self.libc = ctypes.CDLL(None, use_errno=True)
                self.libc.mmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t,
                                           ctypes.c_int, ctypes.c_int,
                                           ctypes.c_int, ctypes.c_long]
                self.libc.mmap.restype = ctypes.c_void_p
                self.libc.munmap.argtypes = [ctypes.c_void_p, ctypes.c_size_t]
                self.libc.munmap.restype = ctypes.c_int
                # Linux PROT_READ=1, MAP_PRIVATE=2; no writable table mapping.
                self.address = self.libc.mmap(None, self.size, 1, 2, self.fd, 0)
                require(self.address not in (None, ctypes.c_void_p(-1).value),
                        "Read-only table mmap failed")
        except BaseException:
            self.close()
            raise

    def close(self):
        if self.address not in (None, ctypes.c_void_p(-1).value):
            address, self.address = self.address, None
            if self.libc.munmap(address, self.size) != 0:
                raise OSError(ctypes.get_errno(), "munmap failed")
        if self.fd is not None:
            fd, self.fd = self.fd, None
            os.close(fd)


class ServiceFeedback:
    """Public inputs are finite real nonnegative values, including negative zero."""

    def __init__(self, directory, expected_manifest_sha256):
        started = time.perf_counter()
        self.table_memory = self.image_memory = None
        self.closed, self.calls_attempted, self.calls_completed = False, 0, 0
        self.last_call = None
        require(platform.system() == "Linux" and platform.machine() == "x86_64"
                and sys.byteorder == "little" and ctypes.sizeof(ctypes.c_void_p) == 8,
                "Linux x86-64 little-endian LP64 is required")
        try:
            directory = Path(directory).resolve(strict=True)
            manifest_raw = (directory/"SERVICE_BUILD.json").read_bytes()
            require(sha(manifest_raw) == expected_manifest_sha256, "Pinned build manifest")
            self.manifest = json.loads(manifest_raw)
            m = self.manifest
            require(m.get("schema") == SCHEMA and m.get("backend_sha256") == BACKEND
                    and m.get("source_sha256") == SOURCE and m.get("field_sha256") == FIELD
                    and m.get("table_bytes") == TABLE_BYTES and m.get("export") == EXPORT,
                    "Declared source, backend, field and ABI identities")
            require(m.get("core_admitted") is True and m.get("encoding_verified") is True
                    and m.get("planned_workload_complete") is True
                    and m.get("planned_cases") == 2 and m.get("accepted") is True,
                    "Actual build/admission/evaluation qualification required")
            source = (directory/"financial_feedback_g64.hepta").read_bytes()
            table = (directory/"FIELD_Q58.bin").read_bytes()
            image = (directory/"financial_feedback_g64.so").read_bytes()
            require(sha(source) == SOURCE and sha(table) == m["table_sha256"]
                    and sha(image) == m["native_sha256"], "Exact loaded source/table/image")
            require(len(table) == TABLE_BYTES and struct.unpack_from("<8Q", table) == HEADER,
                    "Complete compact table header")
            require(image[:6] == b"\x7fELF\x02\x01" and len(image) >= 64
                    and struct.unpack_from("<H", image, 18)[0] == 62,
                    "Actual little-endian ELF64 x86-64 image")
            for name, key in (("CONSTRUCTION.json", "construction_sha256"),
                              ("INDEPENDENT_CHECK.json", "independent_check_sha256"),
                              ("HIA_BUILD_RECEIPT.json", "build_receipt_sha256"),
                              ("HIA_CORE_RECEIPT.json", "core_verification_sha256"),
                              ("HIA_BINDING.json", "binding_sha256"),
                              ("WORKLOAD.json", "workload_sha256"),
                              ("PREPARATION_RESULTS.json", "preparation_results_sha256"),
                              ("PREPARATION_FINAL_RECEIPT.json", "preparation_final_receipt_sha256"),
                              ("HIA_ENCODING_RECEIPT.json", "encoding_receipt_sha256"),
                              ("HIA_EVALUATION_RECEIPT.json", "evaluation_receipt_sha256")):
                require(sha((directory/name).read_bytes()) == m[key], "Bound receipt: "+name)
            self.table_raw = table
            self.table_memory = SealedBytes(table, "hcsn-feedback-table", True)
            self.image_memory = SealedBytes(image, "hcsn-feedback-image")
            self.library = ctypes.CDLL("/proc/self/fd/"+str(self.image_memory.fd))
            self.function = getattr(self.library, EXPORT)
            self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64,
                                       ctypes.c_void_p, ctypes.c_uint64, ctypes.c_uint64]
            # Borrowed-buffer ABI: high 32 bits status, low 32 bits Core u32.
            self.function.restype = ctypes.c_uint64
            self.load_seconds = time.perf_counter()-started
        except BaseException:
            self.close()
            raise

    def word(self, word):
        require(not self.closed and type(word) is int and 0 <= word < 2**64,
                "Open consumer and u64 word required")
        decoded = struct.unpack("<d", struct.pack("<Q", word))[0]
        require(math.isfinite(decoded) and decoded >= 0, "Finite nonnegative binary64 word")
        output = (ctypes.c_ubyte*8)(*([165]*8))
        address = ctypes.addressof(output)
        table_address = self.table_memory.address
        require(address+8 <= table_address or table_address+TABLE_BYTES <= address,
                "Disjoint read-only table and output")
        self.calls_attempted += 1
        self.last_call = dict(input_word=str(word), state="inflight")
        packed = int(self.function(table_address, TABLE_BYTES, address, 8, word))
        self.calls_completed += 1
        self.last_call.update(state="returned", packed_abi_word=str(packed),
                              output_hex=bytes(output).hex())
        require(packed == 0, "Native returned nonzero ABI status or Core result")
        return struct.unpack("<Q", bytes(output))[0]

    def evaluate(self, x):
        word = public_word(x)
        return struct.unpack("<d", struct.pack("<Q", self.word(word)))[0]

    def close(self):
        self.closed = True
        errors = []
        for memory in (self.table_memory, self.image_memory):
            if memory is not None:
                try:
                    memory.close()
                except BaseException as exc:
                    errors.append(type(exc).__name__+": "+str(exc))
        if errors:
            raise RuntimeError("; ".join(errors))
