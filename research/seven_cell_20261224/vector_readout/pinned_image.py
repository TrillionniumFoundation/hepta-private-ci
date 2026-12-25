"""Linux research image owner: verify, seal, and load the same primary ELF bytes.

Selections are trusted host inputs, never authority obtained from a model request.
This closes primary-image pathname replacement, not the whole Python/libc runtime
identity or ordinary source/FinalUse admission. Loaded image owners live until
process exit; a bounded registry prevents fd-name reuse while dlopen retains code.
"""
import ctypes as ct
from dataclasses import dataclass
import fcntl
import hashlib
import os
from pathlib import Path
import platform
import re
import stat
import threading

from adapter import Readout
from signed_adapter import SignedReadout
from simplex_adapter import SimplexReadout

MAX_IMAGE_BYTES = 4 * 1024 * 1024
MAX_LOADED_IMAGES = 8
_LOAD_LOCK = threading.Lock()
_LOADED_IMAGES = {}
_IMAGE_RESERVATIONS = {}
# Linux x86-64 UAPI, independently checked against the installed fcntl.h.
# Some Python builds omit these names; kernel support is still checked below.
F_ADD_SEALS = 1033
F_GET_SEALS = 1034
F_SEAL_SEAL, F_SEAL_SHRINK, F_SEAL_GROW, F_SEAL_WRITE = 1, 2, 4, 8
_READERS = {"readout": Readout, "readout_signed": SignedReadout,
            "readout_simplex": SimplexReadout}


def _digest_selection(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value) or value == "0" * 64:
        raise ValueError("nonzero lowercase SHA256 host selection required")
    return value


def observed_process_image_sha256():
    """Observe only /proc/self/exe, not all interpreter or dynamic dependencies."""
    if platform.system() != "Linux" or platform.machine() != "x86_64" or ct.sizeof(ct.c_void_p) != 8:
        raise RuntimeError("pinned HIA research loader requires Linux x86-64")
    digest = hashlib.sha256()
    total = 0
    with open("/proc/self/exe", "rb") as source:
        if not stat.S_ISREG(os.fstat(source.fileno()).st_mode):
            raise ValueError("process image is not a regular file")
        for block in iter(lambda: source.read(1 << 20), b""):
            total += len(block)
            if total > 512 * 1024 * 1024:
                raise ValueError("process image exceeds the bounded profile")
            digest.update(block)
    if not total:
        raise ValueError("empty process image")
    return digest.hexdigest()


def _snapshot(path, expected):
    descriptor = os.open(os.fspath(path), os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(descriptor)
        if not stat.S_ISREG(before.st_mode) or not 1 <= before.st_size <= MAX_IMAGE_BYTES:
            raise ValueError("primary image must be a bounded nonempty regular file")
        chunks, total = [], 0
        while True:
            block = os.read(descriptor, min(65536, MAX_IMAGE_BYTES + 1 - total))
            if not block:
                break
            chunks.append(block)
            total += len(block)
            if total > MAX_IMAGE_BYTES:
                raise ValueError("primary image exceeded the size limit during read")
        after = os.fstat(descriptor)
    finally:
        os.close(descriptor)
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if identity(before) != identity(after) or total != before.st_size:
        raise ValueError("primary image changed while being read")
    raw = b"".join(chunks)
    if hashlib.sha256(raw).hexdigest() != expected:
        raise ValueError("primary image differs from independent host selection")
    if len(raw) < 64 or raw[:6] != b"\x7fELF\x02\x01" or raw[18:20] != b"\x3e\x00":
        raise ValueError("primary image is not little-endian ELF64 x86-64")
    return raw


@dataclass(frozen=True)
class _ImageOwner:
    descriptor: int
    library: object
    image_sha256: str
    image_bytes: int
    seals: int


def _load_snapshot(raw, expected):
    required = F_SEAL_SEAL | F_SEAL_SHRINK | F_SEAL_GROW | F_SEAL_WRITE
    if len(_IMAGE_RESERVATIONS) >= MAX_LOADED_IMAGES:
        raise RuntimeError("process image-owner capacity exhausted; no eviction")
    descriptor = os.memfd_create("hepta-hia-" + expected[:20], os.MFD_CLOEXEC | os.MFD_ALLOW_SEALING)
    try:
        at = 0
        while at < len(raw):
            written = os.write(descriptor, raw[at:])
            if written <= 0:
                raise OSError("zero-length primary image write")
            at += written
        fcntl.fcntl(descriptor, F_ADD_SEALS, required)
        actual = fcntl.fcntl(descriptor, F_GET_SEALS)
        if actual & required != required or os.fstat(descriptor).st_size != len(raw):
            raise RuntimeError("primary image sealing failed")
        if hashlib.sha256(os.pread(descriptor, len(raw), 0)).hexdigest() != expected:
            raise RuntimeError("sealed primary image differs from selected bytes")
        # After dlopen is attempted, retain this fd even on an exception: the
        # linker may already retain an object named by this fd path. Reservations
        # count against the same process-wide bound, including failed attempts.
        _IMAGE_RESERVATIONS[descriptor] = (expected, len(raw))
        library = ct.CDLL(f"/proc/self/fd/{descriptor}", mode=os.RTLD_NOW | os.RTLD_LOCAL)
        return _ImageOwner(descriptor, library, expected, len(raw), actual)
    except BaseException:
        if descriptor not in _IMAGE_RESERVATIONS:
            os.close(descriptor)
        raise


def _export_mapping(owner, function):
    """Reject a stale dlopen alias by observing the actual function mapping."""
    address = ct.cast(function, ct.c_void_p).value
    if not address:
        raise RuntimeError("native export has a null address")
    expected = os.fstat(owner.descriptor)
    with open("/proc/self/maps", "rb") as source:
        raw = source.read(4 * 1024 * 1024 + 1)
    if len(raw) > 4 * 1024 * 1024:
        raise RuntimeError("process mapping inventory exceeds the bounded profile")
    for line in raw.decode("utf-8", errors="surrogateescape").splitlines():
        fields = line.split(maxsplit=5)
        if len(fields) < 5:
            raise RuntimeError("invalid process mapping entry")
        low, high = (int(v, 16) for v in fields[0].split("-"))
        if low <= address < high:
            major, minor = (int(v, 16) for v in fields[3].split(":"))
            offset = int(fields[2], 16) + address - low
            if ("r" not in fields[1] or "x" not in fields[1] or "w" in fields[1]
                    or (major, minor) != (os.major(expected.st_dev), os.minor(expected.st_dev))
                    or int(fields[4]) != expected.st_ino
                    or not 0 <= offset < owner.image_bytes):
                raise RuntimeError("native export is not mapped from the owned sealed primary image")
            return offset
    raise RuntimeError("native export mapping was not observed")


def load_pinned_readout(path, *, selected_image_sha256, selected_process_image_sha256, export):
    """Bootstrap a readout with mandatory host pins and a process-lifetime owner.

    The caller still supplies the separately accepted source, parameter generation,
    compiler/build profile and execution authority. This function creates none.
    The live process and its Python/native dependencies are trusted. Pinning the
    primary ELF and /proc/self/exe is not complete-runtime attestation.
    """
    image_digest = _digest_selection(selected_image_sha256)
    process_digest = _digest_selection(selected_process_image_sha256)
    if export not in _READERS:
        raise ValueError("unsupported readout export")
    if observed_process_image_sha256() != process_digest:
        raise ValueError("process image differs from independent host selection")
    raw = _snapshot(path, image_digest)
    with _LOAD_LOCK:
        owner = _LOADED_IMAGES.get(image_digest)
        if owner is None:
            owner = _load_snapshot(raw, image_digest)
            # Retain even if later symbol selection fails: dlopen may keep code.
            # A live descriptor must never be recycled for another loaded image.
            _LOADED_IMAGES[image_digest] = owner
        function = getattr(owner.library, export)
        export_offset = _export_mapping(owner, function)
        function.argtypes = [ct.c_size_t] * 3 + [ct.c_void_p, ct.c_size_t] * 3
        function.restype = ct.c_uint64
    reader = object.__new__(_READERS[export])
    reader.path = Path(f"/proc/self/fd/{owner.descriptor}")
    reader.image_sha256 = owner.image_sha256
    reader._library = owner.library
    reader._call = function
    reader._image_owner = owner
    reader.calls = 0
    reader.image_observation = {
        "schema": "hepta.research.held-primary-image.v1",
        "primary_image_sha256": owner.image_sha256,
        "process_image_sha256": process_digest,
        "loader_file_sha256_at_bootstrap": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "primary_image_bytes": owner.image_bytes,
        "seals": owner.seals,
        "export": export,
        "platform": "linux-x86_64",
        "primary_image_loaded_from_owned_sealed_fd": True,
        "selected_export_mapping_matches_owned_image": True,
        "export_file_offset": export_offset,
        "owner_lifetime": "process; bounded registry; no unload or fd reuse",
        "whole_runtime_attested": False,
        "ordinary_source_or_final_use_granted": False,
    }
    return reader
