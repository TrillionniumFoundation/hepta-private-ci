"""A new one-continuation, video-only profile over the real frozen 400 graph.

No old Tree is constructed. Root head words are retained as the decoder anchor.
Four comparison arms use the same anchor. The inherited sixteen physical ticks
do not enter the repair formula; they are an explicitly costly compatibility
arm, never a claimed source of improvement.

The caller supplies the already qualified n4 Meter with its ordinary Store.
Do not wrap an entry in Meter.call with the Meter as a recorded argument.
All actual primitives below are called/retained by the existing Meter itself.
"""
from dataclasses import dataclass
from fractions import Fraction
from hashlib import sha256
import math
import numpy as np
import qvi_batch as q
import natural400_input as inp
import natural400_readout as readout
import natural400_composed as composed
import natural400_core as core
import natural400_media as media
import natural400_terminal as terminal
from natural400_kernel import FrozenInnovationKernel
from natural400_common import checked, owned
from n4_meter import Meter
import video_residual as residual
import conditional_repair as route

PROFILE = "natural400.root-anchored-visible-video.one-edge.v1"

def _meter(meter):
    if not isinstance(meter, Meter):
        raise TypeError("Use the existing qualified framed Meter, not a silent callback")
    return meter

def _same(a, b, label):
    if (type(a) is not np.ndarray or type(b) is not np.ndarray
            or a.dtype != b.dtype or a.shape != b.shape
            or a.tobytes(order="C") != b.tobytes(order="C")):
        raise ValueError(label + " exact array words differ")

@dataclass(frozen=True)
class Anchor:
    owner: object
    packet: object
    input_tape: object
    initial: object
    composition: object
    identity: str

def _anchor_id(owner, packet, it, initial, composition):
    return sha256((PROFILE + ":" + owner.identity + ":" + packet.identity
        + ":" + it.identity + ":" + core.state_id(initial)
        + ":" + composition.identity).encode("ascii")).hexdigest()

def validate_anchor(anchor):
    if type(anchor) is not Anchor or type(anchor.owner) is not core.Owner:
        raise TypeError("Exact retained anchor")
    anchor.owner.validate()
    if anchor.owner.identity != route.EXPECTED_OWNER:
        raise ValueError("Frozen accepted-text owner required")
    media.validate_packet(anchor.packet)
    anchor.input_tape.validate()
    if anchor.input_tape.owner.identity != anchor.owner.input_weights.identity:
        raise ValueError("Input weights are not the anchor owner's")
    checked(anchor.input_tape.embedding, (1, 4, 768), "one fresh observation embedding")
    checked(anchor.input_tape.output, (1, 5), "one original encoded input")
    anchor.initial.validate()
    composed.validate(anchor.owner.head_owner, anchor.composition)
    for a, (_, b) in zip(anchor.initial.arrays(), anchor.composition.readout_tape.state.arrays()):
        _same(a, b, "Root state/readout")
    if _anchor_id(anchor.owner, anchor.packet, anchor.input_tape,
                  anchor.initial, anchor.composition) != anchor.identity:
        raise ValueError("Root anchor changed")
    return anchor

def make_anchor(owner, embedding, packet, *, meter):
    _meter(meter)
    if type(owner) is not core.Owner or owner.identity != route.EXPECTED_OWNER:
        raise ValueError("The frozen complete accepted-text owner is required")
    owner.validate()
    media.validate_packet(packet)
    checked(embedding, (1, 4, 768), "actual new observed-payload encoder output")
    missing_row = meter.call("residual_missing", media.missing_fraction, packet)
    missing = owned(missing_row.reshape(1, 4))
    encoded, it = meter.call("residual_input_forward", inp.forward,
                            owner.input_weights, embedding, missing)
    initial = meter.call("residual_q_initial", q.initial_state,
                         owner.body, encoded, owner.adapter)
    words = meter.call("residual_state_words", readout.state_words, *initial.arrays())
    composition = meter.call("residual_root_heads", composed.forward,
                             owner.head_owner, words)
    result = Anchor(owner, packet, it, initial, composition,
                    _anchor_id(owner, packet, it, initial, composition))
    # The complete result is durably retained before the post-return checks.
    meter.snapshot("visible_video_anchor", result)
    return validate_anchor(result)

def _kernel_features(root_features, encoded):
    checked(root_features, (1, 16), "actual root readout")
    checked(encoded, (1, 5), "actual original encoded input")
    # Preserve the first-edge inherited kernel's old root input convention.
    # 45/52 is a feature of that frozen kernel, not a new remaining-budget claim.
    return owned(np.concatenate((root_features[:, :8], encoded,
        np.array([[0., 45. / 52.]], dtype="<f8")), axis=1))

def _driven(encoded, driver_raw, sign):
    if type(sign) is not int or sign not in (-1, 1):
        raise ValueError("Selected internal innovation sign")
    offset = owned(core.OFFSET * np.tanh(driver_raw[0] + sign * core.DELTA))
    return {"offset": offset, "driven": owned(encoded + offset),
            "physical_action": 1, "sign": sign}

def _path_fee(packet, decision):
    original = terminal.fees(packet, mode="static", depth=0)
    extra = route.extra_units(decision)
    return {"profile": PROFILE, "base_static_units": 15,
            "router_units": 1 if decision["router_charged"] else 0,
            "video_repair_units": 1 if decision["repair"] else 0,
            "physical_edge_units": 18 if decision["physical_edge"] else 0,
            "total_abstract_units": 15 + extra,
            "operation_fee": (15 + extra) * route.PRICE,
            "setup_fee": original["setup_fee"], "copy_fee": original["copy_fee"],
            "external_total_fee": original["external_total_fee"] + extra * route.PRICE,
            "tariff_is_not_measured_runtime": True}

def _generation_id(anchor, mode, decision, outputs, emitted, final_state,
                   kernel_identity, uniform, signal, physical_steps):
    metadata = (PROFILE, anchor.identity, mode, tuple(sorted(decision.items())),
                core.state_id(final_state), kernel_identity,
                None if uniform is None else uniform.hex())
    h = sha256(repr(metadata).encode("ascii"))
    if signal is not None:
        h.update(signal.raw.tobytes(order="C"))
        h.update(signal.probability_plus.tobytes(order="C"))
    for step in physical_steps:
        for array in step.state.arrays():
            h.update(array.tobytes(order="C"))
        for name in ("observations", "drive", "target", "velocity", "events"):
            h.update(getattr(step, name).tobytes(order="C"))
    for array in outputs:
        h.update(repr(array.shape).encode("ascii") + b"\0" + array.tobytes(order="C"))
    for raw in emitted["payloads"]:
        h.update(len(raw).to_bytes(8, "big") + raw)
    return h.hexdigest()

def execute(anchor, mode, kernel, kernel_identity, *, uniform=None, meter):
    """Execute exactly one arm from an actual retained N=1 root anchor.

    A full deployment first calls make_anchor. Offline four-arm evaluation may
    share that paid root return, but must not call the reused work free at
    deployment or use shared evaluation timing as end-to-end latency.
    """
    _meter(meter)
    validate_anchor(anchor)
    if mode not in route.MODE_NAMES:
        raise ValueError("One frozen comparison arm")
    if type(kernel) is not FrozenInnovationKernel:
        raise TypeError("The original frozen internal innovation kernel")
    kernel.check()
    if kernel.source_id != kernel_identity:
        raise ValueError("Kernel differs from the preregistered original identity")
    if mode == "hepta_continuation":
        if type(uniform) is not float or not math.isfinite(uniform) or not 0 <= uniform < 1:
            raise ValueError("One independently fixed finite F64 uniform word in [0,1)")
    elif uniform is not None:
        raise ValueError("The other arms consume no internal innovation draw")
    packet, owner = anchor.packet, anchor.owner
    geo = None if mode == "fixed_no_repair" else meter.call(
        "residual_visible_geometry", residual.geometry, packet)
    decision = meter.call("residual_route", route.choose, geo, owner.identity, mode)
    root_outputs = tuple(x[0] for x in anchor.composition.head_tape.outputs)
    video = root_outputs[3]
    state, signal, driven = anchor.initial, None, None
    physical_steps, repair_steps = [], []
    if decision["physical_edge"]:
        features = meter.call("residual_kernel_features", _kernel_features,
            anchor.composition.readout_tape.output, anchor.input_tape.output)
        signal = meter.call("residual_kernel", kernel.evaluate, features, 1)
        probability = float(signal.probability_plus[0])
        if not 0 < probability < 1:
            raise ValueError("Inherited internal innovation must retain both outcomes")
        sign = 1 if uniform < probability else -1
        driven = meter.call("residual_driven", _driven,
                           anchor.input_tape.output, owner.driver_raw, sign)
    if decision["repair"]:
        for index in range(residual.BLOCKS):
            if decision["physical_edge"]:
                # Distinct label keeps the original Meter's standalone tick
                # request complete; it must not assume an enclosing q_rollout.
                tick = meter.call("residual_physical_tick", q.step,
                                 owner.body, state, driven["driven"])
                physical_steps.append(tick)
                state = tick.state
                state.validate()
            block = meter.call("residual_video_block", residual.repair_block,
                              geo, video, index)
            repair_steps.append(block)
            video = block.video
        check = meter.call("residual_block_binding", residual.validate_completed,
                          geo, root_outputs[3], tuple(repair_steps), video)
    else:
        check = {"blocks": 0, "missing_codes": 0, "root_outputs_reused": True}
    outputs = root_outputs[:3] + (video,)
    emitted = meter.call("residual_actual_compose", media.compose, packet, outputs)
    if decision["repair"]:
        hard_check = meter.call("residual_actual_video_check",
                               residual.verify_hard_video, geo, tuple(repair_steps), emitted)
    else:
        hard_check = {"no_repair": True, "targets_read": 0}
    for m in range(3):
        _same(outputs[m], root_outputs[m], "Unedited modality " + str(m))
    fee = meter.call("residual_path_fee", _path_fee, packet, decision)
    result = {"profile": PROFILE, "anchor": anchor, "mode": mode,
        "owner_identity": owner.identity, "kernel_identity": kernel.source_id,
        "decision": decision, "geometry": geo,
        "uniform_supplied": uniform, "uniform_used": bool(decision["physical_edge"]),
        "signal": signal, "driven": driven, "physical_steps": tuple(physical_steps),
        "repair_steps": tuple(repair_steps), "final_state": state, "outputs": outputs,
        "emitted": emitted, "fees": fee, "block_check": check, "hard_check": hard_check,
        "returned_physical_ticks": len(physical_steps),
        "returned_distinct_repair_blocks": len(repair_steps),
        "deployment_root_complete_head_examples_required": 4,
        "actual_head_examples_in_this_execute": 0,
        "shared_anchor_head_work_is_charged_to_make_anchor": True,
        "old_actor_calls": 0,
        "new_neural_parameter_words": 0, "target_accesses": 0}
    result["identity"] = _generation_id(anchor, mode, decision, outputs, emitted, state,
        kernel.source_id, uniform, signal, tuple(physical_steps))
    meter.snapshot("visible_video_complete_generation", result)
    validate_anchor(anchor)
    if (len(physical_steps) != (16 if decision["physical_edge"] else 0)
            or len(repair_steps) != (16 if decision["repair"] else 0)):
        raise ValueError("Actual returned prefixes do not match the selected action")
    return result

def check_four_arms(results):
    """Target-open prerequisite for one new row; no target or bank is read."""
    if type(results) is not tuple or len(results) != 4:
        raise ValueError("All four actual complete arm returns are required")
    by_mode = {item["mode"]: item for item in results}
    if set(by_mode) != set(route.MODE_NAMES):
        raise ValueError("Exactly the preregistered four modes")
    anchor_id = results[0]["anchor"].identity
    for item in results:
        validate_anchor(item["anchor"])
        if item["anchor"].identity != anchor_id or item["target_accesses"] != 0:
            raise ValueError("Four arms must share the same target-free actual root")
        if item["identity"] != _generation_id(item["anchor"], item["mode"],
                item["decision"], item["outputs"], item["emitted"], item["final_state"],
                item["kernel_identity"], item["uniform_supplied"],
                item["signal"], item["physical_steps"]):
            raise ValueError("Complete generation changed")
    static = by_mode["fixed_no_repair"]["emitted"]["payloads"]
    repaired = by_mode["fixed_repair"]["emitted"]["payloads"]
    for item in results:
        expected = repaired if item["decision"]["repair"] else static
        if item["emitted"]["payloads"] != expected:
            raise ValueError("Repair/stop payload differs across otherwise identical arms")
    return {"anchor_identity": anchor_id,
        "observation_identity": results[0]["anchor"].packet.identity,
        "generation_identities": tuple(by_mode[m]["identity"] for m in route.MODE_NAMES),
        "same_owner": True, "same_root_words": True,
        "same_action_same_hard_payload": True, "targets_read": 0,
        "not_an_old_core_Tree": True}
