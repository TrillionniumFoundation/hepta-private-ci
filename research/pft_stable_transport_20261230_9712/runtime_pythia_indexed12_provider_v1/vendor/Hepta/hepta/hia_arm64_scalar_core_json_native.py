"""Explicit six-owner composition for raw Core intake and scalar objects.

A raw-artifact service scope uses the two JSON images. This public object API
still accepts already hosted dict/Program inputs and does not invent an earlier
raw intake observation. Core admission, lowering and container calls retain
their individual original observations and custody checks.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json

from .hia_arm64_scalar_lowering_native import Arm64ScalarLoweringSelection
from .hia_arm64_scalar_packet_native import Arm64ScalarPacketSelection
from .hia_arm64_object_container_native import (
    Arm64ObjectContainerSelection, MAX_OBJECT_BYTES,
)
from .hia_core_admission_native import CoreAdmissionSelection
from .hia_arm64_scalar_native_lowering import (
    _destination, _publish_native_scalar_object,
    _reject,
)
from .hia_native_helpers import require_core_arm64_composition, require_no_raw_core_intake
from .hia_core_json_intake_native import (
    PROFILE, CoreJsonDecoderSelection, CoreJsonCanonicalSelection,
    validate_json_intake_fields,
)
from .hia_arm64_scalar_core_native import (
    CoreNativeLoweredArm64ScalarObject, admit_scalar_with_native_core,
    validate_retained_core_admission, _source_snapshot,
)
from .hia_program import verify_program
from .object_symbols import inspect_object_symbols

BUILD_SCHEMA = "hepta.hia.arm64-scalar-native-lowering-object-build.v3"


def arm64_scalar_core_json_native_profile(target):
    from .hia_arm64_scalar_core_native import arm64_scalar_core_native_profile
    result = arm64_scalar_core_native_profile(target)
    result.update(
        profile=PROFILE,
        producer="hosted-agent-with-six-explicit-hia-owners",
        native_owner_count=6,
        scalar_packet_owner="HIA-original-fields-from-admitted-canonical-Core",
        core_packet_marshalling_owner="HIA",
        host_ffi_buffer_marshalling=True,
        core_json_decoding_owner="HIA-only-in-raw-artifact-scope",
        core_canonicalization_owner="HIA-only-in-raw-artifact-scope",
        core_detached_snapshot_owner="HIA-decode-with-host-value-materialization-in-raw-scope",
        raw_core_intake_selection="explicit-service-artifact-scope",
        public_dict_snapshot_owner="hosted-python",
        public_object_api_implies_raw_intake=False,
        owner_selection_implies_execution_or_proof=False,
    )
    return result


def _selection(lowering_manifest, lowering_manifest_sha256,
               container_manifest, container_manifest_sha256,
               core_admission_manifest, core_admission_manifest_sha256,
               json_decode_manifest, json_decode_manifest_sha256,
               json_canonical_manifest, json_canonical_manifest_sha256,
               packet_manifest, packet_manifest_sha256):
    return (PROFILE, lowering_manifest, lowering_manifest_sha256,
            container_manifest, container_manifest_sha256,
            core_admission_manifest, core_admission_manifest_sha256,
            json_decode_manifest, json_decode_manifest_sha256,
            json_canonical_manifest, json_canonical_manifest_sha256,
            packet_manifest, packet_manifest_sha256)


def validate_retained_json_intake(observation, raw, canonical, artifact_ref, owners):
    validate_json_intake_fields(observation, raw, canonical, artifact_ref, owners)
    validate_retained_core_admission(
        observation["core_admission_observation"], canonical, owners)
    return observation


@dataclass(frozen=True)
class CoreJsonNativeLoweredArm64ScalarObject(CoreNativeLoweredArm64ScalarObject):
    json_decode_identity: tuple[tuple[str, str], ...] = ()
    json_canonical_identity: tuple[tuple[str, str], ...] = ()
    packet_identity: tuple[tuple[str, str], ...] = ()
    lowering_packet_bytes: bytes = b""
    packet_input_bytes: int = 0
    profile: str = PROFILE


def _emit(program, *, target, lowering_manifest, lowering_manifest_sha256,
          container_manifest, container_manifest_sha256,
          core_admission_manifest, core_admission_manifest_sha256,
          json_decode_manifest, json_decode_manifest_sha256,
          json_canonical_manifest, json_canonical_manifest_sha256,
          packet_manifest, packet_manifest_sha256,
          machine_plan, foreign_buffer_exports):
    profile = arm64_scalar_core_json_native_profile(target)
    require_no_raw_core_intake()
    if machine_plan is not None or foreign_buffer_exports != ():
        _reject("machine plans and foreign-buffer public exports are unsupported")
    owners = require_core_arm64_composition(_selection(
        lowering_manifest, lowering_manifest_sha256,
        container_manifest, container_manifest_sha256,
        core_admission_manifest, core_admission_manifest_sha256,
        json_decode_manifest, json_decode_manifest_sha256,
        json_canonical_manifest, json_canonical_manifest_sha256,
        packet_manifest, packet_manifest_sha256))
    before = _source_snapshot()
    # Recheck all six exact selections. Mapping the JSON owners here does not
    # claim that a public dict/Program input passed through their entrypoints.
    admission = CoreAdmissionSelection(core_admission_manifest, core_admission_manifest_sha256)
    lowering = Arm64ScalarLoweringSelection(lowering_manifest, lowering_manifest_sha256)
    container = Arm64ObjectContainerSelection(container_manifest, container_manifest_sha256)
    decoder = CoreJsonDecoderSelection(json_decode_manifest, json_decode_manifest_sha256)
    canonicalizer = CoreJsonCanonicalSelection(
        json_canonical_manifest, json_canonical_manifest_sha256)
    packet_owner = Arm64ScalarPacketSelection(packet_manifest, packet_manifest_sha256)
    selected = {"json_decode_identity": dict(decoder.identity),
                "json_canonical_identity": dict(canonicalizer.identity),
                "packet_identity": dict(packet_owner.identity),
                "core_admission_identity": dict(admission.identity),
                "lowering_identity": dict(lowering.identity),
                "container_identity": dict(container.identity),
                "compiler_sha256": dict(admission.identity)["compiler_sha256"]}
    if selected != owners or any(dict(item.identity)["compiler_sha256"] != owners["compiler_sha256"]
                                 for item in (admission, lowering, container, decoder, canonicalizer, packet_owner)):
        _reject("native Core ARM64 selections differ from their original six-owner composition")
    checked, function, block, observed = admit_scalar_with_native_core(program)
    validate_retained_core_admission(observed, checked.canonical_bytes, owners)
    # The actual packet owner reads the same canonical bytes just admitted.
    # No hosted field-to-packet serializer supplies indices, names or commands.
    packet = packet_owner.packet.pack_core(checked.canonical_bytes)
    text, frame = lowering.lowering.lower_packet(packet)
    symbol = function["name"]
    obj = container.container.wrap(target, symbol, text)
    if type(obj) is not bytes or not 0 < len(obj) <= MAX_OBJECT_BYTES:
        _reject("native-owned scalar object exceeds its byte budget")
    inventory = inspect_object_symbols(obj, profile["format"], profile["machine"])
    if inventory["defined"] != frozenset({symbol}) or inventory["undefined"]:
        _reject("object export/import inventory differs from the scalar contract")
    selections = (admission, lowering, container, decoder, canonicalizer, packet_owner)
    for selection in selections:
        selection.check()
    if require_core_arm64_composition() != owners or _source_snapshot() != before:
        _reject("composition or hosted source changed during native object production")
    image = CoreJsonNativeLoweredArm64ScalarObject(
        object_bytes=obj, text_bytes=text, core_sha256=checked.sha256,
        input_sha256=checked.input_sha256, source_snapshot_sha256=before,
        exports=(symbol,), frame_bytes=frame, target=target,
        lowering_identity=lowering.identity, container_identity=container.identity,
        core_admission_identity=admission.identity,
        json_decode_identity=decoder.identity, json_canonical_identity=canonicalizer.identity,
        packet_identity=packet_owner.identity, lowering_packet_bytes=packet,
        packet_input_bytes=len(checked.canonical_bytes),
        core_admission_observation=json.dumps(
            observed, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False).encode("utf-8"))
    return image, selections


def emit_arm64_scalar_object_with_native_core_json(
        program, *, target, lowering_manifest, lowering_manifest_sha256,
        container_manifest, container_manifest_sha256,
        core_admission_manifest, core_admission_manifest_sha256,
        json_decode_manifest, json_decode_manifest_sha256,
        json_canonical_manifest, json_canonical_manifest_sha256,
        packet_manifest, packet_manifest_sha256,
        machine_plan=None, foreign_buffer_exports=()):
    return _emit(program, target=target, lowering_manifest=lowering_manifest,
        lowering_manifest_sha256=lowering_manifest_sha256,
        container_manifest=container_manifest, container_manifest_sha256=container_manifest_sha256,
        core_admission_manifest=core_admission_manifest,
        core_admission_manifest_sha256=core_admission_manifest_sha256,
        json_decode_manifest=json_decode_manifest, json_decode_manifest_sha256=json_decode_manifest_sha256,
        json_canonical_manifest=json_canonical_manifest, json_canonical_manifest_sha256=json_canonical_manifest_sha256,
        packet_manifest=packet_manifest, packet_manifest_sha256=packet_manifest_sha256,
        machine_plan=machine_plan, foreign_buffer_exports=foreign_buffer_exports)[0]


def build_arm64_scalar_object_with_native_core_json(
        document, output, *, target, lowering_manifest, lowering_manifest_sha256,
        container_manifest, container_manifest_sha256,
        core_admission_manifest, core_admission_manifest_sha256,
        json_decode_manifest, json_decode_manifest_sha256,
        json_canonical_manifest, json_canonical_manifest_sha256,
        packet_manifest, packet_manifest_sha256):
    arm64_scalar_core_json_native_profile(target)
    require_no_raw_core_intake()
    require_core_arm64_composition(_selection(
        lowering_manifest, lowering_manifest_sha256,
        container_manifest, container_manifest_sha256,
        core_admission_manifest, core_admission_manifest_sha256,
        json_decode_manifest, json_decode_manifest_sha256,
        json_canonical_manifest, json_canonical_manifest_sha256,
        packet_manifest, packet_manifest_sha256))
    destination = _destination(output)
    image, selections = _emit(verify_program(document), target=target,
        lowering_manifest=lowering_manifest, lowering_manifest_sha256=lowering_manifest_sha256,
        container_manifest=container_manifest, container_manifest_sha256=container_manifest_sha256,
        core_admission_manifest=core_admission_manifest,
        core_admission_manifest_sha256=core_admission_manifest_sha256,
        json_decode_manifest=json_decode_manifest, json_decode_manifest_sha256=json_decode_manifest_sha256,
        json_canonical_manifest=json_canonical_manifest, json_canonical_manifest_sha256=json_canonical_manifest_sha256,
        packet_manifest=packet_manifest, packet_manifest_sha256=packet_manifest_sha256,
        machine_plan=None, foreign_buffer_exports=())
    receipt = _publish_native_scalar_object(image, selections, destination, _source_snapshot)
    return {
        "schema": BUILD_SCHEMA, "ok": True,
        "status": "native_core_json_selected_arm64_scalar_object_published",
        **arm64_scalar_core_json_native_profile(target),
        "output": str(destination), "artifact_sha256": image.sha256,
        "artifact_bytes": len(image.object_bytes), "text_sha256": sha256(image.text_bytes).hexdigest(),
        "text_bytes": len(image.text_bytes), "core_sha256": image.core_sha256,
        "input_sha256": image.input_sha256, "source_snapshot_sha256": image.source_snapshot_sha256,
        "source_files_stable": True,
        "core_admission_identity": dict(image.core_admission_identity),
        "json_decode_identity": dict(image.json_decode_identity),
        "json_canonical_identity": dict(image.json_canonical_identity),
        "packet_identity": dict(image.packet_identity),
        "packet_input_core_sha256": image.core_sha256,
        "packet_input_bytes": image.packet_input_bytes,
        "packet_sha256": sha256(image.lowering_packet_bytes).hexdigest(),
        "packet_bytes": len(image.lowering_packet_bytes),
        "lowering_identity": dict(image.lowering_identity),
        "container_identity": dict(image.container_identity),
        "core_admission_observation": json.loads(image.core_admission_observation),
        "native_owners_share_compiler_sha256": True,
        "compiler_sha256": dict(image.core_admission_identity)["compiler_sha256"],
        "exports": list(image.exports), "frame_bytes": image.frame_bytes,
        "publication_receipt": receipt,
    }
