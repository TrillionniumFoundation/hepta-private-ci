"""Closed native JSON intake for the explicit six-owner ARM composition.

Only a service-owned raw Core artifact scope routes through these two images.
Public dict/VerifiedProgram inputs and Agent envelopes retain their existing
hosted JSON work. Mapping is not an entry or a semantic observation.
"""
from __future__ import annotations

from contextlib import contextmanager
from hashlib import sha256
import json
import re

PROFILE = "hepta.hia.program.arm64-scalar-hia-lowering-object.v3"
OBSERVATION_SCHEMA = "hepta.hia.core-json-intake-observation.v1"
MAX_BYTES = 8 << 20
MAX_NODES = 262144
CALLERS = ("agent_program", "agent_candidate_import")
STAGES = ("edit_decode", "core_submitted_decode", "core_canonicalize",
          "core_detached_decode", "primitive_core_admission")


def _wire(value):
    return json.dumps(value, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False, allow_nan=False).encode("utf-8")


def _digest(value):
    return type(value) is str and re.fullmatch("[0-9a-f]{64}", value) is not None


def _copy(value):
    # Owned observation metadata only, never submitted Core JSON.
    return json.loads(_wire(value))


class _CoreJsonSelection:
    """Pin one of exactly two existing native JSON owners; never a dynamic role."""

    def __init__(self, role, manifest_path, expected_sha256):
        from . import hia_json_decode_native as decoder
        from . import hia_json_canonical_native as canonicalizer
        from .hia_native_helpers import (
            _decode, _digest, _path, _read,
            MAX_MANIFEST_BYTES, MAX_SOURCE_BYTES, MAX_IMAGE_BYTES,
        )

        roles = {
            "json_decode": (decoder, decoder.NativeJsonDecoder,
                            decoder.installed_decoder, "decoder"),
            "json_canonical": (canonicalizer, canonicalizer.NativeJsonCanonicalizer,
                               canonicalizer.installed_canonicalizer, "canonicalizer"),
        }
        if type(role) is not str or role not in roles:
            raise ValueError("unknown fixed Core JSON owner role")
        module, factory, installed, attribute = roles[role]
        if not _digest(expected_sha256):
            raise ValueError("an exact Core JSON owner manifest SHA256 is required")
        manifest = _read(_path(manifest_path), MAX_MANIFEST_BYTES)
        if sha256(manifest.raw).hexdigest() != expected_sha256:
            raise ValueError("native Core JSON owner manifest identity mismatch")
        value = _decode(manifest.raw)
        if (type(value) is not dict or set(value) != {
                "schema", "source_sha256", "image_path", "image_sha256", "compiler_sha256"}
                or value["schema"] != module.SCHEMA
                or any(not _digest(value[name])
                       for name in ("source_sha256", "image_sha256", "compiler_sha256"))):
            raise ValueError("invalid native Core JSON owner manifest")
        source = _read(module.SOURCE, MAX_SOURCE_BYTES)
        image = _read(_path(value["image_path"], manifest.path.parent), MAX_IMAGE_BYTES)
        if sha256(source.raw).hexdigest() != value["source_sha256"]:
            raise ValueError("native Core JSON owner source identity mismatch")
        if sha256(image.raw).hexdigest() != value["image_sha256"]:
            raise ValueError("native Core JSON owner image identity mismatch")
        self._snapshots = (
            (manifest, MAX_MANIFEST_BYTES),
            (source, MAX_SOURCE_BYTES),
            (image, MAX_IMAGE_BYTES),
        )
        self.identity = tuple(sorted({
            "schema": module.SCHEMA,
            "host": "linux-x86_64-lp64",
            "manifest_path": str(manifest.path),
            "manifest_sha256": expected_sha256,
            "source_sha256": value["source_sha256"],
            "image_path": str(image.path),
            "image_sha256": value["image_sha256"],
            "compiler_sha256": value["compiler_sha256"],
        }.items()))
        # The closed worker registers this exact source/schema/factory and
        # consumes its one-time construction pin through the existing loader.
        # This call maps an admitted image; it is not a parsing observation.
        loaded = installed(str(manifest.path))
        if (type(loaded) is not factory
                or loaded.image_sha256 != value["image_sha256"]
                or loaded.admitted_source_sha256 != value["source_sha256"]):
            raise ValueError("native Core JSON owner loaded identity mismatch")
        setattr(self, attribute, loaded)
        self.check()

    def check(self):
        from .hia_native_helpers import _read
        for before, maximum in self._snapshots:
            if _read(before.path, maximum) != before:
                raise ValueError("native Core JSON owner selected file changed")


class CoreJsonDecoderSelection(_CoreJsonSelection):
    def __init__(self, manifest_path, expected_sha256):
        super().__init__("json_decode", manifest_path, expected_sha256)


class CoreJsonCanonicalSelection(_CoreJsonSelection):
    def __init__(self, manifest_path, expected_sha256):
        super().__init__("json_canonical", manifest_path, expected_sha256)




class RawCoreArtifactIntake:
    """One bounded raw-artifact call; no prior-success lookup or public authority."""

    def __init__(self, binding, raw, artifact_ref, caller, invocation):
        if caller not in CALLERS:
            raise ValueError("unknown raw Core artifact caller")
        self.binding = binding
        self.raw = raw
        self.artifact_ref = _copy(artifact_ref)
        self.caller = caller
        self.invocation = invocation
        self.checkpoint = binding.checkpoint()
        self.owners = binding.identity()
        self.scope = binding._observation_scope
        self.active_phase = None
        self.events = []
        self.overflow = False
        self.closed = False
        self.finished = False
        self.failed = False
        self.canonical = None
        self.admission = None
        self.counts = {"json_decode_identity": 0, "json_canonical_identity": 0,
                       "core_admission_identity": 0, "packet_identity": 0,
                       "lowering_identity": 0, "container_identity": 0}

    def check(self):
        self.binding.check()
        if (self.closed or self.binding._json_intake is not self
                or self.binding.profile != PROFILE):
            raise ValueError("raw Core intake does not belong to this active composition")

    @contextmanager
    def phase(self, name):
        self.check()
        if self.active_phase is not None or name not in ("edit_decode", "core_verify"):
            raise ValueError("raw Core intake phase is not a fixed caller phase")
        self.active_phase = name
        try:
            yield
        except BaseException:
            self.failed = True
            raise
        finally:
            self.active_phase = None

    def _input(self, wire, nodes, depth, stage):
        self.check()
        # The caller's original byte/type gate precedes its first dispatch.
        if (type(self.raw) is not bytes or len(self.raw) > MAX_BYTES
                or type(wire) is not bytes or len(wire) > MAX_BYTES
                or type(nodes) is not int or nodes != MAX_NODES
                or type(depth) is not int
                or depth != (128 if stage == "edit_decode" else 64)):
            raise ValueError("raw Core intake differs from its original bounded caller")
        if stage == "edit_decode" and wire != self.raw:
            raise ValueError("raw Core artifact changed before its original decode")
        ref = self.artifact_ref
        if (type(ref) is not dict or set(ref) != {"id", "sha256", "uri"}
                or any(type(ref[k]) is not str or not ref[k] for k in ref)
                or not _digest(ref["sha256"])
                or ref["sha256"] != sha256(self.raw).hexdigest()):
            raise ValueError("raw Core artifact reference differs from retained bytes")
        return {"stage": stage, "input_sha256": sha256(wire).hexdigest(),
                "input_bytes": len(wire), "max_nodes": nodes, "max_depth": depth,
                "api_completed": True, "output_sha256": None, "output_bytes": None}

    def _record(self, event, role):
        self.check()
        event = {**event, "owner_role": role}
        self.counts[role] += 1
        if len(self.events) < 8:
            self.events.append(event)
        else:
            # Retain a bounded prefix, without an earlier refusal for nested
            # nonprimitive inputs that the existing caller still checks.
            self.overflow = True


    def decode_submitted(self, text, *, max_nodes, max_depth,
                         object_pairs_hook=None, parse_int=None):
        if self.active_phase not in ("edit_decode", "core_verify"):
            raise ValueError("submitted JSON decode is outside its raw Core phase")
        stage = "edit_decode" if self.active_phase == "edit_decode" else "core_submitted_decode"
        wire = text.encode("utf-8")
        event = self._input(wire, max_nodes, max_depth, stage)
        try:
            value = self.binding.json_image("json_decode").decode(
                wire, max_nodes=max_nodes, max_depth=max_depth,
                object_pairs_hook=object_pairs_hook, parse_int=parse_int)
        except BaseException:
            # No completion observation: this does not assert that an error
            # after native entry made zero actual ABI calls.
            self.failed = True
            raise
        self._record(event, "json_decode_identity")
        return value

    def decode_canonical(self, wire, *, max_nodes, max_depth):
        if self.active_phase != "core_verify":
            raise ValueError("canonical decode is outside Core verification")
        event = self._input(wire, max_nodes, max_depth, "core_detached_decode")
        try:
            value = self.binding.json_image("json_decode").decode(
                wire, max_nodes=max_nodes, max_depth=max_depth)
        except BaseException:
            self.failed = True
            raise
        self._record(event, "json_decode_identity")
        return value

    def canonicalize(self, text, *, max_nodes, max_depth):
        if self.active_phase != "core_verify":
            raise ValueError("canonicalization is outside Core verification")
        wire = text.encode("utf-8")
        event = self._input(wire, max_nodes, max_depth, "core_canonicalize")
        try:
            canonical = self.binding.json_image("json_canonical").canonicalize(
                wire, max_nodes=max_nodes, max_depth=max_depth)
        except BaseException:
            self.failed = True
            raise
        if type(canonical) is not bytes or not 0 < len(canonical) <= MAX_BYTES:
            raise ValueError("invalid selected canonical byte result")
        self.canonical = canonical
        event.update(output_sha256=sha256(canonical).hexdigest(),
                     output_bytes=len(canonical))
        self._record(event, "json_canonical_identity")
        return canonical

    def note_admission(self, raw, observation):
        if self.active_phase != "core_verify":
            raise ValueError("primitive admission is outside Core verification")
        self.check()
        self.admission = _copy(observation)
        self._record({"stage": "primitive_core_admission",
            "input_sha256": sha256(raw).hexdigest(), "input_bytes": len(raw),
            "max_nodes": None, "max_depth": None, "api_completed": True,
            "output_sha256": None, "output_bytes": None}, "core_admission_identity")

    def finish(self, canonical, *, primitive_document):
        self.check()
        if self.finished or self.failed or self.active_phase is not None:
            raise ValueError("raw Core intake is not a fresh completed call")
        if type(primitive_document) is not bool:
            raise ValueError("primitive Core classification is required")
        if not primitive_document:
            # Preserve composite/legacy diagnostic order. This is not a
            # completed primitive intake or permission for an ARM target.
            self.finished = True
            return None
        if self.overflow or canonical != self.canonical:
            raise ValueError("raw Core canonical chain is incomplete")
        admission = self.binding.observation(canonical, self.checkpoint)
        if admission != self.admission:
            raise ValueError("raw Core intake lost its same-call semantic entry")
        observation = {
            "schema": OBSERVATION_SCHEMA, "owner_profile": PROFILE,
            "observation_scope": self.scope, "invocation": self.invocation,
            "caller_kind": self.caller, "original_artifact_reference": self.artifact_ref,
            "raw_input_sha256": sha256(self.raw).hexdigest(),
            "raw_input_bytes": len(self.raw),
            "canonical_core_sha256": sha256(canonical).hexdigest(),
            "canonical_bytes": len(canonical), "stages": self.events,
            "completed_owner_calls_by_role": self.counts,
            "core_admission_observation": admission, "owner_binding": self.owners,
        }
        validate_json_intake_fields(observation, self.raw, canonical,
                                    self.artifact_ref, self.binding.identity())
        self.finished = True
        return _copy(observation)

    def abort(self):
        self.failed = True
        self.admission = None
        self.binding._last_admission = None


def validate_json_intake_fields(observation, raw, canonical, artifact_ref, owners):
    """Check retained JSON/canonical fields, without invoking any selected image.

    The caller also validates the embedded primitive admission with the existing
    Core admission validator. This metadata is not an independent parser proof.
    """
    fields = {"schema", "owner_profile", "observation_scope", "invocation",
              "caller_kind", "original_artifact_reference", "raw_input_sha256",
              "raw_input_bytes", "canonical_core_sha256", "canonical_bytes",
              "stages", "completed_owner_calls_by_role",
              "core_admission_observation", "owner_binding"}
    if (type(observation) is not dict or set(observation) != fields
            or observation["schema"] != OBSERVATION_SCHEMA
            or observation["owner_profile"] != PROFILE
            or type(raw) is not bytes or not 0 < len(raw) <= MAX_BYTES
            or type(canonical) is not bytes or not 0 < len(canonical) <= MAX_BYTES
            or type(observation["observation_scope"]) is not str
            or re.fullmatch("[0-9a-f]{32}", observation["observation_scope"]) is None
            or type(observation["invocation"]) is not int
            or not 1 <= observation["invocation"] <= 0xffffffffffffffff
            or observation["caller_kind"] not in CALLERS
            or type(artifact_ref) is not dict or set(artifact_ref) != {"id", "sha256", "uri"}
            or observation["original_artifact_reference"] != artifact_ref
            or artifact_ref["sha256"] != sha256(raw).hexdigest()
            or observation["raw_input_sha256"] != sha256(raw).hexdigest()
            or type(observation["raw_input_bytes"]) is not int
            or observation["raw_input_bytes"] != len(raw)
            or observation["canonical_core_sha256"] != sha256(canonical).hexdigest()
            or type(observation["canonical_bytes"]) is not int
            or observation["canonical_bytes"] != len(canonical)
            or observation["owner_binding"] != owners):
        raise ValueError("raw Core intake differs from its original bytes or selected owners")
    expected_counts = {"json_decode_identity": 3, "json_canonical_identity": 1,
                       "core_admission_identity": 1, "packet_identity": 0,
                       "lowering_identity": 0, "container_identity": 0}
    counts = observation["completed_owner_calls_by_role"]
    if (type(counts) is not dict or counts != expected_counts
            or any(type(value) is not int for value in counts.values())
            or type(owners) is not dict
            or set(owners) != {*expected_counts, "compiler_sha256"}):
        raise ValueError("raw Core intake owner inventory or actual completion counts differ")
    stages = observation["stages"]
    if type(stages) is not list or len(stages) != 5:
        raise ValueError("raw Core intake requires its complete original stage sequence")
    roles = ("json_decode_identity", "json_decode_identity", "json_canonical_identity",
             "json_decode_identity", "core_admission_identity")
    event_fields = {"stage", "owner_role", "input_sha256", "input_bytes",
                    "max_nodes", "max_depth", "api_completed",
                    "output_sha256", "output_bytes"}
    for index, (event, stage, role) in enumerate(zip(stages, STAGES, roles)):
        actual_input = raw if index < 3 else canonical
        expected = {
            "stage": stage, "owner_role": role,
            "input_sha256": sha256(actual_input).hexdigest(),
            "input_bytes": len(actual_input),
            "max_nodes": MAX_NODES if index < 4 else None,
            "max_depth": (128 if index == 0 else 64) if index < 4 else None,
            "api_completed": True,
            "output_sha256": sha256(canonical).hexdigest() if index == 2 else None,
            "output_bytes": len(canonical) if index == 2 else None,
        }
        if (type(event) is not dict or set(event) != event_fields or event != expected
                or event["api_completed"] is not True
                or type(event["input_bytes"]) is not int
                or index < 4 and (type(event["max_nodes"]) is not int
                                  or type(event["max_depth"]) is not int)
                or index == 2 and type(event["output_bytes"]) is not int):
            raise ValueError("raw Core intake stage differs from its input or canonical output")
    admission = observation["core_admission_observation"]
    if (type(admission) is not dict
            or admission.get("observation_scope") != observation["observation_scope"]
            or admission.get("canonical_core_sha256") != sha256(canonical).hexdigest()
            or admission.get("canonical_bytes") != len(canonical)
            or admission.get("owner_binding") != owners):
        raise ValueError("raw Core intake lost its exact primitive admission binding")
    return observation
