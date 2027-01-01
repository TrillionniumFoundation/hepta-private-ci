"""Explicit compile-only Typed workspace producer for the one-request worker.

The operator selects the three fixed HIA owners. Tool callers provide data,
not manifests or executable paths. Workspace admission and ELF production
retain separate raw bytes and identities; neither selection nor a build
receipt claims target execution or independent machine-code refinement.
"""
from __future__ import annotations

from contextlib import contextmanager
from contextvars import ContextVar
from dataclasses import dataclass, field
from hashlib import sha256
import json
import re

from .hia_arm64_scalar import _package_source_snapshot
from .hia_native_helpers import (
    native_helpers_identity, require_typed_workspace_composition,
    typed_workspace_composition_selected,
)

PROFILE = "hepta.hia.agent.typed-scalar-workspace-elf.v1"
IDENTITY_SCHEMA = "hepta.hia.agent.typed-scalar-workspace-producer.v1"
INSTALLED_BINDING_SCHEMA = "hepta.hia.typed-scalar-installed-source.v1"
INSTALLED_BUILD_SCHEMA = "hepta.hia.typed-scalar-module-installed-build.v1"
SOURCE_SCOPE = "installed-worker-and-three-typed-module-owners.v1"
MODULE_OBJECT_PROFILE = "hia.scalar-module-slots.v1-linux-x86_64"
TARGET = "x86_64-unknown-linux-gnu"
MAX_WORKSPACE_BYTES = 8 << 20
INPUT_FORMATS = ("core-workspace-json.v1", "module-workspace-json.v1")
_ACTIVE = ContextVar("hia_operator_typed_workspace_producer", default=None)


def _wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


@dataclass(frozen=True)
class TypedWorkspaceProducer:
    profile: str
    graph_manifest: str
    graph_manifest_sha256: str
    object_manifest: str
    object_manifest_sha256: str
    linker_manifest: str
    linker_manifest_sha256: str
    composition: object = field(default=None, init=False, repr=False, compare=False)
    _source_sha256: str = field(default="", init=False, repr=False, compare=False)

    def __post_init__(self):
        values = self._selection()
        if (any(type(value) is not str or not value for value in values)
                or self.profile != PROFILE
                or any(not _digest(values[index]) for index in (2, 4, 6))):
            raise ValueError("typed workspace producer requires its exact seven-field selection")
        binding = require_typed_workspace_composition(values)
        object.__setattr__(self, "composition", binding)
        object.__setattr__(self, "_source_sha256", _package_source_snapshot())
        self.check_selection()

    @property
    def codegen_backend(self):
        return "hia-native-typed-modules"

    def _selection(self):
        return (self.profile, self.graph_manifest, self.graph_manifest_sha256,
                self.object_manifest, self.object_manifest_sha256,
                self.linker_manifest, self.linker_manifest_sha256)

    def check_selection(self):
        # installation_manifest() calls backend_identity(); do not call it from
        # this selection check, description(), or backend_identity().
        from .hia_compiler_producer import selected_compiler_producer
        from .hia_hosted_scalar_producer import selected_hosted_scalar_producer
        current = require_typed_workspace_composition(self._selection())
        if (current is not self.composition or current.profile != PROFILE
                or self.profile != PROFILE
                or selected_compiler_producer() is not None
                or selected_hosted_scalar_producer() is not None
                or native_helpers_identity()
                or (_ACTIVE.get() is not None and _ACTIVE.get() is not self)):
            raise ValueError("typed workspace producer differs from its exclusive worker composition")
        if _package_source_snapshot() != self._source_sha256:
            raise ValueError("typed workspace installed Python source changed")
        current.check()

    def description(self):
        """Describe the selected owners; no graph, object, or linker entry runs."""
        self.check_selection()
        selected = self.composition.identity()
        return {
            "schema": IDENTITY_SCHEMA,
            "kind": "typed-scalar-workspace-elf",
            "profile": self.profile,
            "codegen_backend": self.codegen_backend,
            "administrator_selected": True,
            "workspace_schema": "hepta.hia.core-workspace.v1",
            "workspace_schemas": ["hepta.hia.core-workspace.v1", "hepta.hia.module-workspace.v1"],
            "candidate_import_formats": list(INPUT_FORMATS),
            "module_object_profile": MODULE_OBJECT_PROFILE,
            "source_scope": SOURCE_SCOPE,
            "target_triple": TARGET,
            "object_format": "elf",
            "output_kind": "executable",
            "lowering_selection": "canonical",
            "verification_claims": ["core_admission"],
            "native_images": selected["native_images"],
            "compiler_sha256": selected["compiler_sha256"],
            "source_snapshot_sha256": self._source_sha256,
            "selection_implies_native_entry": False,
            "selection_is_correctness_proof": False,
            "encoding_check_supported": False,
            "behavior_equivalence_supported": False,
            "lowering_refinement_supported": False,
            "evaluate_supported": False,
            "adopt_supported": False,
            "rollback_supported": False,
            "slot_invocation_supported": False,
            "generated_program_executed": False,
            "whole_worker_native": False,
        }

    def backend_identity(self, worker_source_sha256):
        if not _digest(worker_source_sha256):
            raise ValueError("an exact actual installed worker SHA256 is required")
        return sha256(_wire({
            "producer": self.description(),
            "worker_source_sha256": worker_source_sha256,
        })).hexdigest()

    def _check_current_request(self, raw, entry):
        self.check_selection()
        if _ACTIVE.get() is not self:
            raise ValueError("typed workspace entry requires the current selected producer")
        if type(raw) is not bytes or not 0 < len(raw) <= MAX_WORKSPACE_BYTES:
            raise ValueError("typed workspace exceeds the original 8 MiB input limit")
        if type(entry) is not str or not entry:
            raise ValueError("typed workspace requires an explicit entry symbol")

    def admit_workspace(self, raw: bytes, *, entry: str,
                        input_format: str = "core-workspace-json.v1"):
        """Call the fixed graph/Core admission path, with no object or linker."""
        self._check_current_request(raw, entry)
        if input_format == "core-workspace-json.v1":
            from .hia_scalar_modules import admit_installed_scalar_workspace as admit
        elif input_format == "module-workspace-json.v1":
            from .hia_installed_module_workspace import admit_installed_module_workspace as admit
        else:
            raise ValueError("the Typed producer requires an explicit supported workspace format")
        result = admit(raw, entry=entry)
        self._check_current_request(raw, entry)
        return result

    def build_workspace(self, raw: bytes, destination, *, entry: str,
                        expected_canonical_core: bytes,
                        input_format: str = "core-workspace-json.v1"):
        """Build a new unexecuted ELF only after a fresh exact Core comparison."""
        self._check_current_request(raw, entry)
        if type(expected_canonical_core) is not bytes or not expected_canonical_core:
            raise ValueError("typed workspace build requires the original canonical Core bytes")
        if input_format == "core-workspace-json.v1":
            from .hia_scalar_modules import build_installed_scalar_workspace as build
        elif input_format == "module-workspace-json.v1":
            from .hia_installed_module_workspace import build_installed_module_workspace as build
        else:
            raise ValueError("the Typed producer requires an explicit supported workspace format")
        path = build(
            raw, destination, entry=entry, expected_canonical_core=expected_canonical_core)
        self._check_current_request(raw, entry)
        return path


def selected_typed_workspace_producer():
    return _ACTIVE.get()


@contextmanager
def typed_workspace_producer_scope(profile=None, *, graph_manifest=None,
        graph_manifest_sha256=None, object_manifest=None, object_manifest_sha256=None,
        linker_manifest=None, linker_manifest_sha256=None):
    """Seven operator fields, all present or all omitted; no caller selection."""
    if _ACTIVE.get() is not None:
        raise ValueError("a typed workspace producer is already selected")
    fields = (graph_manifest, graph_manifest_sha256, object_manifest,
              object_manifest_sha256, linker_manifest, linker_manifest_sha256)
    if profile is None:
        if any(value is not None for value in fields):
            raise ValueError("typed workspace manifests require the explicit producer profile")
        if typed_workspace_composition_selected():
            raise ValueError("typed workspace owners require their matching producer profile")
        producer = None
    else:
        producer = TypedWorkspaceProducer(profile, *fields)
    token = _ACTIVE.set(producer)
    try:
        yield producer
        if producer is not None:
            producer.check_selection()
    finally:
        _ACTIVE.reset(token)
