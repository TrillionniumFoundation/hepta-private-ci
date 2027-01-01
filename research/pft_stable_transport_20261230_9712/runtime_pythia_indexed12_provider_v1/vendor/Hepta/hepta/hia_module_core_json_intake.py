"""Private raw-artifact JSON calls for the explicit M3 three-owner profile.

The two JSON images are fixed private instances. They never become ambient
JSON selectors. Existing dict inputs, RPC envelopes and other profiles keep
their original routing. Completed observations describe one original call.
"""
from __future__ import annotations

from contextlib import contextmanager
from copy import deepcopy
import ctypes
from dataclasses import dataclass
from hashlib import sha256
import os
import re
import threading
from uuid import uuid4

from .hia_core_json_intake_native import (
    RawCoreArtifactIntake, MAX_BYTES, MAX_NODES, CALLERS, STAGES, _copy, _wire,
)
from .hia_producer_scope_state import MODULE_CORE_JSON_OWNER, MODULE_CORE_JSON_INTAKE

PROFILE = "hia.current-v9-generational-module-native-json-core-compiler-linux-x86_64.v1"
OBSERVATION_SCHEMA = "hepta.hia.module-core-json-intake-observation.v1"
ADMISSION_SCHEMA = "hepta.hia.module-core-json-admission-observation.v1"
COUNTS = {"json_decode_identity": 3, "json_canonical_identity": 1,
          "core_admission_identity": 1}
JSON_SELECTORS = ("HEPTA_HIA_JSON_DECODE_MANIFEST", "HEPTA_HIA_JSON_CANONICAL_MANIFEST")


def _require(condition, message):
    if not condition:
        raise ValueError(message)


class _PrivateJsonImage:
    """Map exactly one captured fixed role, without an environment selection."""

    def __init__(self, role, selection):
        from . import hia_json_decode_native as decode
        from . import hia_json_canonical_native as canonical
        from .hia_native_helpers import _read, _decode, MAX_MANIFEST_BYTES, MAX_SOURCE_BYTES, MAX_IMAGE_BYTES
        roles = {"json_decode": (decode, decode.NativeJsonDecoder),
                 "json_canonical": (canonical, canonical.NativeJsonCanonicalizer)}
        _require(type(role) is str and role in roles, "unknown private JSON owner role")
        module, factory = roles[role]
        identity = selection.owner_identities()[role + "_identity"]
        manifest = _read(selection.root / (role.replace("_", "-") + ".manifest.json"), MAX_MANIFEST_BYTES)
        value = _decode(manifest.raw)
        image = _read(selection.root / (role.replace("_", "-") + ".image.bin"), MAX_IMAGE_BYTES)
        source = _read(module.SOURCE, MAX_SOURCE_BYTES)
        _require(value == {"schema": module.SCHEMA,
            "source_sha256": sha256(source.raw).hexdigest(), "image_path": image.path.name,
            "image_sha256": sha256(image.raw).hexdigest(),
            "compiler_sha256": selection.compiler_sha256}, "private JSON owner manifest differs")
        expected = {"schema": module.SCHEMA, "host": "linux-x86_64-lp64",
            "manifest_path": str(manifest.path), "manifest_sha256": sha256(manifest.raw).hexdigest(),
            "source_sha256": value["source_sha256"], "image_path": str(image.path),
            "image_sha256": value["image_sha256"], "compiler_sha256": value["compiler_sha256"]}
        _require(identity == expected, "private JSON owner differs from admitted outer selection")
        self._snapshots = ((manifest, MAX_MANIFEST_BYTES), (source, MAX_SOURCE_BYTES), (image, MAX_IMAGE_BYTES))
        self._identity = _wire(identity)
        self.factory, self.identity = factory, identity
        # This is the same fixed factory construction used by NativeHelpersBinding.
        # The already admitted outer selector, not submitted payload, chooses it.
        self.native = factory(image.raw, value["image_sha256"])
        self.native.admitted_source_sha256 = value["source_sha256"]
        self.native.admitted_manifest_sha256 = expected["manifest_sha256"]
        self._mapped = self.native
        self.check()

    def check(self):
        from .hia_native_helpers import _read
        _require(_wire(self.identity) == self._identity and self.native is self._mapped
            and type(self.native) is self.factory and isinstance(self.native._entry, ctypes._CFuncPtr)
            and self.native._observation_identity() == {
                "manifest_sha256": self.identity["manifest_sha256"],
                "source_sha256": self.identity["source_sha256"],
                "image_sha256": self.identity["image_sha256"]},
            "private JSON mapped owner changed")
        for prior, maximum in self._snapshots:
            _require(_read(prior.path, maximum) == prior, "private JSON owner file changed")


@dataclass(frozen=True)
class _Checkpoint:
    binding: object
    sequence: int


class ModuleCoreJsonOwner:
    """One process/thread's three fixed owners and fresh intake checkpoints."""

    profile = PROFILE

    def __init__(self, producer):
        self.producer = producer
        self.owner = (os.getpid(), threading.get_ident())
        self._observation_scope = uuid4().hex
        self._admission_sequence = self._intake_sequence = 0
        self._last_admission = self._json_intake = None
        self._roles = {name: _PrivateJsonImage(name, producer.json_composition)
                       for name in ("json_decode", "json_canonical")}
        self._fixed_roles = tuple(self._roles.items())
        self._owners = producer.json_composition.owner_identities()
        self._owner_bytes = _wire(self._owners)
        self._core_image = producer.core_image
        self.check_state()

    def check_state(self):
        """Per-entry mapped/file checks; the caller also checks full selection."""
        _require(self.owner == (os.getpid(), threading.get_ident()) and self.profile == PROFILE,
                 "private JSON owners belong to their original process and thread")
        _require(not any(name in os.environ for name in JSON_SELECTORS),
                 "private JSON owners cannot publish or inherit ambient JSON selectors")
        _require(_wire(self._owners) == self._owner_bytes and tuple(self._roles.items()) == self._fixed_roles
            and self.producer.core_image is self._core_image,
            "private three-owner routing changed")
        self.producer.binding.check()
        for owner in self._roles.values():
            owner.check()
        core = self._owners["core_admission_identity"]
        _require(self._core_image._observation_identity() == {
            "manifest_sha256": core["manifest_sha256"], "source_sha256": core["source_sha256"],
            "image_sha256": core["image_sha256"]}, "private intake Core image differs")

    def check(self):
        self.check_state()
        _require(MODULE_CORE_JSON_OWNER.get() is self, "private JSON owner scope is not current")

    def identity(self):
        self.check()
        return deepcopy(self._owners)

    def checkpoint(self):
        self.check()
        return _Checkpoint(self, self._admission_sequence)

    def json_image(self, role):
        self.check()
        _require(type(role) is str and role in self._roles, "unknown private intake JSON role")
        return self._roles[role].native

    def admit_core(self, raw):
        self._last_admission = None
        self._admission_sequence += 1
        self.check()
        _require(type(raw) is bytes and self._admission_sequence <= 0xffffffffffffffff,
                 "private Core input or invocation is outside its bound")
        _require(self._json_intake is not None and MODULE_CORE_JSON_INTAKE.get() is self._json_intake
            and self._json_intake.active_phase == "core_verify",
            "private Core admission requires its original active raw verification phase")
        self._core_image.admit(raw)
        self.check()
        result = {"schema": ADMISSION_SCHEMA, "observation_scope": self._observation_scope,
            "invocation": self._admission_sequence, "canonical_core_sha256": sha256(raw).hexdigest(),
            "canonical_bytes": len(raw), "native_entry_completed": True, "return_status": 0,
            "owner_binding": self.identity()}
        self._last_admission = _wire(result)
        self._json_intake.note_admission(raw, result)
        return _copy(result)

    def observation(self, raw, checkpoint):
        self.check()
        _require(type(checkpoint) is _Checkpoint and checkpoint.binding is self
            and self._last_admission is not None
            and self._admission_sequence == checkpoint.sequence + 1 and type(raw) is bytes,
            "one actual current private Core admission is required")
        from .hia_native_helpers import _decode
        result = _decode(self._last_admission)
        validate_admission(result, raw, self.identity())
        _require(result["observation_scope"] == self._observation_scope
            and result["invocation"] == self._admission_sequence,
            "private Core admission belongs to another invocation")
        return result

    @contextmanager
    def raw_scope(self, raw, *, artifact_ref, caller):
        self.check()
        self.producer.check_selection()
        _require(self._json_intake is None and MODULE_CORE_JSON_INTAKE.get() is None,
                 "private raw Core artifact intake cannot nest")
        self._last_admission = None
        self._intake_sequence += 1
        _require(self._intake_sequence <= 0xffffffffffffffff, "private raw intake sequence exhausted")
        intake = ModuleRawCoreArtifactIntake(self, raw, artifact_ref, caller, self._intake_sequence)
        self._json_intake = intake
        token = MODULE_CORE_JSON_INTAKE.set(intake)
        try:
            yield intake
            _require(intake.finished and not intake.failed, "private raw intake has no completed original outcome")
            self.producer.check_selection()
        except BaseException:
            intake.abort()
            raise
        finally:
            intake.closed = True
            self._json_intake = None
            MODULE_CORE_JSON_INTAKE.reset(token)


class ModuleRawCoreArtifactIntake(RawCoreArtifactIntake):
    """Reuse original five-stage parsing calls, with a distinct three-role seal."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.counts = {role: 0 for role in COUNTS}

    def check(self):
        self.binding.check()
        _require(not self.closed and self.binding._json_intake is self
            and MODULE_CORE_JSON_INTAKE.get() is self and self.binding.profile == PROFILE,
            "raw intake does not belong to its current private M3 composition")

    def finish(self, canonical, *, primitive_document):
        self.check()
        _require(not self.finished and not self.failed and self.active_phase is None,
                 "private raw intake is not a fresh completed call")
        _require(type(primitive_document) is bool, "primitive Core classification required")
        if not primitive_document:
            self.finished = True
            return None
        _require(not self.overflow and canonical == self.canonical, "private raw canonical chain is incomplete")
        admission = self.binding.observation(canonical, self.checkpoint)
        _require(admission == self.admission, "private raw intake lost its same-call semantic entry")
        value = {"schema": OBSERVATION_SCHEMA, "owner_profile": PROFILE,
            "observation_scope": self.scope, "invocation": self.invocation,
            "caller_kind": self.caller, "original_artifact_reference": self.artifact_ref,
            "raw_input_sha256": sha256(self.raw).hexdigest(), "raw_input_bytes": len(self.raw),
            "canonical_core_sha256": sha256(canonical).hexdigest(), "canonical_bytes": len(canonical),
            "stages": self.events, "completed_owner_calls_by_role": self.counts,
            "core_admission_observation": admission, "owner_binding": self.owners}
        validate_intake(value, self.raw, canonical, self.artifact_ref, self.binding.identity())
        self.finished = True
        return _copy(value)


def validate_admission(value, canonical, owners):
    fields = {"schema", "observation_scope", "invocation", "canonical_core_sha256",
              "canonical_bytes", "native_entry_completed", "return_status", "owner_binding"}
    _require(type(value) is dict and set(value) == fields and value["schema"] == ADMISSION_SCHEMA
        and type(canonical) is bytes and 0 < len(canonical) <= MAX_BYTES
        and type(value["observation_scope"]) is str and re.fullmatch("[0-9a-f]{32}", value["observation_scope"])
        and type(value["invocation"]) is int and 1 <= value["invocation"] <= 0xffffffffffffffff
        and value["canonical_core_sha256"] == sha256(canonical).hexdigest()
        and type(value["canonical_bytes"]) is int and value["canonical_bytes"] == len(canonical)
        and value["native_entry_completed"] is True and type(value["return_status"]) is int
        and value["return_status"] == 0 and value["owner_binding"] == owners,
        "private Core observation differs from actual input or owners")


def validate_intake(value, raw, canonical, artifact_ref, owners):
    """Consume retained original fields without executing any owner."""
    fields = {"schema", "owner_profile", "observation_scope", "invocation", "caller_kind",
        "original_artifact_reference", "raw_input_sha256", "raw_input_bytes", "canonical_core_sha256",
        "canonical_bytes", "stages", "completed_owner_calls_by_role", "core_admission_observation", "owner_binding"}
    _require(type(value) is dict and set(value) == fields and value["schema"] == OBSERVATION_SCHEMA
        and value["owner_profile"] == PROFILE and type(raw) is bytes and 0 < len(raw) <= MAX_BYTES
        and type(canonical) is bytes and 0 < len(canonical) <= MAX_BYTES
        and type(value["observation_scope"]) is str and re.fullmatch("[0-9a-f]{32}", value["observation_scope"])
        and type(value["invocation"]) is int and 1 <= value["invocation"] <= 0xffffffffffffffff
        and value["caller_kind"] in CALLERS
        and type(artifact_ref) is dict and set(artifact_ref) == {"id", "sha256", "uri"}
        and all(type(v) is str and v for v in artifact_ref.values())
        and artifact_ref["sha256"] == sha256(raw).hexdigest()
        and value["original_artifact_reference"] == artifact_ref
        and value["raw_input_sha256"] == sha256(raw).hexdigest()
        and type(value["raw_input_bytes"]) is int and value["raw_input_bytes"] == len(raw)
        and value["canonical_core_sha256"] == sha256(canonical).hexdigest()
        and type(value["canonical_bytes"]) is int and value["canonical_bytes"] == len(canonical)
        and type(owners) is dict and set(owners) == {*COUNTS, "compiler_sha256"}
        and value["owner_binding"] == owners, "private raw intake differs from original bytes or owners")
    counts = value["completed_owner_calls_by_role"]
    _require(type(counts) is dict and counts == COUNTS and all(type(n) is int for n in counts.values()),
             "private raw intake requires its exact completed three-owner call counts")
    stages = value["stages"]
    _require(type(stages) is list and len(stages) == 5, "private raw intake requires all five original stages")
    roles = ("json_decode_identity", "json_decode_identity", "json_canonical_identity",
             "json_decode_identity", "core_admission_identity")
    for index, (event, stage, role) in enumerate(zip(stages, STAGES, roles, strict=True)):
        source = raw if index < 3 else canonical
        expected = {"stage": stage, "owner_role": role, "input_sha256": sha256(source).hexdigest(),
            "input_bytes": len(source), "max_nodes": MAX_NODES if index < 4 else None,
            "max_depth": (128 if index == 0 else 64) if index < 4 else None,
            "api_completed": True, "output_sha256": sha256(canonical).hexdigest() if index == 2 else None,
            "output_bytes": len(canonical) if index == 2 else None}
        _require(type(event) is dict and set(event) == set(expected) and event == expected
            and event["api_completed"] is True and type(event["input_bytes"]) is int
            and (index == 4 or type(event["max_nodes"]) is int and type(event["max_depth"]) is int)
            and (index != 2 or type(event["output_bytes"]) is int),
            "private raw intake stage differs from its original bounded call")
    admission = value["core_admission_observation"]
    validate_admission(admission, canonical, owners)
    _require(admission["observation_scope"] == value["observation_scope"],
             "private raw intake lost its original Core admission scope")
    return value


def selected_owner():
    owner = MODULE_CORE_JSON_OWNER.get()
    if owner is not None:
        _require(type(owner) is ModuleCoreJsonOwner, "unknown private raw Core owner")
        owner.check()
    return owner


def current_intake():
    intake = MODULE_CORE_JSON_INTAKE.get()
    if intake is not None:
        _require(type(intake) is ModuleRawCoreArtifactIntake, "unknown private raw Core intake")
        intake.check()
    return intake


@contextmanager
def private_owner_scope(producer):
    _require(MODULE_CORE_JSON_OWNER.get() is None and MODULE_CORE_JSON_INTAKE.get() is None,
             "private M3 JSON scope cannot nest")
    owner = ModuleCoreJsonOwner(producer)
    producer.json_owner = owner
    token = MODULE_CORE_JSON_OWNER.set(owner)
    try:
        owner.check()
        yield owner
        owner.check()
        _require(owner._json_intake is None and MODULE_CORE_JSON_INTAKE.get() is None,
                 "private raw intake leaked past its calling boundary")
    finally:
        owner._last_admission = None
        MODULE_CORE_JSON_OWNER.reset(token)
        producer.json_owner = None
