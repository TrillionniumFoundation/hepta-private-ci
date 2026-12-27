"""Real multi-center native dispatch reusing the unchanged v1 F64 guards."""
import ctypes
import hashlib
import json
import os
from pathlib import Path
import platform
import struct
import sys
import time

V1 = Path(__file__).resolve().parent.parent/"prefilter_v1"
raw_manifest = (V1/"SOURCE_MANIFEST.json").read_bytes()
if hashlib.sha256(raw_manifest).hexdigest() != "80e435e7df427e2bb7b6c55831568fcdcd988deb4645125f0dc4907b2ffeff13":
    raise ValueError("v1 source manifest changed")
for name, expected in json.loads(raw_manifest)["files"].items():
    raw = (V1/name).read_bytes()
    if len(raw) != expected["bytes"] or hashlib.sha256(raw).hexdigest() != expected["sha256"]:
        raise ValueError("v1 dependency changed: "+name)
sys.path.insert(0, str(V1))
from prefilter import ConservativePrefilter, NativeGate128


class BatchNativeGate33(NativeGate128):
    """Same C argument shape; the last i64 is count, not a scalar radius."""

    def __init__(self, artifact, expected_sha256):
        self.fd, self.error, self.function, self.artifact_sha256 = None, None, None, None
        self.calls_started = self.calls_completed = 0
        started = time.perf_counter()
        try:
            if sys.platform != "linux" or platform.machine() != "x86_64" or sys.byteorder != "little":
                raise RuntimeError("qualified Linux x86_64 little-endian profile required")
            import fcntl
            raw = Path(artifact).read_bytes()
            self.artifact_sha256 = hashlib.sha256(raw).hexdigest()
            if self.artifact_sha256 != expected_sha256:
                raise ValueError("batch artifact identity mismatch")
            self.fd = os.memfd_create("pft-prefilter-gate33", os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
            if os.write(self.fd, raw) != len(raw):
                raise OSError("batch native image write incomplete")
            fcntl.fcntl(self.fd, fcntl.F_ADD_SEALS, fcntl.F_SEAL_GROW | fcntl.F_SEAL_SHRINK |
                        fcntl.F_SEAL_WRITE | fcntl.F_SEAL_SEAL)
            self.library = ctypes.CDLL("/proc/self/fd/"+str(self.fd))
            self.function = self.library.pft_gate33
            self.function.argtypes = [ctypes.c_void_p, ctypes.c_uint64, ctypes.c_void_p,
                                      ctypes.c_uint64, ctypes.c_int64]
            self.function.restype = ctypes.c_uint64
            self.libc = ctypes.CDLL(None)
            self.libc.fegetround.argtypes = []
            self.libc.fegetround.restype = ctypes.c_int
        except Exception as error:
            self.error = type(error).__name__+": "+str(error)
            self.function = None
            if self.fd is not None:
                os.close(self.fd)
                self.fd = None
        self.load_wall_seconds = time.perf_counter()-started

    def evaluate(self, query_bytes, record_bytes, count):
        if (self.function is None or len(query_bytes) != 256 or type(count) is not int
                or not 1 <= count <= 33 or len(record_bytes) != 264*count):
            raise ValueError("batch native call contract rejected")
        query = ctypes.create_string_buffer(query_bytes, 256)
        records = ctypes.create_string_buffer(record_bytes, len(record_bytes))
        self.calls_started += 1
        result = int(self.function(query, 256, records, len(record_bytes), count))
        self.calls_completed += 1
        return result


class BatchConservativePrefilter(ConservativePrefilter):
    """Reuse every v1 guard/fallback; change only its private dispatch payload.

    The inherited row loop now iterates one (records, count) entry per query.
    metadata['thresholds'] retains all mathematical cell thresholds. No old
    field, v1 source, installed runtime or native artifact is changed.
    """

    def __init__(self, field, protected_f32, native):
        super().__init__(field, protected_f32, native)
        if self.disabled_reason is not None:
            return
        started = time.perf_counter()
        cells = len(self.center_bytes)
        records = b"".join(center+struct.pack("<Q", threshold)
                           for center, threshold in zip(self.center_bytes, self.thresholds))
        self.center_bytes = (records,)
        self.thresholds = (cells,)
        self.metadata.update(dispatch="one real gate33 native call per visited query",
                             record_stride_bytes=264, record_bytes=len(records),
                             mathematical_thresholds_preserved_in_metadata=True)
        self.prepare_wall_seconds += time.perf_counter()-started
