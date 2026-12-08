"""Acyclic estimator identities for the ordinary source-memory service.

Source reads inspect a quiescent checkout and detect observed path or file
changes. They are not a concurrent hostile-filesystem snapshot mechanism.
"""

import hashlib
import importlib
import importlib.machinery
import importlib.metadata
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import stat
import struct
import sys
import unicodedata

from .model_protocol import canonical, digest
from .source_key_memory import REPRESENTATIONS
from .source_memory_domain import assess_binding, legacy_binding, unknown_finite_contract
from .source_memory_domain.contracts import fields, sha256


PUBLIC_REQUEST = {
    "schema": "hepta.software-inference-request.v1",
    "validator": "software_service.validate_request",
    "request_fields": ["schema", "request_id", "candidates"],
    "candidate_count": 2, "candidate_fields": ["candidate_id", "view"],
    "view_schema": "hepta.software-view.v1",
    "view_fields": ["schema", "context", "specification", "source"],
    "contexts": ["numeric", "sequence", "text"],
    "text_length_characters": [1, 4096], "identifier_utf8_bytes": [1, 256],
    "identifier_min_codepoint": 32,
    "distinct": ["candidate_id", "canonical_view_sha256"],
    "shared": ["context", "specification"],
    "internal_task_id": "sha256(canonical(view)); never caller supplied",
}
SELECTION = {
    "known_raw_score": "(errors + 1) / (count + 2)",
    "unknown_or_rejected_raw_score": "(all_train_errors + 1) / (all_train_records + 2)",
    "winner": "argmin(raw_score, sha256(canonical(public_view)))",
    "eligible": "known key and not (0 < errors < count)",
    "calibration": "p=clip(score,1e-6,1-1e-6); z=slope*(log(p)-log1p(-p))+bias; stable sigmoid(z)",
    "proposal": "eligible and selected_risk <= 0.1; exact old select decision == propose_candidate",
    "fallback": "argmin(sha256(canonical(public_view))) for every other old select decision",
    "diagnostic_only": True, "native_authority": False,
}
THREAD_VARIABLES = ("OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS")


def _relative_source(name):
    path = PurePosixPath(name) if type(name) is str else None
    if (path is None or not name or len(name) > 1024 or "\\" in name or ":" in name
            or path.is_absolute() or any(part in ("", ".", "..") for part in name.split("/"))
            or path.as_posix() != name or not name.endswith(".py")):
        raise ValueError("normalized relative Python source path required")


def source_manifest(root=None):
    root = Path(__file__).parent if root is None else Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("ordinary source directory required")
    root = root.resolve(strict=True)
    sources = {}
    def unreadable(error):
        raise ValueError("unreadable source subtree") from error
    for directory, directories, files in os.walk(root, followlinks=False, onerror=unreadable):
        for name in directories:
            if (Path(directory)/name).is_symlink():
                raise ValueError("source subtree symlink refused")
        for name in sorted(files):
            if not name.endswith(".py"):
                continue
            path = Path(directory)/name
            relative = path.relative_to(root).as_posix()
            _relative_source(relative)
            before = path.lstat()
            if not stat.S_ISREG(before.st_mode) or before.st_nlink != 1 or path.is_symlink() or not path.resolve().is_relative_to(root):
                raise ValueError("ordinary in-root Python source required")
            if before.st_size > 16*1024*1024 or len(sources) >= 4096:
                raise ValueError("bounded source snapshot required")
            with path.open("rb") as stream:
                opened = os.fstat(stream.fileno())
                data = stream.read(16*1024*1024+1)
                closed = os.fstat(stream.fileno())
            after = path.lstat()
            identity = lambda s: (s.st_dev, s.st_ino, s.st_mode, s.st_nlink, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
            if (any(identity(value) != identity(before) for value in (opened, closed, after))
                    or len(data) != before.st_size or path.is_symlink() or not path.resolve().is_relative_to(root)):
                raise ValueError("source changed during snapshot")
            sources[relative] = hashlib.sha256(data).hexdigest()
    if not sources:
        raise ValueError("nonempty Python source snapshot required")
    return dict(sorted(sources.items()))


def _binary_identity(path):
    path = Path(path).resolve(strict=True)
    before = path.stat()
    if not stat.S_ISREG(before.st_mode) or before.st_size > 512*1024*1024:
        raise ValueError("bounded ordinary runtime binary required")
    checksum = hashlib.sha256()
    consumed = 0
    with path.open("rb") as stream:
        opened = os.fstat(stream.fileno())
        for block in iter(lambda: stream.read(1024*1024), b""):
            consumed += len(block)
            if consumed > 512*1024*1024:
                raise ValueError("runtime binary grew beyond snapshot bound")
            checksum.update(block)
        closed = os.fstat(stream.fileno())
    after = path.stat()
    identity = lambda s: (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if consumed != before.st_size or any(identity(value) != identity(before) for value in (opened, closed, after)):
        raise ValueError("runtime binary changed while hashing")
    return dict(kind="file", sha256=checksum.hexdigest())


def _module_identity(module):
    if getattr(module.__spec__, "origin", None) == "built-in":
        return dict(kind="built_in", sha256=None)
    path = getattr(module, "__file__", None)
    if path is None or not any(str(path).endswith(suffix) for suffix in importlib.machinery.EXTENSION_SUFFIXES):
        raise ValueError("native extension file or explicit built-in required")
    return _binary_identity(path)


def _thread_values(values):
    fields(values, THREAD_VARIABLES)
    for name, value in values.items():
        if value is None:
            continue
        if type(value) is not str:
            raise ValueError("thread environment must contain only integer values")
        parts = value.split(",") if name == "OMP_NUM_THREADS" else [value]
        if not 1 <= len(parts) <= 16 or any(re.fullmatch(r"[1-9][0-9]{0,4}", part) is None or int(part) > 65536 for part in parts):
            raise ValueError("bounded positive thread values required; paths are forbidden")
    return dict(values)


def runtime_identity():
    """Numerical/runtime semantics, excluding process, clock and local paths."""
    threads = _thread_values({name: os.environ.get(name) for name in THREAD_VARIABLES})
    import math
    try:
        numpy_core = importlib.import_module("numpy._core._multiarray_umath")
    except ModuleNotFoundError:
        numpy_core = importlib.import_module("numpy.core._multiarray_umath")
    return dict(schema="hepta.source-memory-runtime-semantics.recovery-v3",
                python=dict(implementation=sys.implementation.name, version=list(sys.version_info),
                            cache_tag=sys.implementation.cache_tag, compiler=platform.python_compiler()),
                platform=dict(system=platform.system(), machine=platform.machine(), byteorder=sys.byteorder,
                              pointer_bits=struct.calcsize("P")*8, libc=list(platform.libc_ver())),
                float=dict(radix=sys.float_info.radix, mant_dig=sys.float_info.mant_dig,
                           max_exp=sys.float_info.max_exp, min_exp=sys.float_info.min_exp,
                           rounds=sys.float_info.rounds),
                dependencies=dict(numpy=importlib.metadata.version("numpy")),
                unicode_database_version=unicodedata.unidata_version,
                binary_components=dict(python_executable=_binary_identity(sys.executable),
                                       math=_module_identity(math), numpy_multiarray_umath=_module_identity(numpy_core)),
                thread_environment=threads,
                arithmetic="Python exact integer counts and binary64 math.log/log1p/exp")


def describe_estimator(mode, checkpoint_sha256, saved, memory_snapshot, sources, runtime):
    """Descriptor -> legacy domain binding -> assessment; artifact comes later."""
    if mode not in REPRESENTATIONS or memory_snapshot != saved["memories"][mode] or memory_snapshot["mode"] != mode:
        raise ValueError("exact restored mode memory required")
    sha256(checkpoint_sha256)
    if hashlib.sha256((canonical(saved)+"\n").encode()).hexdigest() != checkpoint_sha256:
        raise ValueError("complete canonical frozen checkpoint including newline required")
    if type(sources) is not dict or not sources:
        raise ValueError("complete recursive source manifest required")
    for path, identity in sources.items():
        _relative_source(path)
        sha256(identity)
    fields(runtime, ("schema", "python", "platform", "float", "dependencies", "arithmetic",
                     "unicode_database_version", "binary_components", "thread_environment"))
    fields(runtime["python"], ("implementation", "version", "cache_tag", "compiler"))
    fields(runtime["platform"], ("system", "machine", "byteorder", "pointer_bits", "libc"))
    fields(runtime["float"], ("radix", "mant_dig", "max_exp", "min_exp", "rounds"))
    fields(runtime["dependencies"], ("numpy",))
    fields(runtime["binary_components"], ("python_executable", "math", "numpy_multiarray_umath"))
    for name, component in runtime["binary_components"].items():
        fields(component, ("kind", "sha256"))
        if component["kind"] == "file":
            sha256(component["sha256"])
        elif component["kind"] != "built_in" or component["sha256"] is not None or name == "python_executable":
            raise ValueError("exact runtime component identity required")
    _thread_values(runtime["thread_environment"])
    if (runtime["schema"] != "hepta.source-memory-runtime-semantics.recovery-v3"
            or type(runtime["unicode_database_version"]) is not str
            or re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", runtime["unicode_database_version"]) is None):
        raise ValueError("registered runtime semantics required")
    descriptor = dict(schema="hepta.source-memory-estimator.recovery-v2", mode=mode,
                      checkpoint_sha256=checkpoint_sha256,
                      memory_snapshot_canonical_sha256=digest(memory_snapshot),
                      calibration_mapping_canonical_sha256=digest(saved["calibration"]),
                      recursive_source_manifest_canonical_sha256=digest(sources),
                      runtime_semantics_canonical_sha256=digest(runtime),
                      public_request_schema=json.loads(canonical(PUBLIC_REQUEST)),
                      selection=json.loads(canonical(SELECTION)))
    identity = digest(descriptor)
    binding = legacy_binding(checkpoint_sha256, identity, saved["calibration"], saved["original_training_sha256"])
    target = unknown_finite_contract()
    return dict(descriptor=descriptor, descriptor_sha256=identity, binding=binding,
                assessment=assess_binding(binding, target), public_target=target)
