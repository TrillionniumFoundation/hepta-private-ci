"""Explicit pinned native helpers for the one-request MCP worker.

This is executable-code custody, not a proof of the selected HIA programs.
The operator pins the whole bundle. Callers cannot select paths or images.
The hosted worker, journal and transport retain their existing responsibilities.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
import importlib
import json
import os
from pathlib import Path
import re
import stat
import threading

SCHEMA = "hepta.hia.native-helpers.v1"
TARGET = "linux-x86_64-lp64"
ABI = "hia-byte-six-argument-v1"
MAX_BUNDLE_BYTES = 65536
MAX_MANIFEST_BYTES = 16384
MAX_IMAGE_BYTES = 1 << 20
MAX_SOURCE_BYTES = 8 << 20

# Only single-image contracts with the existing six-argument byte ABI.
# Multi-image and external executable contracts need a separate custody closure.
HELPERS = {
    "HEPTA_HIA_ASSEMBLY_RENDERER_MANIFEST": ("hia_assembly_renderer_native", "NativeAssemblyRenderer"),
    "HEPTA_HIA_ASSEMBLY_CORE_MANIFEST": ("hia_assembly_core_native", "NativeAssemblyCoreFrontend"),
    "HEPTA_HIA_WORKER_REQUEST_MANIFEST": ("hia_worker_request_native", "NativeWorkerRequest"),
    "HEPTA_HIA_AGENT_IDENTITY_MANIFEST": ("hia_agent_identity_native", "NativeAgentIdentity"),
    "HEPTA_HIA_AGENT_SNAPSHOT_MANIFEST": ("hia_agent_snapshot_native", "NativeAgentSnapshot"),
    "HEPTA_HIA_AGENT_DATA_JSON_MANIFEST": ("hia_agent_data_json_native", "NativeAgentDataJson"),
    "HEPTA_HIA_AGENT_BINARY64_MANIFEST": ("hia_agent_binary64_native", "NativeAgentBinary64"),
    "HEPTA_HIA_AGENT_BINARY64_FORMAT_MANIFEST": ("hia_agent_binary64_format_native", "NativeAgentBinary64Format"),
    "HEPTA_HIA_AGENT_SLICE_MANIFEST": ("hia_agent_slice_native", "NativeAgentSlice"),
    "HEPTA_HIA_JSON_PREFLIGHT_MANIFEST": ("hia_json_preflight_native", "NativeJsonPreflight"),
    "HEPTA_HIA_JSON_DECODE_MANIFEST": ("hia_json_decode_native", "NativeJsonDecoder"),
    "HEPTA_HIA_JSON_CANONICAL_MANIFEST": ("hia_json_canonical_native", "NativeJsonCanonicalizer"),
    "HEPTA_HIA_SHA256_MANIFEST": ("hia_sha256_native", "NativeSha256"),
    "HEPTA_HIA_SHA256_STREAM_MANIFEST": ("hia_sha256_stream_native", "NativeSha256Stream"),
    "HEPTA_HIA_CAPABILITY_RENAMING_MANIFEST": ("hia_capability_renaming_native", "NativeCapabilityRenaming"),
    "HEPTA_HIA_FUNCTION_SHAPE_MANIFEST": ("hia_function_shape_native", "NativeFunctionShape"),
    "HEPTA_HIA_INSTRUCTION_POLICY_MANIFEST": ("hia_instruction_policy_native", "NativeInstructionPolicy"),
    "HEPTA_HIA_PROGRAM_SHAPE_MANIFEST": ("hia_program_shape_native", "NativeProgramShape"),
    "HEPTA_HIA_CORE_ADMISSION_MANIFEST": ("hia_core_admission_native", "NativeCoreAdmission"),
    "HEPTA_HIA_CORE_PATCH_MANIFEST": ("hia_core_patch_native", "NativeCorePatch"),
    "HEPTA_HIA_TASK_HELPERS_MANIFEST": ("hia_task_helpers_native", "NativeTaskHelpers"),
    "HEPTA_HIA_AGENT_JOURNAL_MANIFEST": ("hia_agent_journal_native", "NativeAgentJournal"),
    "HEPTA_HIA_EXECUTION_BUDGET_MANIFEST": ("hia_execution_budget_native", "NativeExecutionBudgetImage"),
    "HEPTA_HIA_CANDIDATE_BUDGET_MANIFEST": ("hia_candidate_budget_native", "NativeCandidateBudgetImage"),
    "HEPTA_HIA_SLOT_LEDGER_MANIFEST": ("hia_slot_ledger_native", "NativeSlotLedger"),
    "HEPTA_HIA_SLOT_RESULT_MANIFEST": ("hia_slot_result_native", "NativeSlotResult"),
    "HEPTA_HIA_RETIREMENT_STATE_MANIFEST": ("hia_retirement_state_native", "NativeRetirementImage"),
    "HEPTA_HIA_OWNED_LEASE_TRANSITION_MANIFEST": ("hia_owned_lease_transition_native", "NativeOwnedLeaseTransition"),
}
# The ordinary CLI and Agent use different methods on the same patch image.
# Admit only these named views of its captured bytes, never arbitrary subclasses
# or a factory chosen by a manifest. All views retain exact four-part cache keys.
FACTORY_VIEWS = {
    "HEPTA_HIA_CORE_PATCH_MANIFEST": (
        ("hia_agent_candidate_native", "NativeAgentCandidatePatch"),
    ),
}
_ACTIVE = None
_SCOPE_LOCK = threading.Lock()
_SCOPE_OWNER = None
_SCHEDULER_BUILD = None
_ARM64_OBJECT_BINDING = None
_ARM64_OBJECT_BUILD = None
_CORE_ARM64_BINDING = None
_CORE_ARM64_BUILD = None
_TYPED_WORKSPACE_BINDING = None
_TYPED_WORKSPACE_BUILD = None


def native_helpers_scope_active():
    """Pure presence query; no owner check, file read, mapping or native entry.

    A hosted-only caller can conservatively refuse every helper scope, including
    an empty worker scope and an in-progress construction. This is an observation,
    not an acquired lock or protection from concurrent selection changes.
    """
    return (_SCOPE_LOCK.locked() or any(value is not None for value in (
        _SCOPE_OWNER, _ACTIVE, _SCHEDULER_BUILD,
        _ARM64_OBJECT_BINDING, _ARM64_OBJECT_BUILD,
        _CORE_ARM64_BINDING, _CORE_ARM64_BUILD,
        _TYPED_WORKSPACE_BINDING, _TYPED_WORKSPACE_BUILD,
    )))


def _digest(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def _path(value, parent=None):
    if type(value) is not str or not value or any(ord(c) < 32 for c in value):
        raise ValueError("native helper path must be explicit text without control characters")
    path = Path(value)
    if ".." in path.parts or (not path.is_absolute() and parent is None):
        raise ValueError("native helper path must be absolute or relative to its pinned manifest")
    return path if path.is_absolute() else parent / path


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise ValueError("duplicate native helper manifest field")
        result[key] = value
    return result


def _decode(raw):
    def reject_constant(_value):
        raise ValueError("nonfinite native helper manifest value")
    return json.loads(raw, object_pairs_hook=_pairs, parse_constant=reject_constant)


@dataclass(frozen=True)
class _Snapshot:
    path: Path
    raw: bytes
    identity: tuple


def _read(path, limit):
    fd = os.open(path, os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        before = os.fstat(stream.fileno())
        if (not stat.S_ISREG(before.st_mode) or before.st_nlink != 1
                or before.st_uid not in (0, os.getuid()) or before.st_mode & 0o022
                or not 0 < before.st_size <= limit):
            raise ValueError("native helper input must be an owned bounded ordinary file")
        raw = stream.read(limit + 1)
        after = os.fstat(stream.fileno())
    fields = ("st_dev", "st_ino", "st_size", "st_mtime_ns", "st_ctime_ns", "st_mode", "st_uid", "st_nlink")
    identity = tuple(getattr(before, name) for name in fields)
    if len(raw) != before.st_size or identity != tuple(getattr(after, name) for name in fields):
        raise ValueError("native helper input changed while being read")
    return _Snapshot(path, raw, identity)



def check_native_scheduling_scope(owner=None, *, engine=None, constructing=False,
                                  host_scheduler=False, observing=False):
    """The existing v1/v2 worker pins do not register these five schedulers.

    Keep standalone explicit scheduling unchanged. A worker scope must refuse
    unsupported scheduling before mapping, pool execution or foreign effects,
    not merely discover an extra selector at terminal attestation. The separately
    registered worker-report/wire companions use their existing v2 custody.
    """
    _check_scope_owner()
    bound = getattr(owner, '_worker_scheduling_binding', None)
    if bound is not None and (bound is not _ACTIVE or _SCOPE_OWNER is None):
        raise ValueError('native scheduling owner belongs to its original worker scope')
    if _SCOPE_OWNER is not None:
        if constructing and _SCHEDULER_BUILD is not None:
            binding, selected = _SCHEDULER_BUILD
            binding.check_owner()
            if owner is selected and owner is not None:
                return
        if not constructing and _ACTIVE is not None:
            check = getattr(_ACTIVE, 'check_scheduling', None)
            if check is not None and owner is not None:
                check(owner, engine=engine, host_scheduler=host_scheduler,
                      observing=observing)
                return
        raise ValueError('native scheduling bundle is outside the pinned worker bundle')


def pinned_scheduling(manifest_path, kind, namespace):
    """Only the v3 administrator capsule registers these five fixed owners."""
    _check_scope_owner()
    if _SCOPE_OWNER is None:
        return None
    lookup = getattr(_ACTIVE, 'scheduling_owner', None)
    if lookup is None:
        raise ValueError('native scheduling bundle is outside the pinned worker bundle')
    return lookup(manifest_path, kind, namespace)


def _manifest_environment():
    return {key: value for key, value in os.environ.items()
            if key.startswith("HEPTA_HIA_") and key.endswith("_MANIFEST")}


def _selectors():
    return {key: value for key, value in _manifest_environment().items() if value}


def _check_scope_owner():
    if _SCOPE_OWNER is not None and _SCOPE_OWNER != (os.getpid(), threading.get_ident()):
        raise ValueError("native helper worker scope belongs to its original process and thread")


def artifact_store_binding(manifest_path, operation):
    """Only v4 may select the separate artifact executable inside a worker."""
    _check_scope_owner()
    if _SCOPE_OWNER is None:
        return None
    from .hia_worker_artifact_bundle import NativeWorkerArtifactBinding, OPERATIONS
    if type(_ACTIVE) is not NativeWorkerArtifactBinding or operation not in OPERATIONS:
        raise ValueError("artifact store executable is outside the pinned worker bundle")
    _ACTIVE.check_artifact_store(manifest_path)
    return _ACTIVE


class NativeHelpersBinding:
    def __init__(self, path, expected_sha256):
        self.owner = (os.getpid(), threading.get_ident())
        if not _digest(expected_sha256):
            raise ValueError("an exact native helper bundle SHA256 is required")
        bundle = _read(_path(path), MAX_BUNDLE_BYTES)
        if sha256(bundle.raw).hexdigest() != expected_sha256:
            raise ValueError("native helper bundle identity mismatch")
        value = _decode(bundle.raw)
        if (type(value) is not dict or set(value) != {"schema", "target", "abi", "helpers"}
                or value["schema"] != SCHEMA or value["target"] != TARGET or value["abi"] != ABI
                or type(value["helpers"]) is not list or not 1 <= len(value["helpers"]) <= len(HELPERS)):
            raise ValueError("unsupported native helper bundle schema, target or ABI")
        self.sha256 = expected_sha256
        self.snapshots = [(bundle, MAX_BUNDLE_BYTES)]
        self.selections = {}
        self.images = {}
        entries = {}
        for entry in value["helpers"]:
            if (type(entry) is not dict or set(entry) != {"selector", "manifest_path", "manifest_sha256"}
                    or type(entry["selector"]) is not str or entry["selector"] not in HELPERS
                    or entry["selector"] in entries or not _digest(entry["manifest_sha256"])):
                raise ValueError("unknown, duplicate or unpinned native helper selection")
            entries[entry["selector"]] = (_path(entry["manifest_path"], bundle.path.parent), entry["manifest_sha256"])
        # Refuse an incomplete transitive executable set before importing any
        # selected adapter or creating any executable mapping.
        if ("HEPTA_HIA_SLOT_RESULT_MANIFEST" in entries
                and "HEPTA_HIA_SLOT_LEDGER_MANIFEST" not in entries):
            raise ValueError("native slot result requires its native ledger helper")
        patch_entry = entries.get("HEPTA_HIA_CORE_PATCH_MANIFEST")
        admission_entry = entries.get("HEPTA_HIA_CORE_ADMISSION_MANIFEST")
        if patch_entry is not None and (admission_entry is None
                or admission_entry[0].resolve(strict=True) !=
                patch_entry[0].resolve(strict=True).parent / "admission-manifest.json"):
            raise ValueError("native Core patch requires its exact adjacent admission helper")
        for selector, (manifest_path, manifest_sha256) in entries.items():
            manifest = _read(manifest_path, MAX_MANIFEST_BYTES)
            if sha256(manifest.raw).hexdigest() != manifest_sha256:
                raise ValueError("native helper manifest identity mismatch")
            record = _decode(manifest.raw)
            module_name, factory_name = HELPERS[selector]
            module = importlib.import_module("." + module_name, __package__)
            factory = getattr(module, factory_name)
            if (type(record) is not dict or set(record) != {
                    "schema", "source_sha256", "image_path", "image_sha256", "compiler_sha256"}
                    or record["schema"] != module.SCHEMA
                    or any(not _digest(record[key]) for key in ("source_sha256", "image_sha256", "compiler_sha256"))):
                raise ValueError("native helper manifest does not match its selected contract")
            source = _read(module.SOURCE, MAX_SOURCE_BYTES)
            image = _read(_path(record["image_path"], manifest_path.parent), MAX_IMAGE_BYTES)
            if sha256(source.raw).hexdigest() != record["source_sha256"]:
                raise ValueError("native helper source identity mismatch")
            if sha256(image.raw).hexdigest() != record["image_sha256"]:
                raise ValueError("native helper executable identity mismatch")
            factories = [factory]
            for view_module_name, view_factory_name in FACTORY_VIEWS.get(selector, ()):
                view_module = importlib.import_module("." + view_module_name, __package__)
                if (view_module.SOURCE.resolve(strict=True) != module.SOURCE.resolve(strict=True)
                        or view_module.SCHEMA != module.SCHEMA):
                    raise ValueError("native helper factory view identity differs from its captured image")
                factories.append(getattr(view_module, view_factory_name))
            keys = [(str(manifest_path.resolve(strict=True)),
                     str(module.SOURCE.resolve(strict=True)), module.SCHEMA, view)
                    for view in factories]
            if len(set(keys)) != len(keys) or any(key in self.images for key in keys):
                raise ValueError("duplicate native helper image binding")
            # Every declared view is checked before its first executable mapping.
            # Both factories receive the same captured, hash-verified bytes.
            for key, view in zip(keys, factories):
                selected = view(image.raw, record["image_sha256"])
                # Metadata belongs to the captured bytes used for this mapping,
                # including when the worker later retrieves its pinned image.
                selected.admitted_source_sha256 = record["source_sha256"]
                selected.admitted_manifest_sha256 = manifest_sha256
                self.images[key] = selected
            self.selections[selector] = str(manifest_path)
            self.snapshots.extend(((manifest, MAX_MANIFEST_BYTES), (source, MAX_SOURCE_BYTES), (image, MAX_IMAGE_BYTES)))
        self.check_files()

    def check_owner(self):
        if self.owner != (os.getpid(), threading.get_ident()):
            raise ValueError("native helper binding belongs to its original process and thread")

    def check_files(self):
        self.check_owner()
        for original, limit in self.snapshots:
            if _read(original.path, limit) != original:
                raise ValueError("native helper inputs changed; observe the original operation")

    def check(self):
        self.check_owner()
        if _selectors() != self.selections:
            raise ValueError("native helper selection changed; observe the original operation")
        self.check_files()


class _Arm64ObjectOwnerBinding:
    """Two fixed operator-selected byte owners, not an ambient helper bundle."""

    def __init__(self, selection):
        global _ARM64_OBJECT_BUILD
        if (type(selection) is not tuple or len(selection) != 5
                or any(type(value) is not str or not value for value in selection)
                or selection[0] != 'hepta.hia.program.arm64-scalar-hia-lowering-object.v1'
                or not _digest(selection[2]) or not _digest(selection[4])):
            raise ValueError("native ARM64 worker owner requires its exact five-field selection")
        if _SCOPE_OWNER != (os.getpid(), threading.get_ident()) or _ACTIVE is not None:
            raise ValueError("native ARM64 owner requires its exclusive original worker scope")
        paths = (_path(selection[1]), _path(selection[3]))
        if paths[0].resolve() == paths[1].resolve():
            raise ValueError("duplicate native ARM64 owner manifest")
        from . import hia_arm64_scalar_lowering_native as lowering
        from . import hia_arm64_object_container_native as container
        roles = (
            (lowering, lowering.Arm64ScalarLoweringSelection, lowering.NativeArm64ScalarLowering,
             paths[0], selection[2], 'lowering'),
            (container, container.Arm64ObjectContainerSelection, container.NativeArm64ObjectContainer,
             paths[1], selection[4], 'container'),
        )
        self.owner = (os.getpid(), threading.get_ident())
        self.selections = []
        self.images = {}
        for module, select, factory, path, pin, attribute in roles:
            key = (str(path.resolve(strict=True)), str(module.SOURCE.resolve(strict=True)),
                   module.SCHEMA, factory)
            if key in self.images or _ARM64_OBJECT_BUILD is not None:
                raise ValueError("duplicate or nested native ARM64 owner construction")
            # Only this fixed Selection may cross the existing loader once.
            # Its unchanged admission checks manifest, source, image and custody.
            _ARM64_OBJECT_BUILD = (key, pin)
            try:
                selected = select(str(path), pin)
                if _ARM64_OBJECT_BUILD is not None:
                    raise ValueError("native ARM64 owner did not use its registered loader")
            finally:
                _ARM64_OBJECT_BUILD = None
            image = getattr(selected, attribute)
            identity = dict(selected.identity)
            if (type(image) is not factory or image.image_sha256 != identity['image_sha256']
                    or image.admitted_source_sha256 != identity['source_sha256']):
                raise ValueError("native ARM64 mapped owner identity differs")
            self.selections.append(selected)
            self.images[key] = image
        if len(self.images) != 2:
            raise ValueError("both native ARM64 owners are required")
        self.check()

    def check(self):
        if self.owner != (os.getpid(), threading.get_ident()) or _SCOPE_OWNER != self.owner:
            raise ValueError("native ARM64 owner belongs to its original process and thread")
        if _ACTIVE is not None or _selectors():
            raise ValueError("native ARM64 owner cannot mix helper or ambient selections")
        for selected in self.selections:
            selected.check()
        if (dict(self.selections[0].identity)['compiler_sha256']
                != dict(self.selections[1].identity)['compiler_sha256']):
            raise ValueError("native ARM64 owners require the same compiler SHA256")


class _TypedWorkspaceOwnerBinding:
    """Three fixed installed Typed roles within the original worker scope."""

    PROFILE = 'hepta.hia.agent.typed-scalar-workspace-elf.v1'

    def __init__(self, selection):
        global _TYPED_WORKSPACE_BUILD
        if (type(selection) is not tuple or len(selection) != 7
                or any(type(value) is not str or not value for value in selection)
                or selection[0] != self.PROFILE
                or any(not _digest(selection[index]) for index in (2, 4, 6))):
            raise ValueError("typed workspace owner requires its exact seven-field selection")
        if (_SCOPE_OWNER != (os.getpid(), threading.get_ident()) or _ACTIVE is not None
                or _ARM64_OBJECT_BINDING is not None or _ARM64_OBJECT_BUILD is not None
                or _CORE_ARM64_BINDING is not None or _CORE_ARM64_BUILD is not None
                or _TYPED_WORKSPACE_BINDING is not None or _TYPED_WORKSPACE_BUILD is not None
                or _manifest_environment()):
            raise ValueError("typed workspace owner requires its exclusive original worker scope")
        from .hia_producer_scope_state import COMPILER_PRODUCER, HOSTED_SCALAR_PRODUCER
        if (COMPILER_PRODUCER.get() is not None
                or HOSTED_SCALAR_PRODUCER.get() is not None):
            raise ValueError("typed workspace owners cannot mix other producer selections")
        from . import hia_scalar_module_object_native as module
        paths = tuple(_path(selection[index]) for index in (1, 3, 5))
        if len({path.resolve(strict=True) for path in paths}) != 3:
            raise ValueError("duplicate typed workspace owner manifest")
        roles = (
            ('graph', module.GRAPH_SOURCE, module.GRAPH_SCHEMA, module.NativeCoreModuleGraph,
             paths[0], selection[2]),
            ('object', module.SOURCE, module.SCHEMA, module.NativeScalarModuleObject,
             paths[1], selection[4]),
            ('linker', module.LINK_SOURCE, module.LINK_SCHEMA, module.NativeModuleElfLinker,
             paths[2], selection[6]),
        )
        self.owner = (os.getpid(), threading.get_ident())
        self.profile = self.PROFILE
        self.selection = selection
        self._selection_snapshot = selection
        self._manifest_snapshots = []
        compiler_shas = set()
        # The complete pairing is read before any fixed image is constructed.
        for _role, _source, schema, _factory, path, pin in roles:
            captured = _read(path, MAX_MANIFEST_BYTES)
            record = _decode(captured.raw)
            if (sha256(captured.raw).hexdigest() != pin or type(record) is not dict
                    or set(record) != {"schema", "source_sha256", "image_path",
                                       "image_sha256", "compiler_sha256"}
                    or record["schema"] != schema
                    or any(not _digest(record[name])
                           for name in ("source_sha256", "image_sha256", "compiler_sha256"))):
                raise ValueError("typed workspace owner manifest identity differs")
            compiler_shas.add(record["compiler_sha256"])
            self._manifest_snapshots.append(captured)
        if len(compiler_shas) != 1:
            raise ValueError("all three typed workspace owners require the same compiler SHA256")
        self.compiler_sha256 = compiler_shas.pop()
        self._manifest_snapshots = tuple(self._manifest_snapshots)
        selected_roles = []
        self.images = {}
        fixed_rows = []
        for role, source, schema, factory, path, pin in roles:
            key = (str(path.resolve(strict=True)), str(source.resolve(strict=True)), schema, factory)
            if key in self.images or _TYPED_WORKSPACE_BUILD is not None:
                raise ValueError("duplicate or nested typed workspace owner construction")
            _TYPED_WORKSPACE_BUILD = (key, pin)
            try:
                selected = module.ModuleImageSelection(role, str(path), pin)
                if _TYPED_WORKSPACE_BUILD is not None:
                    raise ValueError("typed workspace owner did not use its registered loader")
            finally:
                _TYPED_WORKSPACE_BUILD = None
            image, identity = selected.native, dict(selected.identity)
            if (type(selected) is not module.ModuleImageSelection or type(image) is not factory
                    or identity["role"] != role or identity["schema"] != schema
                    or identity["host"] != "linux-x86_64-lp64"
                    or identity["manifest_path"] != key[0] or identity["manifest_sha256"] != pin
                    or image.image_sha256 != identity["image_sha256"]
                    or image.admitted_source_sha256 != identity["source_sha256"]
                    or identity["compiler_sha256"] != self.compiler_sha256):
                raise ValueError("typed workspace mapped owner identity differs")
            selected_roles.append(selected)
            self.images[key] = image
            fixed_rows.append((key, selected, selected.identity, image, factory))
        self.selections = tuple(selected_roles)
        self._fixed_rows = tuple(fixed_rows)
        self._fixed_compiler_sha256 = self.compiler_sha256
        if len(self.images) != 3:
            raise ValueError("all three typed workspace owners are required")
        self.check()

    def check(self):
        from .hia_producer_scope_state import COMPILER_PRODUCER, HOSTED_SCALAR_PRODUCER
        if self.owner != (os.getpid(), threading.get_ident()) or _SCOPE_OWNER != self.owner:
            raise ValueError("typed workspace owner belongs to its original process and thread")
        if (_ACTIVE is not None or _ARM64_OBJECT_BINDING is not None
                or _ARM64_OBJECT_BUILD is not None or _CORE_ARM64_BINDING is not None
                or _CORE_ARM64_BUILD is not None or _TYPED_WORKSPACE_BUILD is not None
                or (_TYPED_WORKSPACE_BINDING is not None and _TYPED_WORKSPACE_BINDING is not self)
                or _manifest_environment()
                or COMPILER_PRODUCER.get() is not None
                or HOSTED_SCALAR_PRODUCER.get() is not None):
            raise ValueError("typed workspace owner cannot mix other or ambient selections")
        if (self.profile != self.PROFILE or self.selection != self._selection_snapshot
                or self.compiler_sha256 != self._fixed_compiler_sha256
                or type(self.selections) is not tuple or len(self.selections) != 3
                or len(self.images) != 3):
            raise ValueError("typed workspace owner selection structure changed")
        for before in self._manifest_snapshots:
            if _read(before.path, MAX_MANIFEST_BYTES) != before:
                raise ValueError("typed workspace owner manifest changed")
        for current, (key, original, identity, image, factory) in zip(
                self.selections, self._fixed_rows, strict=True):
            if (current is not original or current.identity != identity or current.native is not image
                    or self.images.get(key) is not image or type(image) is not factory):
                raise ValueError("typed workspace owner routing changed")
            current.check()
            current_identity = dict(current.identity)
            if (current_identity["compiler_sha256"] != self.compiler_sha256
                    or image.image_sha256 != current_identity["image_sha256"]
                    or image.admitted_source_sha256 != current_identity["source_sha256"]):
                raise ValueError("typed workspace owner identity changed")

    def identity(self):
        self.check()
        return {
            "typed_scalar_workspace_profile": self.profile,
            "native_images": [dict(selected.identity) for selected in self.selections],
            "compiler_sha256": self.compiler_sha256,
        }


def typed_workspace_composition_selected():
    if _TYPED_WORKSPACE_BINDING is None and _TYPED_WORKSPACE_BUILD is None:
        return False
    _check_scope_owner()
    if _TYPED_WORKSPACE_BINDING is not None:
        _TYPED_WORKSPACE_BINDING.check()
    return True


def require_typed_workspace_composition(selection=None):
    """Return the current fixed binding, never a caller-provided image object."""
    _check_scope_owner()
    if _TYPED_WORKSPACE_BINDING is None:
        raise ValueError("the explicit typed workspace composition is not selected")
    _TYPED_WORKSPACE_BINDING.check()
    if selection is not None and selection != _TYPED_WORKSPACE_BINDING.selection:
        raise ValueError("typed workspace producer differs from its worker composition")
    return _TYPED_WORKSPACE_BINDING


@dataclass(frozen=True)
class _CoreAdmissionCheckpoint:
    binding: object
    sequence: int


class _CoreArm64ObjectOwnerBinding:
    """Closed v2 three-owner or explicit v3 six-owner composition."""

    PROFILE = 'hepta.hia.program.arm64-scalar-hia-lowering-object.v2'
    JSON_PROFILE = 'hepta.hia.program.arm64-scalar-hia-lowering-object.v3'

    def __init__(self, selection):
        global _CORE_ARM64_BUILD
        json_profile = (type(selection) is tuple and bool(selection)
                        and selection[0] == self.JSON_PROFILE)
        if json_profile:
            if (len(selection) != 13
                    or any(type(value) is not str or not value for value in selection)
                    or any(not _digest(selection[index]) for index in (2, 4, 6, 8, 10, 12))):
                raise ValueError("native Core JSON ARM64 composition requires all thirteen fields")
        elif (type(selection) is not tuple or len(selection) != 7
                or any(type(value) is not str or not value for value in selection)
                or selection[0] != self.PROFILE
                or any(not _digest(selection[index]) for index in (2, 4, 6))):
            raise ValueError("native Core ARM64 composition requires its exact seven-field selection")
        self.profile = selection[0]
        expected_owners = 6 if json_profile else 3
        if (_SCOPE_OWNER != (os.getpid(), threading.get_ident()) or _ACTIVE is not None
                or _ARM64_OBJECT_BINDING is not None or _manifest_environment()):
            raise ValueError("native Core ARM64 composition requires its exclusive original worker scope")
        from . import hia_core_admission_native as admission
        from . import hia_arm64_scalar_lowering_native as lowering
        from . import hia_arm64_object_container_native as container
        paths = tuple(_path(selection[index])
                      for index in ((5, 1, 3, 7, 9, 11) if json_profile else (5, 1, 3)))
        if len({path.resolve() for path in paths}) != expected_owners:
            raise ValueError("duplicate native Core ARM64 owner manifest")
        roles = (
            (admission, admission.CoreAdmissionSelection, admission.NativeCoreAdmission,
             paths[0], selection[6], 'admission', 'core_admission_identity'),
            (lowering, lowering.Arm64ScalarLoweringSelection, lowering.NativeArm64ScalarLowering,
             paths[1], selection[2], 'lowering', 'lowering_identity'),
            (container, container.Arm64ObjectContainerSelection, container.NativeArm64ObjectContainer,
             paths[2], selection[4], 'container', 'container_identity'),
        )
        if json_profile:
            from . import hia_json_decode_native as decoder
            from . import hia_json_canonical_native as canonicalizer
            from . import hia_arm64_scalar_packet_native as packet
            from .hia_core_json_intake_native import (
                CoreJsonDecoderSelection, CoreJsonCanonicalSelection,
            )
            roles += (
                (decoder, CoreJsonDecoderSelection, decoder.NativeJsonDecoder,
                 paths[3], selection[8], 'decoder', 'json_decode_identity'),
                (canonicalizer, CoreJsonCanonicalSelection, canonicalizer.NativeJsonCanonicalizer,
                 paths[4], selection[10], 'canonicalizer', 'json_canonical_identity'),
                (packet, packet.Arm64ScalarPacketSelection, packet.NativeArm64ScalarPacket,
                 paths[5], selection[12], 'packet', 'packet_identity'),
            )
        self.owner = (os.getpid(), threading.get_ident())
        self.selection = selection
        self.selections = []
        self.images = {}
        self._manifest_snapshots = []
        compiler_shas = set()
        # Admit the complete compiler pairing before constructing any image.
        for module, _select, _factory, path, pin, _attribute, _role in roles:
            captured = _read(path, MAX_MANIFEST_BYTES)
            record = _decode(captured.raw)
            if (sha256(captured.raw).hexdigest() != pin or type(record) is not dict
                    or set(record) != {"schema", "source_sha256", "image_path",
                                       "image_sha256", "compiler_sha256"}
                    or record["schema"] != module.SCHEMA
                    or any(not _digest(record[name])
                           for name in ("source_sha256", "image_sha256", "compiler_sha256"))):
                raise ValueError("native Core ARM64 owner manifest identity differs")
            compiler_shas.add(record["compiler_sha256"])
            self._manifest_snapshots.append(captured)
        if len(compiler_shas) != 1:
            raise ValueError("all six native Core ARM64 owners require the same compiler SHA256"
                             if json_profile else
                             "all three native Core ARM64 owners require the same compiler SHA256")
        self.compiler_sha256 = compiler_shas.pop()
        for module, select, factory, path, pin, attribute, role in roles:
            key = (str(path.resolve(strict=True)), str(module.SOURCE.resolve(strict=True)),
                   module.SCHEMA, factory)
            if key in self.images or _CORE_ARM64_BUILD is not None:
                raise ValueError("duplicate or nested native Core ARM64 owner construction")
            _CORE_ARM64_BUILD = (key, pin)
            try:
                selected = select(str(path), pin)
                if _CORE_ARM64_BUILD is not None:
                    raise ValueError("native Core ARM64 owner did not use its registered loader")
            finally:
                _CORE_ARM64_BUILD = None
            image = getattr(selected, attribute)
            identity = dict(selected.identity)
            if (type(image) is not factory or image.image_sha256 != identity["image_sha256"]
                    or image.admitted_source_sha256 != identity["source_sha256"]
                    or identity["compiler_sha256"] != self.compiler_sha256):
                raise ValueError("native Core ARM64 mapped owner identity differs")
            self.selections.append((role, selected))
            self.images[key] = image
        if len(self.images) != expected_owners:
            raise ValueError("all six native Core ARM64 owners are required" if json_profile
                             else "all three native Core ARM64 owners are required")
        from uuid import uuid4
        self._observation_scope = uuid4().hex
        self._admission_sequence = 0
        self._last_admission = None
        self._json_intake_sequence = 0
        self._json_intake = None
        self.check()

    def check(self):
        if self.owner != (os.getpid(), threading.get_ident()) or _SCOPE_OWNER != self.owner:
            raise ValueError("native Core ARM64 composition belongs to its original process and thread")
        if (_ACTIVE is not None or _ARM64_OBJECT_BINDING is not None
                or _manifest_environment()):
            raise ValueError("native Core ARM64 composition cannot mix helper or ambient selections")
        for before in self._manifest_snapshots:
            if _read(before.path, MAX_MANIFEST_BYTES) != before:
                raise ValueError("native Core ARM64 composition manifest changed")
        for _role, selected in self.selections:
            selected.check()
            if dict(selected.identity)["compiler_sha256"] != self.compiler_sha256:
                raise ValueError("native Core ARM64 compiler pairing changed")

    def identity(self):
        self.check()
        return {**{role: dict(selected.identity) for role, selected in self.selections},
                "compiler_sha256": self.compiler_sha256}

    def checkpoint(self):
        self.check()
        return _CoreAdmissionCheckpoint(self, self._admission_sequence)

    def admit_core(self, raw):
        # Invalidate any earlier observation before checking or invoking this
        # input. A failed entry can never leave the previous success current.
        self._last_admission = None
        self._admission_sequence += 1
        self.check()
        if type(raw) is not bytes:
            raise TypeError("exact canonical Core bytes are required")
        if self._admission_sequence > 0xffffffffffffffff:
            raise ValueError("native Core admission observation sequence exhausted")
        selected = self.selections[0][1]
        selected.admission.admit(raw)
        self.check()
        receipt = {
            "schema": "hepta.hia.core-admission-observation.v1",
            "observation_scope": self._observation_scope,
            "invocation": self._admission_sequence,
            "canonical_core_sha256": sha256(raw).hexdigest(),
            "canonical_bytes": len(raw),
            "native_entry_completed": True, "return_status": 0,
            "owner_binding": self.identity(),
        }
        self._last_admission = json.dumps(receipt, sort_keys=True, separators=(",", ":"),
                                         ensure_ascii=False, allow_nan=False).encode("utf-8")
        if self._json_intake is not None:
            self._json_intake.note_admission(raw, receipt)
        return _decode(self._last_admission)

    def json_image(self, role):
        self.check()
        if self.profile != self.JSON_PROFILE or role not in ("json_decode", "json_canonical"):
            raise ValueError("a fixed JSON owner requires the explicit six-owner composition")
        expected_role, attribute = (("json_decode_identity", "decoder") if role == "json_decode"
                                    else ("json_canonical_identity", "canonicalizer"))
        selected = [item for name, item in self.selections if name == expected_role]
        if len(selected) != 1:
            raise ValueError("the current JSON owner is not uniquely registered")
        return getattr(selected[0], attribute)

    def observation(self, raw, checkpoint):
        self.check()
        if (type(checkpoint) is not _CoreAdmissionCheckpoint
                or checkpoint.binding is not self
                or self._last_admission is None
                or self._admission_sequence != checkpoint.sequence + 1
                or type(raw) is not bytes):
            raise ValueError("a successful current Core admission entry is required")
        receipt = _decode(self._last_admission)
        if (receipt["observation_scope"] != self._observation_scope
                or receipt["invocation"] != self._admission_sequence
                or receipt["canonical_core_sha256"] != sha256(raw).hexdigest()
                or receipt["canonical_bytes"] != len(raw)
                or receipt["owner_binding"] != self.identity()):
            raise ValueError("Core admission observation differs from this input or current owners")
        return receipt


def core_json_arm64_composition_selected():
    if (_CORE_ARM64_BINDING is None
            or _CORE_ARM64_BINDING.profile != _CoreArm64ObjectOwnerBinding.JSON_PROFILE):
        return False
    _check_scope_owner()
    _CORE_ARM64_BINDING.check()
    return True


def current_core_json_intake():
    # A private M3 scope only exists inside its original raw-artifact call.
    from .hia_producer_scope_state import MODULE_CORE_JSON_INTAKE
    if MODULE_CORE_JSON_INTAKE.get() is not None:
        from .hia_module_core_json_intake import current_intake
        return current_intake()
    # No new route for RPC envelopes, public dict/Program or old selections.
    if not core_json_arm64_composition_selected():
        return None
    intake = _CORE_ARM64_BINDING._json_intake
    if intake is not None:
        intake.check()
    return intake


@contextmanager
def raw_core_artifact_intake_scope(raw, *, artifact_ref, caller):
    if not core_json_arm64_composition_selected():
        raise ValueError("raw Core intake requires its explicit six-owner composition")
    binding = _CORE_ARM64_BINDING
    if binding._json_intake is not None:
        raise ValueError("raw Core artifact intake cannot be nested")
    binding._last_admission = None
    binding._json_intake_sequence += 1
    if binding._json_intake_sequence > 0xffffffffffffffff:
        raise ValueError("raw Core intake observation sequence exhausted")
    from .hia_core_json_intake_native import RawCoreArtifactIntake
    intake = RawCoreArtifactIntake(binding, raw, artifact_ref, caller,
                                   binding._json_intake_sequence)
    binding._json_intake = intake
    try:
        yield intake
        if not intake.finished or intake.failed:
            raise ValueError("raw Core intake has no completed original outcome")
        binding.check()
    except BaseException:
        intake.abort()
        raise
    finally:
        intake.closed = True
        binding._json_intake = None


def require_no_raw_core_intake():
    if current_core_json_intake() is not None:
        raise ValueError("object production cannot occur inside raw Core intake")


def core_arm64_composition_selected():
    # An inactive v2 path must not impose new thread/process policy on v1.
    if _CORE_ARM64_BINDING is None and _CORE_ARM64_BUILD is None:
        return False
    _check_scope_owner()
    if _CORE_ARM64_BINDING is not None:
        _CORE_ARM64_BINDING.check()
    return True


def require_core_arm64_composition(selection=None):
    _check_scope_owner()
    if _CORE_ARM64_BINDING is None:
        raise ValueError("the explicit native Core ARM64 composition is not selected")
    _CORE_ARM64_BINDING.check()
    if selection is not None and selection != _CORE_ARM64_BINDING.selection:
        raise ValueError("native Core ARM64 producer differs from its worker composition")
    return _CORE_ARM64_BINDING.identity()


def begin_core_arm64_admission():
    require_core_arm64_composition()
    return _CORE_ARM64_BINDING.checkpoint()


def selected_core_arm64_admission(raw):
    # Preserve the original unselected and environment-selected routes exactly.
    if _CORE_ARM64_BINDING is None:
        if _CORE_ARM64_BUILD is not None:
            _check_scope_owner()
            raise ValueError("native Core admission cannot run during owner construction")
        return None
    _check_scope_owner()
    return _CORE_ARM64_BINDING.admit_core(raw)


def core_arm64_admission_observation(raw, checkpoint):
    require_core_arm64_composition()
    return _CORE_ARM64_BINDING.observation(raw, checkpoint)


@contextmanager
def native_helpers_scope(path=None, expected_sha256=None, *, arm64_object_owner=None,
                         core_arm64_object_owner=None, typed_workspace_owner=None):
    global _ACTIVE, _SCOPE_OWNER, _ARM64_OBJECT_BINDING, _ARM64_OBJECT_BUILD
    global _CORE_ARM64_BINDING, _CORE_ARM64_BUILD
    global _TYPED_WORKSPACE_BINDING, _TYPED_WORKSPACE_BUILD
    # The worker handles one request in one process. Hold the scope even when
    # no bundle is selected, so another request cannot change its routing.
    if not _SCOPE_LOCK.acquire(blocking=False):
        raise ValueError("native helper worker scope already belongs to another request")
    owner = (os.getpid(), threading.get_ident())
    _SCOPE_OWNER = owner
    previous = _manifest_environment()
    try:
        if (path is None) != (expected_sha256 is None):
            raise ValueError("native helper manifest and expected SHA256 must be supplied together")
        if (_ACTIVE is not None or _ARM64_OBJECT_BINDING is not None
                or _ARM64_OBJECT_BUILD is not None or _CORE_ARM64_BINDING is not None
                or _CORE_ARM64_BUILD is not None or _TYPED_WORKSPACE_BINDING is not None
                or _TYPED_WORKSPACE_BUILD is not None or _selectors()):
            raise ValueError("worker native helper selection must come only from its explicit pinned bundle")
        if typed_workspace_owner is not None:
            if (arm64_object_owner is not None or core_arm64_object_owner is not None
                    or path is not None or expected_sha256 is not None):
                raise ValueError("typed workspace composition cannot mix other owner selections")
            _TYPED_WORKSPACE_BINDING = _TypedWorkspaceOwnerBinding(typed_workspace_owner)
            yield None
            _TYPED_WORKSPACE_BINDING.check()
            return
        if core_arm64_object_owner is not None:
            if (arm64_object_owner is not None or path is not None
                    or expected_sha256 is not None):
                raise ValueError("native Core ARM64 composition cannot mix other owner selections")
            _CORE_ARM64_BINDING = _CoreArm64ObjectOwnerBinding(core_arm64_object_owner)
            yield None
            _CORE_ARM64_BINDING.check()
            return
        if arm64_object_owner is not None:
            if path is not None or expected_sha256 is not None:
                raise ValueError("native ARM64 owners cannot mix with a native helper bundle")
            _ARM64_OBJECT_BINDING = _Arm64ObjectOwnerBinding(arm64_object_owner)
            yield None
            _ARM64_OBJECT_BINDING.check()
            return
        if path is None:
            yield None
            return
        if not _digest(expected_sha256):
            raise ValueError("an exact native helper bundle SHA256 is required")
        captured = _read(_path(path), MAX_BUNDLE_BYTES)
        if sha256(captured.raw).hexdigest() != expected_sha256:
            raise ValueError("native helper bundle identity mismatch")
        record = _decode(captured.raw)
        if type(record) is dict and record.get('schema') == 'hepta.hia.native-helpers.v4':
            from .hia_worker_artifact_bundle import NativeWorkerArtifactBinding
            binding = NativeWorkerArtifactBinding(captured, expected_sha256)
        elif type(record) is dict and record.get('schema') == 'hepta.hia.native-helpers.v3':
            from .hia_worker_scheduling_bundle import NativeWorkerSchedulingBinding
            binding = NativeWorkerSchedulingBinding(captured, expected_sha256)
        elif type(record) is dict and record.get('schema') == 'hepta.hia.native-helpers.v2':
            from .hia_worker_bundle import NativeWorkerBundleBinding
            binding = NativeWorkerBundleBinding(captured, expected_sha256)
        else:
            binding = NativeHelpersBinding(path, expected_sha256)
        _ACTIVE = binding
        os.environ.update(binding.selections)
        binding.check()
        yield binding
    finally:
        if owner != (os.getpid(), threading.get_ident()):
            raise ValueError("native helper worker scope belongs to its original process and thread")
        # Restore the complete selector namespace, including empty values and
        # any unexpected selector which caused terminal attestation to refuse.
        for key in _manifest_environment().keys() | previous.keys():
            if key not in previous:
                os.environ.pop(key, None)
            else:
                os.environ[key] = previous[key]
        _ACTIVE = None
        _ARM64_OBJECT_BINDING = None
        _ARM64_OBJECT_BUILD = None
        _CORE_ARM64_BINDING = None
        _CORE_ARM64_BUILD = None
        _TYPED_WORKSPACE_BINDING = None
        _TYPED_WORKSPACE_BUILD = None
        _SCOPE_OWNER = None
        _SCOPE_LOCK.release()


def native_helpers_identity():
    _check_scope_owner()
    if _TYPED_WORKSPACE_BINDING is not None:
        _TYPED_WORKSPACE_BINDING.check()
    if _CORE_ARM64_BINDING is not None:
        _CORE_ARM64_BINDING.check()
    if _ARM64_OBJECT_BINDING is not None:
        _ARM64_OBJECT_BINDING.check()
    if _ACTIVE is None:
        if _SCOPE_OWNER is not None and _selectors():
            raise ValueError("native helper selection changed in an unselected worker scope")
        return {}
    _ACTIVE.check()
    return {"native_helpers_sha256": _ACTIVE.sha256}


def pinned_image(manifest_path, source, schema, factory):
    global _ARM64_OBJECT_BUILD, _CORE_ARM64_BUILD, _TYPED_WORKSPACE_BUILD
    _check_scope_owner()
    if _ACTIVE is None:
        if _SCOPE_OWNER is not None:
            if _TYPED_WORKSPACE_BUILD is not None or _TYPED_WORKSPACE_BINDING is not None:
                key = (str(Path(manifest_path).resolve(strict=True)),
                       str(source.resolve(strict=True)), schema, factory)
                if _TYPED_WORKSPACE_BUILD is not None:
                    expected_key, pin = _TYPED_WORKSPACE_BUILD
                    if key != expected_key:
                        raise ValueError("native helper executable is outside the pinned worker bundle")
                    captured = _read(Path(key[0]), MAX_MANIFEST_BYTES)
                    if sha256(captured.raw).hexdigest() != pin:
                        raise ValueError("typed workspace construction manifest identity differs")
                    _TYPED_WORKSPACE_BUILD = None
                    return None
                _TYPED_WORKSPACE_BINDING.check()
                try:
                    return _TYPED_WORKSPACE_BINDING.images[key]
                except KeyError as exc:
                    raise ValueError("native helper executable is outside the pinned worker bundle") from exc
            if _CORE_ARM64_BUILD is not None or _CORE_ARM64_BINDING is not None:
                key = (str(Path(manifest_path).resolve(strict=True)),
                       str(source.resolve(strict=True)), schema, factory)
                if _CORE_ARM64_BUILD is not None:
                    expected_key, pin = _CORE_ARM64_BUILD
                    if key != expected_key:
                        raise ValueError("native helper executable is outside the pinned worker bundle")
                    captured = _read(Path(key[0]), MAX_MANIFEST_BYTES)
                    if sha256(captured.raw).hexdigest() != pin:
                        raise ValueError("native Core ARM64 construction manifest identity differs")
                    _CORE_ARM64_BUILD = None
                    return None
                _CORE_ARM64_BINDING.check()
                try:
                    return _CORE_ARM64_BINDING.images[key]
                except KeyError as exc:
                    raise ValueError("native helper executable is outside the pinned worker bundle") from exc
            if _ARM64_OBJECT_BUILD is not None or _ARM64_OBJECT_BINDING is not None:
                key = (str(Path(manifest_path).resolve(strict=True)),
                       str(source.resolve(strict=True)), schema, factory)
                if _ARM64_OBJECT_BUILD is not None:
                    expected_key, pin = _ARM64_OBJECT_BUILD
                    if key != expected_key:
                        raise ValueError("native helper executable is outside the pinned worker bundle")
                    captured = _read(Path(key[0]), MAX_MANIFEST_BYTES)
                    if sha256(captured.raw).hexdigest() != pin:
                        raise ValueError("native ARM64 construction manifest identity differs")
                    _ARM64_OBJECT_BUILD = None
                    return None
                _ARM64_OBJECT_BINDING.check()
                try:
                    return _ARM64_OBJECT_BINDING.images[key]
                except KeyError as exc:
                    raise ValueError("native helper executable is outside the pinned worker bundle") from exc
            raise ValueError("native helper executable is outside the pinned worker bundle")
        return None
    _ACTIVE.check_owner()
    key = (str(Path(manifest_path).resolve(strict=True)), str(source.resolve(strict=True)), schema, factory)
    try:
        return _ACTIVE.images[key]
    except KeyError as exc:
        raise ValueError("native helper executable is outside the pinned worker bundle") from exc


def pinned_bundle(manifest_path, schema, factory):
    """Return only a statically registered multi-image owner from this scope."""
    _check_scope_owner()
    if _ACTIVE is None:
        if _SCOPE_OWNER is not None:
            raise ValueError("native helper executable is outside the pinned worker bundle")
        return None
    _ACTIVE.check_owner()
    key = (str(Path(manifest_path).resolve(strict=True)), schema, factory)
    try:
        return getattr(_ACTIVE, 'bundles', {})[key]
    except KeyError as exc:
        raise ValueError("native helper bundle is outside the pinned worker bundle") from exc
