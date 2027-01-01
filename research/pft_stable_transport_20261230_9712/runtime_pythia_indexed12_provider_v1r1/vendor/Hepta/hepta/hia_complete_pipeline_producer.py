"""Operator-selected complete source pipeline for compile-only Agent requests.

Only actual raw cold/report, manifest and executable bytes from the same source
export bind this selection. A manifest is not a correctness proof. No selection,
admission or retained receipt invokes native code or authorizes generated code.
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from hashlib import sha256
import math
import os
from pathlib import Path
import re
import struct
import threading
import time

from .hia_native_helpers import _decode
from .hia_program_selfhost import _path, _read
from .hia_program_tools import bounded_json_wire

PROFILE = "hepta.hia.agent.complete-pipeline-source-object.v1"
SOURCE_SCOPE = "operator-pinned-source-export-complete-pipeline-object.v1"
IDENTITY_SCHEMA = "hepta.hia.agent.complete-pipeline-producer.v1"
BINDING_SCHEMA = "hepta.hia.agent.complete-pipeline-source-binding.v1"
ROOT = Path(__file__).resolve().parents[1]
MAX_INPUT_BYTES = 8 << 20
MAX_MANIFEST_BYTES = 1 << 20
MAX_COLD_BYTES = 1 << 20
FILE_LIMITS = {"core.o": 1 << 20, "workspace.receipt.json": 2 << 20}
COLD_CHECKS = frozenset({
    "export_manifest_matches_qualification", "isolated_python_without_site",
    "nested_full_qualification_pass", "nested_process_exit_zero", "no_ancestor_git_identity",
    "no_bytecode_cache_created", "no_inherited_home_or_python_cache",
    "no_inherited_seed_or_successor_images", "origin_hashes_preserved",
    "owned_process_tree_cleanup_confirmed", "source_export_hashes_preserved",
})
REQUIRED_SOURCES = frozenset({
    "hepta/hia_complete_pipeline_producer.py", "hepta/hia_complete_pipeline_agent.py",
    "hepta/hia_agent_service.py", "hepta/hia_agent_worker.py",
    "hepta/hia_agent_contract.py", "tests/test_hia_complete_pipeline_agent.py",
    "tools/run_hia_complete_pipeline_source_worker.py",
})
_ACTIVE = ContextVar("hia_operator_complete_pipeline_source_producer", default=None)


def _wire(value, maximum=MAX_INPUT_BYTES):
    return bounded_json_wire(value, maximum)


def _digest(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def _deadline(timeout_seconds):
    started = time.monotonic()
    if (type(timeout_seconds) not in (int, float)
            or not math.isfinite(timeout_seconds) or not 0 < timeout_seconds <= 20):
        raise ValueError("complete pipeline time must be finite and in (0,20] seconds")
    return started + timeout_seconds


def _remaining(deadline):
    remaining = deadline - time.monotonic()
    if remaining <= 0:
        raise TimeoutError("complete pipeline request preparation exhausted its received budget")
    return remaining


def _canonical_path(value):
    path = _path(value)
    if path.resolve(strict=True) != path:
        raise ValueError("complete pipeline requires an existing canonical nonsymlink path")
    return path


def _source_inputs(root):
    from . import hia_core_api  # bind the public API before checking loaded origins
    from . import hia_complete_pipeline_source as helper
    if root != ROOT or helper._source_root(root) != root:
        raise ValueError("complete pipeline requires its actual source export")
    helper._unselected()
    helper._pipeline(root)
    from tools import build_hia_core_workspace_pipeline as builder
    if (Path(builder.__file__).resolve() != root / "tools/build_hia_core_workspace_pipeline.py"
            or builder.ROOT != root):
        raise ValueError("complete pipeline builder uses another source export")
    sources = builder.current_sources()
    if (type(sources) is not dict or not REQUIRED_SOURCES <= sources.keys()
            or any(type(name) is not str or not _digest(value)
                   for name, value in sources.items())):
        raise ValueError("complete registered pipeline source authority is required")
    helper._loaded_source_binding(root, sources)
    return _wire(sources)


@dataclass(slots=True)
class _Lifetime:
    live: bool = True


@dataclass(frozen=True)
class PipelineAdmission:
    canonical_core: bytes
    workspace_raw: bytes
    context_raw: bytes
    source_binding_raw: bytes


@dataclass(frozen=True)
class CompletePipelineProducer:
    profile: str
    source_root: str
    manifest: str
    manifest_sha256: str
    cold_report: str
    cold_report_sha256: str
    _source_raw: bytes = field(default=b"", init=False, repr=False, compare=False)
    _snapshots: tuple = field(default=(), init=False, repr=False, compare=False)
    _owner: tuple = field(default=(), init=False, repr=False, compare=False)
    _lifetime: _Lifetime = field(default_factory=_Lifetime, init=False, repr=False, compare=False)

    def __post_init__(self):
        fields = (self.profile, self.source_root, self.manifest, self.manifest_sha256,
                  self.cold_report, self.cold_report_sha256)
        if (self.profile != PROFILE or any(type(value) is not str or not value for value in fields)
                or not _digest(self.manifest_sha256) or not _digest(self.cold_report_sha256)
                or _ACTIVE.get() is not None):
            raise ValueError("one explicit complete pipeline profile and all six fields are required")
        root = _canonical_path(self.source_root)
        source_raw = _source_inputs(root)
        from tools.build_hia_core_workspace_pipeline import SCHEMA, PROFILE as COLD_PROFILE, SOURCES, BUNDLE_LIMIT
        manifest = _read(_canonical_path(self.manifest), MAX_MANIFEST_BYTES)
        cold = _read(_canonical_path(self.cold_report), MAX_COLD_BYTES)
        if manifest.path == cold.path:
            raise ValueError("pipeline and original cold records must be distinct files")
        if (sha256(manifest.raw).hexdigest() != self.manifest_sha256
                or sha256(cold.raw).hexdigest() != self.cold_report_sha256):
            raise ValueError("complete original operator records differ from their independent SHA256")
        metadata, report, sources = _decode(manifest.raw), _decode(cold.raw), _decode(source_raw)
        images = metadata.get("image_sha256") if type(metadata) is dict else None
        if (type(metadata) is not dict or metadata.get("schema") != SCHEMA
                or metadata.get("status") != "NATIVE_WORKSPACE_PIPELINE_BUILT"
                or metadata.get("profile") != COLD_PROFILE
                or metadata.get("source_manifest") != sources
                or metadata.get("source_sha256") != {name: sources.get(name) for name in SOURCES}
                or metadata.get("executable_path") != "hia-workspace-compile"
                or metadata.get("mandatory_complete_primitive_Core_admission") is not True
                or metadata.get("cold_report_sha256") != self.cold_report_sha256
                or metadata.get("bundle_profile_bytes") != BUNDLE_LIMIT
                or type(images) is not dict
                or set(images) != {"workspace", "admission", "frontend", "packer", "compiler"}
                or any(not _digest(value) for value in images.values())):
            raise ValueError("complete pipeline source, manifest or component identity differs")
        if (type(report) is not dict or report.get("schema") != "hepta.hia.selfhost-cold-replay.v1"
                or report.get("status") != "COLD_SELFHOST_REPLAY_PASS"
                or type(report.get("returncode")) is not int or report["returncode"] != 0
                or report.get("profile") != COLD_PROFILE or report.get("source_manifest") != sources
                or type(report.get("checks")) is not dict or set(report["checks"]) != COLD_CHECKS
                or any(value is not True for value in report["checks"].values())
                or report.get("generation_sha256") != [images["compiler"]] * 3):
            raise ValueError("completed original matching-source cold qualification is required")
        executable = _read(_canonical_path(manifest.path.parent / "hia-workspace-compile"), BUNDLE_LIMIT)
        code = executable.raw
        if (not 64 <= len(code) <= BUNDLE_LIMIT
                or sha256(code).hexdigest() != metadata.get("executable_sha256")
                or code[:7] != b"\x7fELF\x02\x01\x01"
                or struct.unpack_from("<HH", code, 16) != (2, 62)):
            raise ValueError("complete pipeline executable bytes differ")
        object.__setattr__(self, "_source_raw", source_raw)
        object.__setattr__(self, "_snapshots", (
            (manifest, MAX_MANIFEST_BYTES), (cold, MAX_COLD_BYTES), (executable, BUNDLE_LIMIT)))
        object.__setattr__(self, "_owner", (os.getpid(), threading.get_ident()))
        self.check_selection()

    @property
    def codegen_backend(self):
        return "hia-native-complete-pipeline-source"

    def check_identity_preparation(self):
        """Reject stale owners and mixed helper routing before identity encoding.

        This does not attest source bytes or originals. backend_identity still
        obtains a fresh complete check after the worker identity is encoded.
        """
        if (not self._lifetime.live or self._owner != (os.getpid(), threading.get_ident())
                or (_ACTIVE.get() is not None and _ACTIVE.get() is not self)):
            raise ValueError("complete pipeline source, lifetime or process selection changed")
        from . import hia_complete_pipeline_source as helper
        helper._unselected()

    def check_selection(self):
        self.check_identity_preparation()
        if _source_inputs(Path(self.source_root)) != self._source_raw:
            raise ValueError("complete pipeline source, lifetime or process selection changed")
        for original, maximum in self._snapshots:
            if _read(original.path, maximum) != original:
                raise ValueError("complete pipeline original input custody changed")

    def source_binding(self):
        self.check_selection()
        manifest, cold, executable = (item[0] for item in self._snapshots)
        return {
            "schema": BINDING_SCHEMA, "profile": PROFILE, "source_scope": SOURCE_SCOPE,
            "source_root": self.source_root, "source_manifest": _decode(self._source_raw),
            "source_manifest_sha256": sha256(self._source_raw).hexdigest(),
            "manifest_sha256": sha256(manifest.raw).hexdigest(),
            "cold_report_sha256": sha256(cold.raw).hexdigest(),
            "executable_sha256": sha256(executable.raw).hexdigest(),
            "image_sha256": _decode(manifest.raw)["image_sha256"],
            "selection_implies_native_entry": False, "compiler_correctness_proved": False,
            "target_executed": False,
        }

    def originals(self):
        self.check_selection()
        manifest, cold, executable = (item[0] for item in self._snapshots)
        return {"operator-build.json": manifest.raw, "cold-report.json": cold.raw,
                "hia-workspace-compile": executable.raw, "source-manifest.json": self._source_raw}

    def description(self):
        binding = self.source_binding()
        return {
            "schema": IDENTITY_SCHEMA, "profile": PROFILE, "codegen_backend": self.codegen_backend,
            "administrator_selected": True, "source_export_required": True,
            "source_scope": SOURCE_SCOPE, "installed_worker_alias": False,
            "candidate_format": "core-json", "core_schemas": ["hepta.hia.program.v8"],
            "workspace_modules": 1, "output_kinds": ["object"],
            "source_binding": binding, "compile_only": True,
            "evaluate_supported": False, "adopt_supported": False, "rollback_supported": False,
            "target_executed": False, "machine_refinement_proved": False,
            "whole_native_delivery_qualified": False, "default_backend_changed": False,
            "MCP_transport_qualification_claimed": False,
        }

    def backend_identity(self, worker_source_sha256):
        if not _digest(worker_source_sha256):
            raise ValueError("actual worker source SHA256 is required")
        return sha256(_wire({"producer": self.description(),
                             "worker_source_sha256": worker_source_sha256})).hexdigest()

    def admit_core(self, raw, *, entry, timeout_seconds):
        deadline = _deadline(timeout_seconds)
        if type(raw) is not bytes or not 0 < len(raw) <= MAX_INPUT_BYTES:
            raise ValueError("complete pipeline accepts bounded immutable Core bytes")
        self.check_selection()
        if _ACTIVE.get() is not self:
            raise ValueError("complete pipeline requires its live explicit producer")
        from .hia_core_api import build_core_pipeline_object  # register the real public API origin
        from . import hia_complete_pipeline_source as helper
        from .hia_program import verify_program
        _remaining(deadline)
        checked = verify_program(raw)
        workspace, context = helper._frame_core(checked, Path(self.source_root), deadline)
        value = _decode(context)
        if type(entry) is not str or entry not in value["exports"]:
            raise ValueError("compile-only entry must name an actual admitted scalar export")
        binding = _wire(self.source_binding())
        helper._remaining(deadline)
        return PipelineAdmission(checked.canonical_bytes, workspace, context, binding)

    def build_core(self, raw, output, *, timeout_seconds):
        deadline = _deadline(timeout_seconds)
        self.check_selection()
        if _ACTIVE.get() is not self:
            raise ValueError("complete pipeline requires its live explicit producer")
        from .hia_core_api import build_core_pipeline_object
        # Deduct selection and import work from the received finite budget.
        # The unchanged public API then starts its <=20s absolute deadline
        # before lazy import. This is not an end-to-end MCP wall-time claim.
        result = build_core_pipeline_object(raw, output, source_root=self.source_root,
            manifest=self.manifest, manifest_sha256=self.manifest_sha256,
            timeout_seconds=_remaining(deadline))
        self.check_selection()
        _remaining(deadline)
        return result


def selected_complete_pipeline_producer():
    return _ACTIVE.get()


@contextmanager
def complete_pipeline_producer_scope(profile=None, *, source_root=None, manifest=None,
        manifest_sha256=None, cold_report=None, cold_report_sha256=None):
    if _ACTIVE.get() is not None:
        raise ValueError("a complete pipeline producer is already selected")
    fields = (source_root, manifest, manifest_sha256, cold_report, cold_report_sha256)
    if profile is None:
        if any(value is not None for value in fields):
            raise ValueError("complete pipeline fields require their explicit profile")
        selected = None
    else:
        selected = CompletePipelineProducer(profile, *fields)
    token = _ACTIVE.set(selected)
    try:
        yield selected
        if selected is not None:
            selected.check_selection()
    finally:
        if selected is not None:
            selected._lifetime.live = False
        _ACTIVE.reset(token)
