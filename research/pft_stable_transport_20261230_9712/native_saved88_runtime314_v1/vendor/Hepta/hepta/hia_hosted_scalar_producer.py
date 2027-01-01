"""Administrator-selected, hosted ARM64 object producer for the Agent worker.

This adapter retains the existing finite public emitters and their refusal
semantics. It does not execute target code or turn a source snapshot, object
inventory, or producer receipt into an independent machine-code proof.
"""
from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass, field
from hashlib import sha256
import json
import math
from pathlib import Path
import re
import time

from .hia_arm64_scalar import (
    PROFILE as MACOS_PROFILE, TARGET as MACOS_TARGET, _checked_scalar,
    _require_hosted_selection, _source_snapshot,
    build_macos_arm64_scalar_object, macos_arm64_scalar_object_profile,
)
from .hia_android_arm64_scalar import (
    PROFILE as ANDROID_PROFILE, TARGET as ANDROID_TARGET,
    build_android_arm64_scalar_object, android_arm64_scalar_object_profile,
)
from .object_symbols import inspect_object_symbols

PROFILES = (MACOS_PROFILE, ANDROID_PROFILE)
PROOF_PROFILE = "hepta.hia.arm64-scalar-supplied-object-semantics.v1"
IDENTITY_SCHEMA = "hepta.hia.agent.hosted-scalar-object-producer.v1"
BUILD_SCHEMA = "hepta.hia.agent.hosted-scalar-object-build.v1"
RECEIPT_SCHEMA = "hepta.hia.agent.build.hosted-scalar-object.v1"
OBJECT_SCHEMA = "hepta.hia.agent.build-object.hosted-scalar.v1"
NATIVE_OWNER_PROFILE = "hepta.hia.program.arm64-scalar-hia-lowering-object.v1"
NATIVE_IDENTITY_SCHEMA = "hepta.hia.agent.native-arm64-object-producer.v1"
NATIVE_BUILD_SCHEMA = "hepta.hia.agent.native-arm64-object-build.v1"
NATIVE_RECEIPT_SCHEMA = "hepta.hia.agent.build.native-arm64-object.v1"
NATIVE_OBJECT_SCHEMA = "hepta.hia.agent.build-object.native-arm64.v1"
CORE_NATIVE_OWNER_PROFILE = "hepta.hia.program.arm64-scalar-hia-lowering-object.v2"
CORE_NATIVE_IDENTITY_SCHEMA = "hepta.hia.agent.native-arm64-object-producer.v2"
CORE_NATIVE_BUILD_SCHEMA = "hepta.hia.agent.native-arm64-object-build.v2"
CORE_NATIVE_RECEIPT_SCHEMA = "hepta.hia.agent.build.native-arm64-object.v2"
CORE_NATIVE_OBJECT_SCHEMA = "hepta.hia.agent.build-object.native-arm64.v2"
JSON_CORE_NATIVE_OWNER_PROFILE = "hepta.hia.program.arm64-scalar-hia-lowering-object.v3"
JSON_CORE_NATIVE_IDENTITY_SCHEMA = "hepta.hia.agent.native-arm64-object-producer.v3"
JSON_CORE_NATIVE_BUILD_SCHEMA = "hepta.hia.agent.native-arm64-object-build.v3"
JSON_CORE_NATIVE_RECEIPT_SCHEMA = "hepta.hia.agent.build.native-arm64-object.v3"
JSON_CORE_NATIVE_OBJECT_SCHEMA = "hepta.hia.agent.build-object.native-arm64.v3"
CORE_NATIVE_OWNER_PROFILES = (CORE_NATIVE_OWNER_PROFILE, JSON_CORE_NATIVE_OWNER_PROFILE)
from .hia_producer_scope_state import HOSTED_SCALAR_PRODUCER as _ACTIVE


def _reject(message):
    from .hia_agent_store import reject
    reject("E_HIA_HOSTED_SCALAR_PROFILE", message, phase="codegen")


def _wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


@dataclass(frozen=True)
class HostedScalarObjectProducer:
    profile: str
    proof_profile: str | None = None
    owner_profile: str | None = None
    lowering_manifest: str | None = None
    lowering_manifest_sha256: str | None = None
    container_manifest: str | None = None
    container_manifest_sha256: str | None = None
    core_admission_manifest: str | None = None
    core_admission_manifest_sha256: str | None = None
    json_decode_manifest: str | None = None
    json_decode_manifest_sha256: str | None = None
    json_canonical_manifest: str | None = None
    json_canonical_manifest_sha256: str | None = None
    packet_manifest: str | None = None
    packet_manifest_sha256: str | None = None
    _packet_selection: object = field(default=None, init=False, repr=False, compare=False)
    _json_decode_selection: object = field(default=None, init=False, repr=False, compare=False)
    _json_canonical_selection: object = field(default=None, init=False, repr=False, compare=False)
    _core_admission_selection: object = field(default=None, init=False, repr=False, compare=False)
    _lowering_selection: object = field(default=None, init=False, repr=False, compare=False)
    _container_selection: object = field(default=None, init=False, repr=False, compare=False)

    def __post_init__(self):
        if type(self.profile) is not str or self.profile not in PROFILES:
            raise ValueError("unknown administrator-selected hosted scalar object profile")
        if self.proof_profile is not None and (type(self.proof_profile) is not str or self.proof_profile != PROOF_PROFILE):
            raise ValueError("unknown administrator-selected hosted scalar object proof profile")
        json_fields = (self.json_decode_manifest, self.json_decode_manifest_sha256,
                       self.json_canonical_manifest, self.json_canonical_manifest_sha256)
        packet_fields = (self.packet_manifest, self.packet_manifest_sha256)
        if self.owner_profile == JSON_CORE_NATIVE_OWNER_PROFILE:
            if not all(type(value) is str and value for value in json_fields + packet_fields):
                raise ValueError("native Core JSON ARM64 v3 requires all six JSON and packet manifest fields")
        elif any(value is not None for value in json_fields + packet_fields):
            raise ValueError("JSON and packet owner fields require the explicit native Core JSON ARM64 v3 profile")
        core_fields = (self.core_admission_manifest, self.core_admission_manifest_sha256)
        if self.owner_profile in CORE_NATIVE_OWNER_PROFILES:
            if not all(type(value) is str and value for value in core_fields):
                raise ValueError("native Core ARM64 v2 requires both Core admission manifest fields")
        elif any(value is not None for value in core_fields):
            raise ValueError("Core admission manifest fields require the explicit native Core ARM64 v2 profile")
        fields = (self.owner_profile, self.lowering_manifest, self.lowering_manifest_sha256,
                  self.container_manifest, self.container_manifest_sha256)
        if any(value is not None for value in fields):
            if (not all(type(value) is str and value for value in fields)
                    or self.owner_profile not in (NATIVE_OWNER_PROFILE, *CORE_NATIVE_OWNER_PROFILES)):
                raise ValueError("the native ARM64 owner requires its exact profile and all four manifest fields")
        self.check_selection()
        if self.owner_profile is not None:
            from .hia_arm64_scalar_lowering_native import Arm64ScalarLoweringSelection
            from .hia_arm64_object_container_native import Arm64ObjectContainerSelection
            lowering = Arm64ScalarLoweringSelection(
                self.lowering_manifest, self.lowering_manifest_sha256)
            container = Arm64ObjectContainerSelection(
                self.container_manifest, self.container_manifest_sha256)
            if dict(lowering.identity)["compiler_sha256"] != dict(container.identity)["compiler_sha256"]:
                _reject("the selected ARM64 lowering and container owners require the same compiler SHA256")
            object.__setattr__(self, "_lowering_selection", lowering)
            object.__setattr__(self, "_container_selection", container)
            if self.owner_profile in CORE_NATIVE_OWNER_PROFILES:
                from .hia_core_admission_native import CoreAdmissionSelection
                admission = CoreAdmissionSelection(
                    self.core_admission_manifest, self.core_admission_manifest_sha256)
                object.__setattr__(self, "_core_admission_selection", admission)
            if self.owner_profile == JSON_CORE_NATIVE_OWNER_PROFILE:
                from .hia_core_json_intake_native import (
                    CoreJsonDecoderSelection, CoreJsonCanonicalSelection,
                )
                object.__setattr__(self, "_json_decode_selection", CoreJsonDecoderSelection(
                    self.json_decode_manifest, self.json_decode_manifest_sha256))
                object.__setattr__(self, "_json_canonical_selection", CoreJsonCanonicalSelection(
                    self.json_canonical_manifest, self.json_canonical_manifest_sha256))
                from .hia_arm64_scalar_packet_native import Arm64ScalarPacketSelection
                object.__setattr__(self, "_packet_selection", Arm64ScalarPacketSelection(
                    self.packet_manifest, self.packet_manifest_sha256))
            self.check_selection()

    @property
    def codegen_backend(self):
        return "hia-native-arm64" if self.owner_profile is not None else "hia-direct"

    @property
    def build_schema(self):
        if self.owner_profile == JSON_CORE_NATIVE_OWNER_PROFILE:
            return JSON_CORE_NATIVE_BUILD_SCHEMA
        if self.owner_profile in CORE_NATIVE_OWNER_PROFILES:
            return CORE_NATIVE_BUILD_SCHEMA
        return NATIVE_BUILD_SCHEMA if self.owner_profile is not None else BUILD_SCHEMA

    @property
    def receipt_schema(self):
        if self.owner_profile == JSON_CORE_NATIVE_OWNER_PROFILE:
            return JSON_CORE_NATIVE_RECEIPT_SCHEMA
        if self.owner_profile in CORE_NATIVE_OWNER_PROFILES:
            return CORE_NATIVE_RECEIPT_SCHEMA
        return NATIVE_RECEIPT_SCHEMA if self.owner_profile is not None else RECEIPT_SCHEMA

    @property
    def object_schema(self):
        if self.owner_profile == JSON_CORE_NATIVE_OWNER_PROFILE:
            return JSON_CORE_NATIVE_OBJECT_SCHEMA
        if self.owner_profile in CORE_NATIVE_OWNER_PROFILES:
            return CORE_NATIVE_OBJECT_SCHEMA
        return NATIVE_OBJECT_SCHEMA if self.owner_profile is not None else OBJECT_SCHEMA

    def _core_selection(self):
        base = (self.owner_profile, self.lowering_manifest, self.lowering_manifest_sha256,
                self.container_manifest, self.container_manifest_sha256,
                self.core_admission_manifest, self.core_admission_manifest_sha256)
        if self.owner_profile == JSON_CORE_NATIVE_OWNER_PROFILE:
            return base + (self.json_decode_manifest, self.json_decode_manifest_sha256,
                           self.json_canonical_manifest, self.json_canonical_manifest_sha256,
                           self.packet_manifest, self.packet_manifest_sha256)
        return base

    def owner_binding(self):
        if self.owner_profile is None:
            return {}
        if self._lowering_selection is None or self._container_selection is None:
            _reject("the selected ARM64 native owners have not been admitted")
        self._lowering_selection.check()
        self._container_selection.check()
        lowering = dict(self._lowering_selection.identity)
        container = dict(self._container_selection.identity)
        if lowering["compiler_sha256"] != container["compiler_sha256"]:
            _reject("the selected ARM64 lowering and container compiler identities differ")
        result = {"hosted_scalar_object_owner_profile": self.owner_profile,
                  "lowering_identity": lowering, "container_identity": container,
                  "compiler_sha256": lowering["compiler_sha256"]}
        if self.owner_profile in CORE_NATIVE_OWNER_PROFILES:
            from .hia_native_helpers import require_core_arm64_composition
            if self._core_admission_selection is None:
                _reject("the selected native Core admission owner has not been admitted")
            self._core_admission_selection.check()
            result["core_admission_identity"] = dict(self._core_admission_selection.identity)
            if self.owner_profile == JSON_CORE_NATIVE_OWNER_PROFILE:
                if (self._json_decode_selection is None or self._json_canonical_selection is None
                        or self._packet_selection is None):
                    _reject("both selected JSON owners and the fixed packet owner must be admitted")
                for role, selected in (
                        ("json_decode_identity", self._json_decode_selection),
                        ("json_canonical_identity", self._json_canonical_selection),
                        ("packet_identity", self._packet_selection)):
                    selected.check()
                    result[role] = dict(selected.identity)
            expected = require_core_arm64_composition(self._core_selection())
            if ({key: value for key, value in result.items()
                 if key != "hosted_scalar_object_owner_profile"} != expected):
                _reject("native Core ARM64 owners differ from their exact worker composition")
        return result

    def check_selection(self):
        from .hia_compiler_producer import selected_compiler_producer
        from .hia_native_helpers import native_helpers_identity
        if self.owner_profile in CORE_NATIVE_OWNER_PROFILES:
            from .hia_native_helpers import require_core_arm64_composition
            require_core_arm64_composition(self._core_selection())
        else:
            _require_hosted_selection()
        if selected_compiler_producer() is not None or native_helpers_identity():
            _reject("hosted scalar objects cannot replace a selected native helper or selfhost compiler")
        if self._lowering_selection is not None or self._container_selection is not None:
            self.owner_binding()

    def description(self):
        self.check_selection()
        profile = (macos_arm64_scalar_object_profile() if self.profile == MACOS_PROFILE
                   else android_arm64_scalar_object_profile())
        result = {**profile, "schema": IDENTITY_SCHEMA, "kind": "hosted-scalar-object",
                "mcp_producer_available": True, "administrator_selected": True,
                "codegen_backend": "hia-direct", "output_kind": "object",
                "lowering_selection": "canonical", "verification_claims": ["core_admission"],
                "encoding_check_supported": False, "behavior_equivalence_supported": False,
                "lowering_refinement_supported": False, "evaluate_supported": False,
                "adopt_supported": False, "rollback_supported": False,
                "worker_host": "Linux; object target is not executed by this adapter"}
        if self.owner_profile is not None:
            if self.owner_profile == JSON_CORE_NATIVE_OWNER_PROFILE:
                from .hia_arm64_scalar_core_json_native import arm64_scalar_core_json_native_profile
                native = arm64_scalar_core_json_native_profile(result["target"])
            elif self.owner_profile == CORE_NATIVE_OWNER_PROFILE:
                from .hia_arm64_scalar_core_native import arm64_scalar_core_native_profile
                native = arm64_scalar_core_native_profile(result["target"])
            else:
                from .hia_arm64_scalar_native_lowering import arm64_scalar_native_lowering_profile
                native = arm64_scalar_native_lowering_profile(result["target"])
            result.update(native)
            result.update(schema=(JSON_CORE_NATIVE_IDENTITY_SCHEMA
                                   if self.owner_profile == JSON_CORE_NATIVE_OWNER_PROFILE else
                                   CORE_NATIVE_IDENTITY_SCHEMA
                                   if self.owner_profile == CORE_NATIVE_OWNER_PROFILE
                                   else NATIVE_IDENTITY_SCHEMA), kind="native-arm64-object",
                          profile=self.profile, mcp_producer_available=True,
                          administrator_selected=True, codegen_backend=self.codegen_backend,
                          lowering_selection="canonical",
                          source_identity_scope=("installed-worker-source-and-six-native-owner-selections.v3"
                            if self.owner_profile == JSON_CORE_NATIVE_OWNER_PROFILE else
                            "installed-worker-source-and-three-native-owner-selections.v2"
                            if self.owner_profile == CORE_NATIVE_OWNER_PROFILE else
                            "installed-worker-source-and-two-native-owner-selections.v1"),
                          worker_host="Linux x86-64; selected HIA owners run on the host, not the ARM target",
                          **self.owner_binding())
        if self.proof_profile is not None:
            result.update(hosted_scalar_object_proof_profile=self.proof_profile,
                          verification_claims=["core_admission", "lowering_refinement"],
                          lowering_refinement_supported=True,
                          lowering_refinement_subject="exact retained supplied scalar object only",
                          proof_requires_fresh_owned_cli_terminal=True)
        return result

    def backend_identity(self, worker_source_sha256):
        return sha256(_wire({"producer": self.description(),
                             "worker_source_sha256": worker_source_sha256})).hexdigest()

    def admit(self, program):
        self.check_selection()
        if self.owner_profile in CORE_NATIVE_OWNER_PROFILES:
            from .hia_arm64_scalar_core_native import admit_scalar_with_native_core
            return admit_scalar_with_native_core(program)[0]
        return _checked_scalar(program)[0]

    def core_admission_evidence(self, program):
        """A fresh completed semantic entry, separate from selection and replay."""
        self.check_selection()
        if self.owner_profile not in CORE_NATIVE_OWNER_PROFILES:
            return None
        from .hia_arm64_scalar_core_native import admit_scalar_with_native_core
        checked, _function, _block, observation = admit_scalar_with_native_core(program)
        if checked.canonical_bytes != program.canonical_bytes:
            _reject("native Core admission differs from the requested canonical program")
        return observation

    def check_core_admission_evidence(self, evidence, program):
        """Consume an original observation without calling its entry again."""
        if self.owner_profile not in CORE_NATIVE_OWNER_PROFILES:
            return
        self.check_selection()
        if (type(evidence) is not dict
                or evidence.get("checker") != "hepta.hia_program.verify_program"
                or evidence.get("core_sha256") != program.sha256
                or evidence.get("input_sha256") != program.input_sha256
                or evidence.get("canonical_bytes") != str(len(program.canonical_bytes))
                or evidence.get("core_admission_owner") != "HIA"):
            _reject("retained native Core admission evidence differs from its exact input")
        from .hia_arm64_scalar_core_native import validate_retained_core_admission
        owners = self.owner_binding()
        validate_retained_core_admission(
            evidence.get("core_admission_observation"), program.canonical_bytes,
            {key: value for key, value in owners.items()
             if key != "hosted_scalar_object_owner_profile"})

    def check_raw_core_intake(self, observation, raw, program, artifact_ref):
        """Bind the original raw intake; never relabel a current admission as it."""
        if self.owner_profile != JSON_CORE_NATIVE_OWNER_PROFILE:
            if observation is not None:
                _reject("raw Core intake observations require the explicit six-owner profile")
            return
        self.check_selection()
        from .hia_arm64_scalar_core_json_native import validate_retained_json_intake
        owners = {key: value for key, value in self.owner_binding().items()
                  if key != "hosted_scalar_object_owner_profile"}
        try:
            validate_retained_json_intake(
                observation, raw, program.canonical_bytes, artifact_ref, owners)
        except (ValueError, TypeError, KeyError) as exc:
            _reject(str(exc))

    def build(self, program, output, *, kind, machine_plan, timeout_seconds,
              foreign_buffer_exports=()):
        if kind != "object" or machine_plan is not None or foreign_buffer_exports != ():
            _reject("hosted ARM64 accepts only canonical scalar objects without plans or foreign buffers")
        if (type(timeout_seconds) not in (int, float) or
                not math.isfinite(timeout_seconds) or timeout_seconds <= 0):
            _reject("hosted object compilation requires a positive finite remaining budget")
        deadline = time.monotonic() + timeout_seconds
        checked = self.admit(program)
        builder, target = ((build_macos_arm64_scalar_object, MACOS_TARGET)
                           if self.profile == MACOS_PROFILE else
                           (build_android_arm64_scalar_object, ANDROID_TARGET))
        if self.owner_profile is None:
            receipt = builder(checked.as_dict(), output, target=target)
        elif self.owner_profile == JSON_CORE_NATIVE_OWNER_PROFILE:
            from .hia_arm64_scalar_core_json_native import build_arm64_scalar_object_with_native_core_json
            receipt = build_arm64_scalar_object_with_native_core_json(
                checked.as_dict(), output, target=target,
                lowering_manifest=self.lowering_manifest,
                lowering_manifest_sha256=self.lowering_manifest_sha256,
                container_manifest=self.container_manifest,
                container_manifest_sha256=self.container_manifest_sha256,
                core_admission_manifest=self.core_admission_manifest,
                core_admission_manifest_sha256=self.core_admission_manifest_sha256,
                json_decode_manifest=self.json_decode_manifest,
                json_decode_manifest_sha256=self.json_decode_manifest_sha256,
                json_canonical_manifest=self.json_canonical_manifest,
                json_canonical_manifest_sha256=self.json_canonical_manifest_sha256,
                packet_manifest=self.packet_manifest,
                packet_manifest_sha256=self.packet_manifest_sha256)
        elif self.owner_profile == CORE_NATIVE_OWNER_PROFILE:
            from .hia_arm64_scalar_core_native import build_arm64_scalar_object_with_native_core
            receipt = build_arm64_scalar_object_with_native_core(
                checked.as_dict(), output, target=target,
                lowering_manifest=self.lowering_manifest,
                lowering_manifest_sha256=self.lowering_manifest_sha256,
                container_manifest=self.container_manifest,
                container_manifest_sha256=self.container_manifest_sha256,
                core_admission_manifest=self.core_admission_manifest,
                core_admission_manifest_sha256=self.core_admission_manifest_sha256)
        else:
            from .hia_arm64_scalar_native_lowering import build_arm64_scalar_object_with_native_lowering
            receipt = build_arm64_scalar_object_with_native_lowering(
                checked.as_dict(), output, target=target,
                lowering_manifest=self.lowering_manifest,
                lowering_manifest_sha256=self.lowering_manifest_sha256,
                container_manifest=self.container_manifest,
                container_manifest_sha256=self.container_manifest_sha256)
        self.check_receipt(receipt, checked, Path(output).read_bytes())
        if time.monotonic() >= deadline:
            _reject("hosted object compilation exhausted its original budget")
        return receipt

    def check_receipt(self, receipt, program, data):
        """Bind retained bytes to the selected producer; not an ISA proof."""
        checked = self.admit(program)
        if self.owner_profile is not None:
            return self._check_native_receipt(receipt, checked, data)
        macos = self.profile == MACOS_PROFILE
        target, fmt, machine = ((MACOS_TARGET, "MACHO64", 0x0100000c) if macos else
                                (ANDROID_TARGET, "ELF64", 183))
        # The public receipts and object inspector both expose C names after
        # normalizing Darwin's on-disk underscore prefix.
        exports = sorted(checked.scalar_entrypoints)
        if type(data) is not bytes or not 0 < len(data) <= 65536:
            _reject("retained ARM64 object bytes are outside the finite object budget")
        inventory = inspect_object_symbols(data, fmt, machine)
        expected = {"schema": ("hepta.hia.macos-arm64-scalar-object-build.v1" if macos else
                               "hepta.hia.android-arm64-scalar-object-build.v1"),
            "status": ("hosted_direct_macos_arm64_scalar_object_published" if macos else
                       "hosted_direct_android_arm64_scalar_object_published"),
            "profile": self.profile, "target": target, "format": fmt, "kind": "object",
            "core_sha256": checked.sha256, "input_sha256": checked.input_sha256,
            "artifact_sha256": sha256(data).hexdigest(), "artifact_bytes": len(data),
            "source_snapshot_sha256": _source_snapshot(), "exports": exports,
            "publication_receipt": {"sha256": sha256(data).hexdigest(), "bytes": len(data)}}
        if (type(receipt) is not dict or
                any(receipt.get(key) != value for key, value in expected.items()) or
                inventory["defined"] != frozenset(exports) or inventory["undefined"]):
            _reject("hosted scalar receipt differs from its source, target, Core or retained object")
        for key, value in {"ok": True, "source_files_stable": True,
                "llvm_ir_used": False, "external_assembler_used": False,
                "external_linker_used": False, "fallback_used": False, "self_hosted": False,
                "backend_refinement_proved": False, "native_execution_established": False,
                "loaded_python_correspondence_proved": False}.items():
            if receipt.get(key) is not value:
                _reject("hosted scalar receipt claims differ from the finite producer scope")
        if (type(receipt.get("text_sha256")) is not str or
                re.fullmatch("[0-9a-f]{64}", receipt["text_sha256"]) is None or
                type(receipt.get("text_bytes")) is not int or
                not 0 < receipt["text_bytes"] <= len(data) or
                type(receipt.get("frame_bytes")) is not int or
                not 0 <= receipt["frame_bytes"] <= 560 or receipt["frame_bytes"] % 16):
            _reject("hosted scalar receipt has an invalid finite text or frame observation")
        return {"format": fmt, "machine": machine, "defined": exports, "undefined": []}

    def _check_native_receipt(self, receipt, checked, data):
        """Read actual selected-owner bytes and identities; never regenerate them."""
        from .hia_arm64_scalar_native_lowering import arm64_scalar_native_lowering_profile
        from .hia_arm64_object_format import bind_arm64_scalar_object
        target = MACOS_TARGET if self.profile == MACOS_PROFILE else ANDROID_TARGET
        composed = self.owner_profile in CORE_NATIVE_OWNER_PROFILES
        if composed:
            from .hia_arm64_scalar_core_native import (
                arm64_scalar_core_native_profile, validate_retained_core_admission,
                _source_snapshot as composition_source_snapshot,
            )
            profile = arm64_scalar_core_native_profile(target)
            if self.owner_profile == JSON_CORE_NATIVE_OWNER_PROFILE:
                from .hia_arm64_scalar_core_json_native import arm64_scalar_core_json_native_profile
                profile = arm64_scalar_core_json_native_profile(target)
        else:
            profile = arm64_scalar_native_lowering_profile(target)
        owners = self.owner_binding()
        exports = sorted(checked.scalar_entrypoints)
        if type(data) is not bytes or not 0 < len(data) <= profile["max_object_bytes"]:
            _reject("retained native ARM64 object exceeds its selected finite object budget")
        parsed = bind_arm64_scalar_object(data, exports[0], target)
        inventory = inspect_object_symbols(data, profile["format"], profile["machine"])
        expected = {**profile,
            "schema": ("hepta.hia.arm64-scalar-native-lowering-object-build.v3"
                       if self.owner_profile == JSON_CORE_NATIVE_OWNER_PROFILE else
                       "hepta.hia.arm64-scalar-native-lowering-object-build.v2" if composed
                       else "hepta.hia.arm64-scalar-native-lowering-object-build.v1"),
            "status": ("native_core_json_selected_arm64_scalar_object_published"
                       if self.owner_profile == JSON_CORE_NATIVE_OWNER_PROFILE else
                       "native_core_lowered_arm64_scalar_object_published" if composed
                       else "native_lowered_arm64_scalar_object_published"),
            "core_sha256": checked.sha256, "input_sha256": checked.input_sha256,
            "artifact_sha256": sha256(data).hexdigest(), "artifact_bytes": len(data),
            "text_sha256": sha256(parsed.text).hexdigest(), "text_bytes": len(parsed.text),
            "source_snapshot_sha256": (composition_source_snapshot() if composed else _source_snapshot()),
            "exports": exports,
            "lowering_identity": owners["lowering_identity"],
            "container_identity": owners["container_identity"],
            "compiler_sha256": owners["compiler_sha256"],
            "native_owners_share_compiler_sha256": True,
            "ok": True, "source_files_stable": True,
            "publication_receipt": {"sha256": sha256(data).hexdigest(), "bytes": len(data)}}
        if self.owner_profile == JSON_CORE_NATIVE_OWNER_PROFILE:
            expected.update(json_decode_identity=owners["json_decode_identity"],
                            json_canonical_identity=owners["json_canonical_identity"],
                            packet_identity=owners["packet_identity"],
                            packet_input_core_sha256=checked.sha256,
                            packet_input_bytes=len(checked.canonical_bytes))
            # The packet digest is an original producer observation, bound at
            # the service boundary by the complete typed build-receipt reference.
            # Here only its shape, Core/owner binding and finite length are checked;
            # this does not independently recover, rehash or prove packet bytes.
            # Replay must not rerun the packet owner or hosted serializer.
            function = checked.as_dict()["functions"][0]
            records = len(function["params"]) + len(function["blocks"][0]["ops"])
            if (type(receipt) is not dict
                    or type(receipt.get("packet_sha256")) is not str
                    or re.fullmatch("[0-9a-f]{64}", receipt["packet_sha256"]) is None
                    or type(receipt.get("packet_bytes")) is not int
                    or receipt["packet_bytes"] != 192 + 432 * records
                    or type(receipt.get("packet_input_bytes")) is not int):
                _reject("retained native packet provenance differs from the admitted Core")
        if composed:
            expected["core_admission_identity"] = owners["core_admission_identity"]
            if type(receipt) is not dict:
                _reject("native Core ARM64 receipt must be an exact build observation")
            validate_retained_core_admission(
                receipt.get("core_admission_observation"), checked.canonical_bytes,
                {key: value for key, value in owners.items()
                 if key != "hosted_scalar_object_owner_profile"})
        if (type(receipt) is not dict
                or any(receipt.get(key) != value for key, value in expected.items())
                or any(type(value) is bool and receipt.get(key) is not value
                       for key, value in expected.items())
                or inventory["defined"] != frozenset(exports) or inventory["undefined"]
                or type(receipt.get("frame_bytes")) is not int
                or not 16 <= receipt["frame_bytes"] <= 560 or receipt["frame_bytes"] % 16):
            _reject("native ARM64 receipt differs from its selected owners, Core or actual object bytes")
        return {"format": profile["format"], "machine": profile["machine"],
                "defined": exports, "undefined": []}


def selected_hosted_scalar_producer():
    return _ACTIVE.get()


@contextmanager
def hosted_scalar_producer_scope(profile=None, *, proof_profile=None, owner_profile=None,
        lowering_manifest=None, lowering_manifest_sha256=None,
        container_manifest=None, container_manifest_sha256=None,
        core_admission_manifest=None, core_admission_manifest_sha256=None,
        json_decode_manifest=None, json_decode_manifest_sha256=None,
        json_canonical_manifest=None, json_canonical_manifest_sha256=None,
        packet_manifest=None, packet_manifest_sha256=None):
    """A worker option, never a target or executable supplied by a tool caller."""
    if _ACTIVE.get() is not None:
        raise ValueError("a hosted scalar object producer is already selected")
    selected = (owner_profile, lowering_manifest, lowering_manifest_sha256,
                container_manifest, container_manifest_sha256,
                core_admission_manifest, core_admission_manifest_sha256,
                json_decode_manifest, json_decode_manifest_sha256,
                json_canonical_manifest, json_canonical_manifest_sha256,
                packet_manifest, packet_manifest_sha256)
    if profile is None and proof_profile is not None:
        raise ValueError("hosted scalar proof selection requires an explicit hosted object producer")
    if profile is None and any(value is not None for value in selected):
        raise ValueError("native ARM64 owner selection requires an explicit ARM object producer")
    producer = None if profile is None else HostedScalarObjectProducer(
        profile, proof_profile, owner_profile, lowering_manifest, lowering_manifest_sha256,
        container_manifest, container_manifest_sha256,
        core_admission_manifest, core_admission_manifest_sha256,
        json_decode_manifest, json_decode_manifest_sha256,
        json_canonical_manifest, json_canonical_manifest_sha256,
        packet_manifest, packet_manifest_sha256)
    token = _ACTIVE.set(producer)
    try:
        yield producer
    finally:
        _ACTIVE.reset(token)
