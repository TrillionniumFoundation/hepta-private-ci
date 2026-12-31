"""Create an inactive F32 safetensors candidate through the qualified HIA kernel.

Only source identity at recorded check instants is established. This is not a
production compare-and-swap operation or an active-model adoption mechanism.
The Python host is trusted; four loader modules are pinned, not the whole runtime.
"""
import ctypes
import hashlib
import json
import math
import os
from pathlib import Path
import stat
import struct
import sys
import uuid

MAX_ARTIFACT_BYTES = 16 * 1024 * 1024
CHUNK_BYTES = 65536
F32_ENTRY = "wsp_f32_replace_chunk_v1"
F32_ELF_SHA = "dac003e48fabbb9baadf8b779c57036a0f430ba6870e5f8712c98867e016f435"
F32_WRAPPER_SHA = "2592f6b7be87bc57ee28985d52c26d4cc44eb7a366300a5c19e6b3693efc4b61"
RUNTIME_HELPER_SHA = "5272138b666396a22d839532ab8ca8315b490cecbb6c59920e29efd6e9687285"
RUNTIME_MANIFEST_SHA = "e036c6a863ba6a389b33412e18e8a9868619d7403686c34ec46091fbb7fc0586"


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


class FileChangedError(ValueError):
    """A source changed or no longer matches the recorded identity."""


class PublicationUncertainError(RuntimeError):
    """Publication may have occurred; reconcile the retained intent before retry."""

    def __init__(self, recovery):
        self.recovery = recovery
        self.candidate_sha256 = recovery["candidate_sha256"]
        self.path = recovery["path"]
        self.stage = recovery["stage"]
        super().__init__("publication uncertain: digest=%s path=%s stage=%s" %
                         (self.candidate_sha256, self.path, self.stage))


def _stamp(info):
    return (info.st_dev, info.st_ino, info.st_mode, info.st_size,
            info.st_mtime_ns, info.st_ctime_ns)


def _bounded_read(path, limit=MAX_ARTIFACT_BYTES):
    """Read a regular non-symlink leaf, at most limit+1 bytes, checking identity."""
    flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK
    fd = os.open(path, flags)
    try:
        before = os.fstat(fd)
        if not stat.S_ISREG(before.st_mode):
            raise ValueError("input is not a regular file")
        if before.st_size > limit:
            raise ValueError("input exceeds the declared size limit before reading")
        chunks, count = [], 0
        while count <= limit:
            chunk = os.read(fd, min(65536, limit + 1 - count))
            if not chunk:
                break
            chunks.append(chunk)
            count += len(chunk)
        after = os.fstat(fd)
        named = os.stat(path, follow_symlinks=False)
        if _stamp(before) != _stamp(after) or _stamp(before) != _stamp(named):
            raise FileChangedError("input changed during bounded read")
        if count != before.st_size:
            raise FileChangedError("input extent changed during bounded read")
        if count > limit:
            raise ValueError("input exceeded the declared size limit while reading")
        return b"".join(chunks), _stamp(before)
    finally:
        os.close(fd)


def _source_check(path, expected_sha, expected_stamp=None):
    raw, stamp = _bounded_read(path)
    if sha(raw) != expected_sha or (expected_stamp is not None and stamp != expected_stamp):
        raise FileChangedError("source identity differs at a recorded check")
    return raw, stamp


def _finite_f32(raw, label):
    if len(raw) % 4 or any((word & 0x7f800000) == 0x7f800000
                           for (word,) in struct.iter_unpack("<I", raw)):
        raise ValueError(label + " contains a non-finite or partial F32 word")


def _require_f32_native(native):
    """Reject the wrong kernel/ABI before publication, under a trusted Python host."""
    module = sys.modules.get(type(native).__module__)
    if module is None or type(native) is not getattr(module, "NativeF32Chunks", None):
        raise TypeError("a qualified NativeF32Chunks instance is required")
    raw, _ = _bounded_read(Path(module.__file__), 65536)
    if sha(raw) != F32_WRAPPER_SHA:
        raise ValueError("F32 wrapper source identity differs")
    if module.ENTRY != F32_ENTRY or module.PARAMS != ["readbuf"] * 3 + ["mutbuf", "usize", "usize"]:
        raise ValueError("F32 entry or buffer ABI differs")
    function = getattr(native, "_function", None)
    if getattr(native, "_loader", None) is None or function is None:
        raise RuntimeError("qualified F32 native context is not open")
    if (not isinstance(function, ctypes._CFuncPtr) or function.__name__ != F32_ENTRY
            or function.argtypes != [ctypes.c_void_p, ctypes.c_uint64] * 4 + [ctypes.c_uint64] * 2
            or function.restype is not ctypes.c_uint64):
        raise ValueError("actual native function has a different F32 entry or ABI")
    elf, _ = _bounded_read(native.elf_path)
    if sha(elf) != F32_ELF_SHA or module.ELF_SHA256 != F32_ELF_SHA:
        raise ValueError("F32 ELF identity differs")
    helper = sys.modules.get(module.load_qualified_runtime.__module__)
    if helper is None:
        raise ValueError("qualified runtime identity helper is absent")
    helper_path = Path(helper.__file__)
    helper_raw, _ = _bounded_read(helper_path, 65536)
    manifest_raw, _ = _bounded_read(helper_path.parent / "RUNTIME_DEPENDENCIES.v2.json", 65536)
    if sha(helper_raw) != RUNTIME_HELPER_SHA or sha(manifest_raw) != RUNTIME_MANIFEST_SHA:
        raise ValueError("runtime helper or dependency manifest identity differs")
    evidence = native.runtime_identity
    if (not isinstance(evidence, dict) or evidence.get("manifest_sha256") != RUNTIME_MANIFEST_SHA
            or evidence.get("pre_import_files_verified") is not True
            or evidence.get("post_import_origins_and_files_verified") is not True):
        raise ValueError("qualified loader identity evidence is absent")
    compiler = Path(native.compiler_root).resolve()
    if Path(evidence["compiler_root"]).resolve() != compiler:
        raise ValueError("native loader compiler identity differs")
    for row in json.loads(manifest_raw)["modules"]:
        expected = (compiler / row["relative_path"]).resolve()
        imported = sys.modules.get(row["module"])
        if imported is None or Path(imported.__file__).resolve() != expected:
            raise ValueError("actual imported loader dependency origin differs")
        current, _ = _bounded_read(expected)
        if sha(current) != row["sha256"]:
            raise ValueError("actual imported loader dependency source differs")
    return {"entry": F32_ENTRY, "elf_sha256": F32_ELF_SHA,
            "wrapper_sha256": F32_WRAPPER_SHA, "runtime_manifest_sha256": RUNTIME_MANIFEST_SHA,
            "word_bytes": 4, "abi": "hepta.hia.agent.borrowed-byte-snapshots.v1",
            "all_runtime_dependencies_closed": False}


def _complete_receipts(native, start, old, replacement):
    rows = native.receipts[start:]
    offsets = list(range(0, len(old), CHUNK_BYTES)) or [0]
    if len(rows) != len(offsets):
        raise ValueError("native receipts do not completely cover the tensor")
    for receipt, offset in zip(rows, offsets):
        end = min(offset + CHUNK_BYTES, len(old))
        required = {"schema": "hepta.wsp.chunk-receipt.v2", "native_call": True,
                    "runtime_dependency_manifest_sha256": RUNTIME_MANIFEST_SHA,
                    "elf_sha256": F32_ELF_SHA, "start_word": offset // 4,
                    "word_count": (end - offset) // 4, "total_words": len(old) // 4,
                    "abi_status": 0, "core_status": 1, "full_owner_checks_passed": True,
                    "source_sha256": sha(old[offset:end]), "expected_sha256": sha(old[offset:end]),
                    "replacement_sha256": sha(replacement[offset:end])}
        if not isinstance(receipt, dict) or any(receipt.get(key) != value for key, value in required.items()):
            raise ValueError("native receipt identity, extent, status or content differs")
    return json.loads(json.dumps(rows, allow_nan=False))


def _sync_directory(path):
    fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY | os.O_CLOEXEC | os.O_NOFOLLOW)
    try:
        os.fsync(fd)
    finally:
        os.close(fd)


def _write_new(path, raw):
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_CLOEXEC, 0o600)
    with os.fdopen(fd, "wb") as handle:
        handle.write(raw)
        handle.flush()
        os.fchmod(handle.fileno(), 0o400)
        os.fsync(handle.fileno())


def _write_json(path, value):
    _write_new(path, (json.dumps(value, indent=2, sort_keys=True, allow_nan=False) + "\n").encode())


def f32_layout(raw):
    """Validate this bounded all-F32 adapter format without executing a loader."""
    if not 8 <= len(raw) <= MAX_ARTIFACT_BYTES:
        raise ValueError("adapter size outside the declared bounded format")
    size = struct.unpack("<Q", raw[:8])[0]
    if size > 65536 or size > len(raw) - 8:
        raise ValueError("invalid safetensors header size")

    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError("duplicate safetensors header key")
            result[key] = value
        return result

    header = json.loads(raw[8:8 + size], object_pairs_hook=unique)
    if not isinstance(header, dict):
        raise ValueError("safetensors header must be an object")
    layout = {}
    for key, spec in header.items():
        if key == "__metadata__":
            if not isinstance(spec, dict) or any(type(v) is not str for v in spec.values()):
                raise ValueError("invalid metadata")
            continue
        if not isinstance(spec, dict) or spec.get("dtype") != "F32":
            raise ValueError("this adapter path supports F32 tensors only")
        shape, bounds = spec.get("shape"), spec.get("data_offsets")
        if not isinstance(shape, list) or any(type(d) is not int or d < 0 for d in shape):
            raise ValueError("invalid tensor shape")
        if not isinstance(bounds, list) or len(bounds) != 2:
            raise ValueError("invalid tensor bounds")
        lo, hi = bounds
        if any(type(v) is not int for v in bounds) or not 0 <= lo <= hi <= len(raw) - 8 - size:
            raise ValueError("tensor bounds exceed data extent")
        if hi - lo != 4 * math.prod(shape) or lo % 4:
            raise ValueError("F32 extent differs from shape")
        layout[key] = {"shape": shape, "begin": 8 + size + lo, "end": 8 + size + hi}
    cursor = 8 + size
    for spec in sorted(layout.values(), key=lambda item: (item["begin"], item["end"])):
        if spec["begin"] != cursor:
            raise ValueError("tensor overlap or unclaimed data")
        cursor = spec["end"]
    if cursor != len(raw):
        raise ValueError("trailing unclaimed data")
    return layout


def publish_inactive_f32(source, expected_source_sha, tensor, replacement, native, output):
    """Create an inactive candidate, retaining intent and pending files permanently.

    Any exception after starting writes becomes PublicationUncertainError and
    carries digest/path/stage. The caller must reconcile, never infer no publish.
    Source equality means only the explicitly recorded observation instants.
    """
    binding = _require_f32_native(native)
    source, output = Path(source).absolute(), Path(output).absolute()
    before, initial_stamp = _source_check(source, expected_source_sha)
    layout = f32_layout(before)
    if tensor not in layout:
        raise ValueError("requested tensor is absent")
    spec = layout[tensor]
    lo, hi = spec["begin"], spec["end"]
    if type(replacement) is not bytes or len(replacement) != hi - lo:
        raise ValueError("replacement shape differs")
    for name, extent in layout.items():
        _finite_f32(memoryview(before)[extent["begin"]:extent["end"]], "source tensor " + name)
    _finite_f32(replacement, "replacement")
    if type(native.receipts) is not list:
        raise TypeError("native receipt log must be a list")
    receipt_start = len(native.receipts)
    old = before[lo:hi]
    verified = native.replace_tensor(old, old, replacement)
    receipts = _complete_receipts(native, receipt_start, old, replacement)
    if type(verified) is not bytes or verified != replacement:
        raise ValueError("native verified bytes differ from the requested replacement")
    _finite_f32(verified, "native output")
    candidate = before[:lo] + verified + before[hi:]
    f32_layout(candidate)
    if candidate[:lo] != before[:lo] or candidate[hi:] != before[hi:]:
        raise RuntimeError("bytes outside the declared tensor changed")
    _, pre_stamp = _source_check(source, expected_source_sha, initial_stamp)
    digest = sha(candidate)
    pending = output / (digest + ".pending")
    destination = output / (digest + ".safetensors")
    intent_path = output / (digest + ".intent.json")
    receipt_path = output / (digest + ".receipt.json")
    intent = {"schema": "hepta.wsp.inactive-f32-intent.v2",
              "candidate_sha256": digest, "path": str(destination), "pending_path": str(pending),
              "source_path": str(source), "source_sha256": expected_source_sha,
              "changed_tensor": tensor, "shape": spec["shape"],
              "native_binding": binding, "native_receipts": receipts,
              "publication_outcome": "unknown_until_receipt_or_reconciliation",
              "production_adoption": False}
    stage = "create_output_directory"
    try:
        output.mkdir(parents=True, exist_ok=True)
        stage = "write_intent"
        _write_json(intent_path, intent)
        stage = "intent_directory_fsync"
        _sync_directory(output)
        stage = "write_pending"
        _write_new(pending, candidate)
        readback, _ = _bounded_read(pending)
        if sha(readback) != digest:
            raise RuntimeError("pending candidate readback identity differs")
        stage = "pending_directory_fsync"
        _sync_directory(output)
        stage = "candidate_link"
        os.link(pending, destination)
        stage = "candidate_directory_fsync"
        _sync_directory(output)
        stage = "postpublication_source_check"
        _, post_stamp = _source_check(source, expected_source_sha, initial_stamp)
        stage = "candidate_readback"
        readback, _ = _bounded_read(destination)
        if sha(readback) != digest:
            raise RuntimeError("published candidate readback identity differs")
        receipt = {"schema": "hepta.wsp.inactive-f32-artifact.v2", "path": str(destination),
                   "source_sha256": expected_source_sha, "candidate_sha256": digest,
                   "changed_tensor": tensor, "shape": spec["shape"],
                   "native_binding": binding, "native_receipts": receipts,
                   "native_receipts_cover_tensor": True, "all_f32_values_finite": True,
                   "outside_tensor_bytes_unchanged": True, "intent_path": str(intent_path),
                   "pending_path": str(pending), "receipt_path": str(receipt_path),
                   "source_checks": {"initial": initial_stamp, "prepublication": pre_stamp,
                                     "postpublication": post_stamp},
                   "source_identity_scope": "equal_at_recorded_checkpoints_only",
                   "production_cas": False, "production_adoption": False, "active_pointer_writes": 0}
        stage = "write_receipt"
        _write_json(receipt_path, receipt)
        stage = "receipt_directory_fsync"
        _sync_directory(output)
        return receipt
    except Exception as error:
        recovery = {"schema": "hepta.wsp.inactive-f32-publication-uncertain.v2",
                    "candidate_sha256": digest, "path": str(destination), "stage": stage,
                    "pending_path": str(pending), "intent_path": str(intent_path),
                    "receipt_path": str(receipt_path), "source_path": str(source),
                    "source_sha256": expected_source_sha, "cause_type": type(error).__name__,
                    "cause": str(error), "safe_to_assume_unpublished": False,
                    "production_adoption": False, "active_pointer_writes": 0}
        recovery_path = output / (digest + ".recovery." + uuid.uuid4().hex + ".json")
        recovery["recovery_path"] = str(recovery_path)
        try:
            _write_json(recovery_path, recovery)
            _sync_directory(output)
        except Exception as recovery_error:
            recovery["recovery_record_error"] = type(recovery_error).__name__ + ": " + str(recovery_error)
        raise PublicationUncertainError(recovery) from error
