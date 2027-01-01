"""Explicit v2 composition of native HIA Core admission and ARM byte owners.

Strict JSON decoding, detached snapshots, target-domain checks, packet
marshalling, source custody and publication remain hosted. The three existing
HIA programs own primitive Core admission, complete scalar text and the object
container. This module does not encode instructions or object headers.
"""
from __future__ import annotations

from dataclasses import dataclass
from hashlib import sha256
import json
import re

from .hia_arm64_scalar import _checked_scalar, _package_source_snapshot
from .hia_arm64_scalar_lowering_native import (
    Arm64ScalarLoweringSelection, scalar_lowering_packet,
)
from .hia_arm64_object_container_native import (
    Arm64ObjectContainerSelection, MAX_OBJECT_BYTES,
)
from .hia_core_admission_native import CoreAdmissionSelection
from .hia_arm64_scalar_native_lowering import (
    NativeLoweredArm64ScalarObject, _destination, _publish_native_scalar_object,
    _reject, _shared, arm64_scalar_native_lowering_profile,
)
from .hia_native_helpers import (
    require_core_arm64_composition, begin_core_arm64_admission,
    core_arm64_admission_observation,
)
from .hia_program import verify_program
from .object_symbols import inspect_object_symbols

PROFILE = "hepta.hia.program.arm64-scalar-hia-lowering-object.v2"
BUILD_SCHEMA = "hepta.hia.arm64-scalar-native-lowering-object-build.v2"
OBSERVATION_SCHEMA = "hepta.hia.core-admission-observation.v1"


def arm64_scalar_core_native_profile(target):
    """Describe this explicit composition without implying any entry ran."""
    result = arm64_scalar_native_lowering_profile(target)
    result.update(
        profile=PROFILE,
        producer="hosted-json-with-hia-core-admission-lowering-and-container",
        core_admission_owner="HIA",
        core_json_decoding_owner="hosted-python",
        core_detached_snapshot_owner="hosted-python",
        core_target_domain_owner="hosted-python",
        core_admission_selection="explicit-pinned-worker-composition",
        native_owner_count=3,
        selection_implies_admission_execution=False,
        core_admission_is_machine_refinement=False,
    )
    return result


def _selection(lowering_manifest, lowering_manifest_sha256,
               container_manifest, container_manifest_sha256,
               core_admission_manifest, core_admission_manifest_sha256):
    return (PROFILE, lowering_manifest, lowering_manifest_sha256,
            container_manifest, container_manifest_sha256,
            core_admission_manifest, core_admission_manifest_sha256)


def _source_snapshot():
    require_core_arm64_composition()
    return _package_source_snapshot()


def admit_scalar_with_native_core(program):
    """Require an actual successful entry during this call, never last success."""
    checkpoint = begin_core_arm64_admission()
    checked, function, block = _shared(_checked_scalar, program)
    observed = core_arm64_admission_observation(checked.canonical_bytes, checkpoint)
    return checked, function, block, observed


def validate_retained_core_admission(observation, canonical_bytes, owner_binding):
    """Validate an original observation; this does not claim a new invocation.

    Durable replay returns the original receipt. Its historical scope/ordinal
    must not be compared with, or relabeled as, this worker's fresh scope.
    """
    fields = {"schema", "observation_scope", "invocation", "canonical_core_sha256",
              "canonical_bytes", "native_entry_completed", "return_status", "owner_binding"}
    if (type(observation) is not dict or set(observation) != fields
            or observation["schema"] != OBSERVATION_SCHEMA
            or type(observation["observation_scope"]) is not str
            or re.fullmatch("[0-9a-f]{32}", observation["observation_scope"]) is None
            or type(observation["invocation"]) is not int
            or not 1 <= observation["invocation"] <= 0xffffffffffffffff
            or type(canonical_bytes) is not bytes
            or observation["canonical_core_sha256"] != sha256(canonical_bytes).hexdigest()
            or type(observation["canonical_bytes"]) is not int
            or observation["canonical_bytes"] != len(canonical_bytes)
            or observation["native_entry_completed"] is not True
            or type(observation["return_status"]) is not int
            or observation["return_status"] != 0
            or observation["owner_binding"] != owner_binding):
        _reject("retained Core admission differs from its original input or selected owners")
    return observation


@dataclass(frozen=True)
class CoreNativeLoweredArm64ScalarObject(NativeLoweredArm64ScalarObject):
    core_admission_identity: tuple[tuple[str, str], ...] = ()
    core_admission_observation: bytes = b""
    profile: str = PROFILE


def _emit(program, *, target, lowering_manifest, lowering_manifest_sha256,
          container_manifest, container_manifest_sha256,
          core_admission_manifest, core_admission_manifest_sha256,
          machine_plan, foreign_buffer_exports):
    profile = arm64_scalar_core_native_profile(target)
    if machine_plan is not None or foreign_buffer_exports != ():
        _reject("machine plans and foreign-buffer public exports are unsupported")
    owners = require_core_arm64_composition(_selection(
        lowering_manifest, lowering_manifest_sha256,
        container_manifest, container_manifest_sha256,
        core_admission_manifest, core_admission_manifest_sha256))
    before = _source_snapshot()
    # Recheck all three exact selections through the registered loader. The
    # current scope already checked the complete pairing before any entry.
    admission = CoreAdmissionSelection(core_admission_manifest, core_admission_manifest_sha256)
    lowering = Arm64ScalarLoweringSelection(lowering_manifest, lowering_manifest_sha256)
    container = Arm64ObjectContainerSelection(container_manifest, container_manifest_sha256)
    selected = {"core_admission_identity": dict(admission.identity),
                "lowering_identity": dict(lowering.identity),
                "container_identity": dict(container.identity),
                "compiler_sha256": dict(admission.identity)["compiler_sha256"]}
    if selected != owners or any(dict(item.identity)["compiler_sha256"] != owners["compiler_sha256"]
                                 for item in (admission, lowering, container)):
        _reject("native Core ARM64 selections differ from their original three-owner composition")
    checked, function, block, observed = admit_scalar_with_native_core(program)
    validate_retained_core_admission(observed, checked.canonical_bytes, owners)
    packet = scalar_lowering_packet(function, block)
    text, frame = lowering.lowering.lower_packet(packet)
    symbol = function["name"]
    obj = container.container.wrap(target, symbol, text)
    if type(obj) is not bytes or not 0 < len(obj) <= MAX_OBJECT_BYTES:
        _reject("native-owned scalar object exceeds its byte budget")
    inventory = inspect_object_symbols(obj, profile["format"], profile["machine"])
    if inventory["defined"] != frozenset({symbol}) or inventory["undefined"]:
        _reject("object export/import inventory differs from the scalar contract")
    selections = (admission, lowering, container)
    for selection in selections:
        selection.check()
    if require_core_arm64_composition() != owners or _source_snapshot() != before:
        _reject("composition or hosted source changed during native object production")
    image = CoreNativeLoweredArm64ScalarObject(
        object_bytes=obj, text_bytes=text, core_sha256=checked.sha256,
        input_sha256=checked.input_sha256, source_snapshot_sha256=before,
        exports=(symbol,), frame_bytes=frame, target=target,
        lowering_identity=lowering.identity, container_identity=container.identity,
        core_admission_identity=admission.identity,
        core_admission_observation=json.dumps(
            observed, sort_keys=True, separators=(",", ":"),
            ensure_ascii=False, allow_nan=False).encode("utf-8"))
    return image, selections


def emit_arm64_scalar_object_with_native_core(
        program, *, target, lowering_manifest, lowering_manifest_sha256,
        container_manifest, container_manifest_sha256,
        core_admission_manifest, core_admission_manifest_sha256,
        machine_plan=None, foreign_buffer_exports=()):
    return _emit(program, target=target, lowering_manifest=lowering_manifest,
        lowering_manifest_sha256=lowering_manifest_sha256,
        container_manifest=container_manifest, container_manifest_sha256=container_manifest_sha256,
        core_admission_manifest=core_admission_manifest,
        core_admission_manifest_sha256=core_admission_manifest_sha256,
        machine_plan=machine_plan, foreign_buffer_exports=foreign_buffer_exports)[0]


def build_arm64_scalar_object_with_native_core(
        document, output, *, target, lowering_manifest, lowering_manifest_sha256,
        container_manifest, container_manifest_sha256,
        core_admission_manifest, core_admission_manifest_sha256):
    arm64_scalar_core_native_profile(target)
    require_core_arm64_composition(_selection(
        lowering_manifest, lowering_manifest_sha256,
        container_manifest, container_manifest_sha256,
        core_admission_manifest, core_admission_manifest_sha256))
    destination = _destination(output)
    image, selections = _emit(verify_program(document), target=target,
        lowering_manifest=lowering_manifest, lowering_manifest_sha256=lowering_manifest_sha256,
        container_manifest=container_manifest, container_manifest_sha256=container_manifest_sha256,
        core_admission_manifest=core_admission_manifest,
        core_admission_manifest_sha256=core_admission_manifest_sha256,
        machine_plan=None, foreign_buffer_exports=())
    receipt = _publish_native_scalar_object(image, selections, destination, _source_snapshot)
    return {
        "schema": BUILD_SCHEMA, "ok": True,
        "status": "native_core_lowered_arm64_scalar_object_published",
        **arm64_scalar_core_native_profile(target),
        "output": str(destination), "artifact_sha256": image.sha256,
        "artifact_bytes": len(image.object_bytes), "text_sha256": sha256(image.text_bytes).hexdigest(),
        "text_bytes": len(image.text_bytes), "core_sha256": image.core_sha256,
        "input_sha256": image.input_sha256, "source_snapshot_sha256": image.source_snapshot_sha256,
        "source_files_stable": True,
        "core_admission_identity": dict(image.core_admission_identity),
        "lowering_identity": dict(image.lowering_identity),
        "container_identity": dict(image.container_identity),
        "core_admission_observation": json.loads(image.core_admission_observation),
        "native_owners_share_compiler_sha256": True,
        "compiler_sha256": dict(image.core_admission_identity)["compiler_sha256"],
        "exports": list(image.exports), "frame_bytes": image.frame_bytes,
        "publication_receipt": receipt,
    }
