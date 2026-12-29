"""Source-only, target-free N=1 state-to-output control candidate.

No tree, target, saved reward, path label or hidden-data callback is accepted.
The caller must admit source/owner/kernel/environment and use the already
qualified group recorder. A Meter return is recorded, not necessarily durable;
this module cannot release targets or declare a completed scientific run.
"""
from hashlib import sha256
import math
import re
import numpy as np
import natural400_adaptive_actor_core as core
import natural400_input as inp
import initial_walsh_field as initial
import learned_mass_readout as readout
import natural400_heads as heads
import natural400_learned_composed as composed
import natural400_media as media
import qvi_batch as q
import video_residual as repair
from natural400_common import checked, owned, finite_all
from natural400_kernel import FrozenInnovationKernel

PROFILE = "natural400.selected-state-to-hard-output.source-candidate.v1"
MODES = ("static_head", "direct_visible_repair", "direct_root_actor", "state_prefix")
MAX_DEPTH = 2
TICKS = 16
OPERATION_LABELS = ("missing", "input", "initial", "routing_state",
    "routing_readout", "actor", "action_cdf", "innovation", "innovation_cdf",
    "driven", "physical_tick", "terminal_state", "direct_readout", "three_heads",
    "repair_geometry", "repair_block", "repair_complete", "terminal_composed",
    "compose", "hard_video_check")


def pure_operation_names():
    """A source-bound allowlist for the existing Meter, not a purity proof."""
    return tuple("prefix_" + mode + "_" + label
                 for mode in MODES for label in OPERATION_LABELS)


def choose_cdf(weights, uniform):
    """Explicit F64 fsum-normalized, left-closed/right-open bucket semantics.

    The final positive bucket absorbs the final rounding residual. This is an
    operational map on a supplied F64 draw, not an exact continuous sampler.
    """
    if (type(weights) is not tuple or not weights
            or any(type(x) is not float or not math.isfinite(x) or x < 0
                   for x in weights)):
        raise ValueError("A finite, nonnegative tuple of F64 weights is required")
    if type(uniform) is not float or not math.isfinite(uniform) or not 0 <= uniform < 1:
        raise ValueError("A previously fixed F64 draw in [0,1) is required")
    total = math.fsum(weights)
    if not math.isfinite(total) or total <= 0:
        raise ValueError("Strictly positive finite total weight")
    normalized = tuple(x / total for x in weights)
    positive = tuple(i for i, x in enumerate(normalized) if x > 0)
    if any(x > 0 and normalized[i] == 0 for i, x in enumerate(weights)):
        raise ValueError("Positive probability underflow is not silently deleted")
    if not positive:
        raise ValueError("Representable positive CDF support")
    cumulative = tuple(min(1.0, math.fsum(normalized[:i + 1]))
                       for i in range(len(normalized)))
    chosen = positive[-1]
    for i in positive[:-1]:
        if uniform < cumulative[i]:
            chosen = i
            break
    return {"weights_f64": weights, "sum_f64": total,
            "normalized_f64": normalized, "cdf_f64": cumulative,
            "uniform_f64": uniform, "chosen": chosen,
            "boundary_rule": "equality_goes_right_final_positive_bucket_closes",
            "ideal_continuous_probability_identity_claimed": False}


def _draws(values, count, label):
    if (type(values) is not tuple or len(values) != count
            or any(type(x) is not float or not math.isfinite(x) or not 0 <= x < 1
                   for x in values)):
        raise ValueError(label + " must be the fixed complete tuple of F64 draws")


def _driven(encoded, driver_raw, action, sign):
    if type(action) is not int or action not in (1, 2) or sign not in (-1, 1):
        raise ValueError("Inherited A/B action and internal innovation sign")
    offset = owned(core.OFFSET * np.tanh(driver_raw[action - 1] + sign * core.DELTA))
    driven = owned(encoded + offset)
    finite_all((offset, driven))
    return {"action": action, "sign": sign, "offset": offset, "driven": driven}


def _first_three_heads(owner, rtape):
    """Exact affine/tanh fragment, with no video-head multiplication.

    This is a distinct research return, never a forged four-head HeadTape.
    Video repair replaces every missing video coordinate, so the skipped
    neural-video values have no effect on the eventual hard payload.
    """
    heads.validate_owner(owner)
    if type(rtape) is not readout.Tape:
        raise TypeError("The actual retained learned readout is required")
    rtape.validate()
    x = owned(rtape.output)
    checked(x, (1, 16), "N=1 retained readout")
    raws = tuple(owned(x @ owner.weights[m].T + owner.biases[m]) for m in range(3))
    outputs = (owned(raws[0].reshape(1, 64, 257)),) + tuple(
        owned(np.tanh(raws[m])) for m in (1, 2))
    finite_all((*raws, *outputs))
    return {"head_owner_identity": owner.identity,
            "readout_identity": rtape.identity, "features": x,
            "raws": raws, "outputs": outputs, "computed_head_modes": (0, 1, 2),
            "video_head_computed": False}


def _same_state(a, b):
    # StateWords.arrays() returns (name,array) pairs; q.State.arrays() returns
    # bare arrays. Compare the four explicit fields instead of conflating ABIs.
    names = ("boundary", "active", "age", "escape")
    return all(x.dtype == y.dtype and x.shape == y.shape
               and x.tobytes(order="C") == y.tobytes(order="C")
               for x, y in ((getattr(a, k), getattr(b, k)) for k in names))


def _payload_identity(packet, payloads):
    h = sha256((PROFILE + ":" + packet.identity).encode("ascii"))
    for raw in payloads:
        if type(raw) is not bytes:
            raise TypeError("Actual immutable hard payload bytes")
        h.update(len(raw).to_bytes(8, "big")); h.update(raw)
    return h.hexdigest()


def generate(owner, embedding, packet, kernel, *, mode, action_uniforms,
             event_uniforms, source_manifest_sha256, meter):
    """One actual selected prefix, with separately computed static comparators.

    All numeric returns go through Meter.call before post-return assertions.
    Per-call failure accounting belongs to Meter: a function may return before
    retention fails. The local counters below only count returns delivered to
    this caller, and are complete only on normal function return.
    """
    if type(owner) is not core.Owner or type(kernel) is not FrozenInnovationKernel:
        raise TypeError("Exact published actor24 owner and innovation kernel")
    owner.validate(); kernel.check(); media.validate_packet(packet)
    checked(embedding, (1, 4, 768), "N=1 admitted public embedding")
    if mode not in MODES:
        raise ValueError("One fixed comparison mode")
    if type(source_manifest_sha256) is not str or re.fullmatch(
            r"[0-9a-f]{64}", source_manifest_sha256) is None:
        raise ValueError("Actual frozen source manifest identity")
    action_count = 2 if mode == "state_prefix" else (1 if mode == "direct_root_actor" else 0)
    event_count = 2 if mode == "state_prefix" else 0
    _draws(action_uniforms, action_count, "Action draws")
    _draws(event_uniforms, event_count, "Innovation draws")
    counts = {"input_returned": 0, "initial_returned": 0,
              "routing_readout_returned": 0, "actor_returned": 0,
              "kernel_returned": 0, "q_step_returned": 0,
              "physical_edges_returned": 0, "terminal_readout_returned": 0,
              "head_examples_returned": 0, "repair_blocks_returned": 0,
              "compose_returned": 0, "c0_calls": 0, "target_accesses": 0,
              "foundation_calls": 0}

    def call(label, fn, *args, **kwargs):
        return meter.call("prefix_" + mode + "_" + label, fn, *args, **kwargs)

    missing_row = call("missing", media.missing_fraction, packet)
    missing = owned(np.stack((missing_row,)))
    encoded, input_tape = call("input", inp.forward, owner.input_weights, embedding, missing)
    counts["input_returned"] += 1
    state, initial_tape = call("initial", initial.forward, owner.initial_weights,
        owner.body, encoded, owner.adapter, input_tape.embedding, input_tape.missing,
        source_manifest_sha256=source_manifest_sha256)
    counts["initial_returned"] += 1
    visits, segments = [], []
    used_actions = used_events = 0
    direct_repair = mode == "direct_visible_repair"
    last_routing_tape = None
    path = ()

    if mode in ("state_prefix", "direct_root_actor"):
        while len(path) < MAX_DEPTH:
            depth = len(path)
            words = call("routing_state", readout.state_words, *state.arrays())
            features, rtape = call("routing_readout", readout.forward, owner.readout_weights, words)
            counts["routing_readout_returned"] += 1
            state = q.State(*(getattr(words, k) for k in ("boundary", "active", "age", "escape")))
            af, logits, soft, policy, logs = call("actor", core.actor, owner,
                features[:, :8], features[:, 8:], encoded, depth, False)
            counts["actor_returned"] += 1
            selection = call("action_cdf", choose_cdf,
                tuple(float(v) for v in policy[0]), action_uniforms[used_actions])
            used_actions += 1
            action = selection["chosen"]
            visit = {"history": path, "state": state, "readout": rtape,
                     "actor_features": af, "logits": logits, "soft": soft,
                     "policy": policy, "log_policy": logs, "selection": selection}
            visits.append(visit)
            last_routing_tape = rtape
            if mode == "direct_root_actor":
                # A and B here share the same separately declared cheap decoder
                # intervention. This is NOT the same action semantics/law as QVI.
                direct_repair = action != 0
                break
            if action == 0:
                break
            signal = call("innovation", kernel.evaluate, af, action)
            counts["kernel_returned"] += 1
            p = float(signal.probability_plus[0])
            innovation = call("innovation_cdf", choose_cdf,
                (1.0 - p, p), event_uniforms[used_events])
            used_events += 1
            sign = -1 if innovation["chosen"] == 0 else 1
            driven = call("driven", _driven, encoded, owner.driver_raw, action, sign)
            segment_initial = state
            ticks = []
            for tick_index in range(TICKS):
                tick = call("physical_tick", q.step, owner.body, state, driven["driven"])
                counts["q_step_returned"] += 1
                ticks.append(tick); state = tick.state
                state.validate()
            segment = {"history_before": path, "action": action, "sign": sign,
                       "signal": signal, "innovation_selection": innovation,
                       "driven": driven, "initial": segment_initial,
                       "steps": tuple(ticks), "final": state}
            meter.snapshot("prefix_" + mode + "_complete_segment", segment)
            if len(ticks) != TICKS:
                raise ValueError("The actually returned segment must contain 16 ticks")
            segments.append(segment); counts["physical_edges_returned"] += 1
            path = path + ((action, sign),)

    # Forced depth-2 Emit does not call actor. Terminal heads consume the actual
    # final state; no root output/cache can be supplied through this interface.
    words = call("terminal_state", readout.state_words, *state.arrays())
    if direct_repair:
        if last_routing_tape is None:
            _, rtape = call("direct_readout", readout.forward, owner.readout_weights, words)
            counts["terminal_readout_returned"] += 1
        else:
            rtape = last_routing_tape
            if not _same_state(rtape.state, state):
                raise ValueError("Reusable root actor readout must bind this exact state")
        three = call("three_heads", _first_three_heads, owner.head_owner, rtape)
        counts["head_examples_returned"] += 3
        geo = call("repair_geometry", repair.geometry, packet)
        base = owned(np.zeros(4 * repair.FRAME, dtype="<f8"))
        video, steps = base, []
        for index in range(repair.BLOCKS):
            block = call("repair_block", repair.repair_block, geo, video, index)
            counts["repair_blocks_returned"] += 1
            steps.append(block); video = block.video
        call("repair_complete", repair.validate_completed, geo, base, tuple(steps), video)
        outputs = tuple(a[0] for a in three["outputs"]) + (video,)
        terminal = {"readout_tape": rtape, "three_heads": three, "geometry": geo,
                    "zero_unused_video_anchor": base, "repair_steps": tuple(steps),
                    "video_head_skipped": True}
    else:
        terminal = call("terminal_composed", composed.forward,
                        owner.head_owner, owner.readout_weights, words)
        counts["terminal_readout_returned"] += 1
        counts["head_examples_returned"] += 4
        outputs = tuple(a[0] for a in terminal.head_tape.outputs)
    emitted = call("compose", media.compose, packet, outputs)
    counts["compose_returned"] += 1
    if direct_repair:
        call("hard_video_check", repair.verify_hard_video, geo, tuple(steps), emitted)
    result = {"profile": PROFILE, "mode": mode, "source_manifest_sha256": source_manifest_sha256,
              "owner_identity": owner.identity, "kernel_identity": kernel.source_id,
              "packet": packet, "input_tape": input_tape, "initial_tape": initial_tape,
              "visits": tuple(visits), "segments": tuple(segments), "history": path,
              "terminal_state": state, "terminal": terminal, "outputs": outputs,
              "emitted": emitted, "payload_identity": _payload_identity(packet, emitted["payloads"]),
              "action_uniforms_supplied": action_uniforms, "event_uniforms_supplied": event_uniforms,
              "action_uniforms_used": used_actions, "event_uniforms_used": used_events,
              "returned_to_caller_counts": dict(counts), "depth": len(path),
              "forced_terminal_without_actor": mode == "state_prefix" and len(path) == MAX_DEPTH,
              "direct_repair": direct_repair, "deployment_tariff_admitted": False,
              "target_release_authorized": False,
              "recording_contract": "complete_frame_appended_not_per_call_durable"}
    meter.snapshot("prefix_" + mode + "_complete_return", result)
    owner.validate(); kernel.check(); media.validate_packet(packet)
    if (counts["q_step_returned"] != TICKS * len(path)
            or counts["physical_edges_returned"] != len(path)
            or used_events != len(path) or used_actions > action_count
            or len(emitted["payloads"]) != 4):
        raise ValueError("Actual prefix returns, draw use and hard outputs disagree")
    if mode == "state_prefix" and used_actions != min(len(path) + 1, MAX_DEPTH):
        raise ValueError("Every nonterminal policy visit must consume exactly one draw")
    if mode == "direct_root_actor" and used_actions != 1:
        raise ValueError("The root-actor direct comparator consumes one actual policy draw")
    return result
