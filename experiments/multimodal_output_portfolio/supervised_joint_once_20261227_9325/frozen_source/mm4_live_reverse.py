"""Unexecuted MM4 integration for a declared continuous terminal objective.

Every C0 forward/factor is NEW and remains in one live native session. Old B2
records are never promoted to handles. This source does not launch processes,
open targets, run codecs, train an encoder, or authorize an optimizer step.
"""
from dataclasses import dataclass
from fractions import Fraction as F
import math
import numpy as np
import qvi_batch as q
import natural400_input as input_layer
import initial_walsh_field as initial
import learned_mass_readout as readout
import natural400_heads as heads
import natural400_objective_adaptive_actor_native as ce
import modal_native_adapter as native
import modal_finite_objective as objective
import modal_execution as execution
import modal_actuators as actuator
import visible_modal_critic as critic
from natural400_common import owned, checked
from native_c0_client import fword

MODES = ("boundary", "active", "age", "escape")
TERMINAL_KEYS = (("static", 15),) + tuple(("paid", m, s) for m in range(4) for s in (-1, 1))


def _call(retain, label, function, *args, **kwargs):
    # The future bounded wrapper must supply durable typed retention.
    retain(label + ".request", {"args": args, "kwargs": kwargs})
    try:
        returned = function(*args, **kwargs)
    except BaseException as error:
        retain(label + ".failure", {"type": type(error).__name__, "message": str(error)})
        raise
    retain(label + ".return", returned)
    return returned


def _terminal(result, frame, definition_identity):
    if (type(result) is not dict or result.get("kind") not in
            ("retained_hard_constant", "declared_smooth_terminal", "fixed_affine_terminal")
            or result.get("output_identity") != frame.output.identity
            or result.get("terminal_definition_identity") != definition_identity
            or result.get("hard_gradient") is not False or type(result.get("value")) is not F):
        raise ValueError("Exact terminal value, output and objective identities")
    if result["kind"] == "retained_hard_constant":
        if result.get("output_gradient") is not None:
            raise ValueError("No hidden generator edge for a frozen hard payoff")
    else:
        bars = result.get("output_gradient")
        if type(bars) is not tuple or len(bars) != 4:
            raise ValueError("Four complete continuous output-gradient arrays")
        for b, ref in zip(bars, frame.output.rows):
            checked(b, ref.shape, "declared terminal output gradient")
    return dict(result, output_gradient=(None if result["kind"] == "retained_hard_constant"
                                         else tuple(owned(v) for v in result["output_gradient"])))


def _same_words(left, right, label):
    if (type(left) is not np.ndarray or type(right) is not np.ndarray
            or left.shape != right.shape or left.dtype.str != right.dtype.str
            or left.tobytes(order="C") != right.tobytes(order="C")):
        raise ValueError(label)


def _same_state(left, right, label):
    for a, b in zip(left.arrays(), right.arrays()):
        _same_words(a, b, label)


def _bind_root_tapes(frame, root):
    frame.input_tape.validate(); frame.initial_tape.validate()
    if (frame.input_tape.identity != root.input_tape.identity
            or frame.initial_tape.identity != root.initial_tape.identity):
        raise ValueError("All branches must share these actual root/input tapes")
    _same_words(frame.encoded, root.encoded, "Branch encoded words differ from root")


def _validate_common(base, owner, row):
    root, common, packet = row["root"], row["common_static"], row["packet"]
    execution.validate(base, owner, packet, root)
    if (root.kind != "root" or type(common["steps"]) is not tuple
            or len(common["steps"]) != 4 or common["root"] is not root
            or common["frame"] is not common["steps"][-1]):
        raise ValueError("Exact common root and four retained actuator steps")
    root.input_tape.validate(); root.initial_tape.validate()
    if (root.input_tape.owner.identity != base.input_weights.identity
            or root.initial_tape.owner.identity != base.initial_weights.identity):
        raise ValueError("Root input/initial owners")
    _same_words(root.encoded, root.input_tape.output, "Root encoded/input output")
    for a, b, label in (
            (root.initial_tape.encoded, root.encoded, "Initial encoded"),
            (root.initial_tape.body, base.body, "Initial body"),
            (root.initial_tape.adapter, base.adapter, "Initial adapter"),
            (root.initial_tape.embedding, root.input_tape.embedding, "Initial direct embedding"),
            (root.initial_tape.missing, root.input_tape.missing, "Initial direct missing")):
        _same_words(a, b, label)
    _same_state(root.state, root.initial_tape.state, "Root initial state words")
    previous = root
    for m, frame in enumerate(common["steps"]):
        execution.validate(base, owner, packet, frame)
        _bind_root_tapes(frame, root)
        _same_state(frame.state, root.state, "Common root state words")
        if (frame.kind != "direct" or frame.action != m+1
                or frame.composed_tape is not root.composed_tape
                or frame.actuator_tape["previous"].identity != previous.output.identity):
            raise ValueError("Actual common previous-output chain")
        previous = frame
    if row["frames"][("static", 15)].output.identity != common["frame"].output.identity:
        raise ValueError("Stop15 must equal the common all-four output")
    stop = row["frames"][("static", 15)]
    execution.validate(base, owner, packet, stop); _bind_root_tapes(stop, root)
    if stop.kind != "static_subset" or stop.action != 15:
        raise ValueError("The Stop frame must be actual static subset15")
    _same_state(stop.state, root.state, "Stop15 root state words")
    actor_inputs = None
    for m in range(4):
        for sign in (-1, 1):
            frame = row["frames"][("paid", m, sign)]
            execution.validate(base, owner, packet, frame); _bind_root_tapes(frame, root)
            if (frame.kind != "paid" or frame.action != m+1 or frame.sign != sign
                    or frame.routing["sign"] != sign
                    or frame.actuator_tape["previous"].identity != common["frame"].output.identity):
                raise ValueError("Actual paid key/action/sign and common previous output")
            _same_state(frame.trace.initial, root.state, "Paid trace initial/root mismatch")
            _same_words(frame.trace.inputs,
                np.broadcast_to(frame.routing["driven"]["driven"], (16, 1, 5)),
                "Actual held inputs for all16 paid ticks")
            features = frame.routing["actor_return"][0]
            _same_words(features[:, :8], root.composed_tape.head_tape.features[:, :8],
                        "Kernel boundary input is from this root")
            _same_words(features[:, 8:13], root.encoded, "Kernel encoded input is from this root")
            if actor_inputs is None:
                actor_inputs = features
            else:
                _same_words(features, actor_inputs, "All conditional laws use this same root input")
    critic_owner = row["critic_return"]["owner"]
    if critic_owner.base_identity != base.identity or critic_owner.actuator_identity != owner.identity:
        raise ValueError("Critic must bind the current complete generator owner")


@dataclass
class LiveTape:
    base: object
    actuator: object
    rows: tuple
    fees: tuple
    adapter: object
    terminals: tuple
    native_steps: tuple
    local_returns: tuple
    context_logs: np.ndarray
    context_value: float
    context_posterior: np.ndarray
    terminal_definition_identity: str
    reversed: bool = False


def forward(base, owner, rows, fees, adapter, terminal_provider, *,
            terminal_definition_identity, retain):
    """Fresh objective over admitted physical/output tapes; no generation."""
    if (type(rows) is not tuple or len(rows) != 2 or type(fees) is not tuple or len(fees) != 2
            or rows[0]["identity"] == rows[1]["identity"] or not callable(terminal_provider)
            or type(terminal_definition_identity) is not str or len(terminal_definition_identity) != 64):
        raise ValueError("Fixed two rows and separately admitted terminal")
    fee_identities = tuple(objective.fee_identity(row_fees) for row_fees in fees)
    for key in ("resource_policy_sha256", "old_fee_record_sha256"):
        if fees[0][key] != fees[1][key]:
            raise ValueError("One frozen price rule across both context rows")
    # Different realized per-row costs are legal under the same frozen rule.
    # Admit the complete pair before any terminal or native-session request.
    native.admit(adapter, q, live=True)
    base.validate(); owner.validate()
    terminal_rows, all_steps, local = [], [], []
    for i, (row, row_fees) in enumerate(zip(rows, fees)):
        packet, root = row["packet"], row["root"]
        _validate_common(base, owner, row)
        fid = fee_identities[i]
        critic.validate_return(row["critic_return"])
        critic.validate_policy(row["policy_return"], row["critic_return"]["identity"])
        if row["critic_return"]["frame_identity"] != row["common_static"]["frame"].identity:
            raise ValueError("Critic must consume the same current root features")
        terminals = {}
        for key in TERMINAL_KEYS:
            frame = row["frames"][key]
            execution.validate(base, owner, packet, frame)
            result = _call(retain, "row%d.terminal.%s" % (i, repr(key)),
                           terminal_provider, i, key, frame)
            terminals[key] = _terminal(result, frame, terminal_definition_identity)
        action_values = [float(terminals[("static", 15)]["value"]-row_fees["static_total"][15])]
        steps = []
        for m in range(4):
            minus, plus = (row["frames"][("paid", m, sign)] for sign in (-1, 1))
            signal = minus.routing["signal"]; p = float(signal.probability_plus[0])
            if (plus.routing["signal"].probability_plus.tobytes() != signal.probability_plus.tobytes()
                    or plus.routing["signal"].owner.source_id != signal.owner.source_id):
                raise ValueError("Same conditioned event law in both branches")
            children = tuple(float(terminals[("paid", m, sign)]["value"]-row_fees["terminal"][m])
                             for sign in (-1, 1))
            binding = {"tree_identity": row["identity"], "owner_identity": root.base_identity,
                "input_identity": root.input_tape.identity, "node_identity": root.identity,
                "kernel_source_id": signal.owner.source_id, "path": (), "action": m+1,
                "probability_words": (fword(p),), "actuator_owner_identity": root.actuator_identity,
                "critic_owner_identity": row["critic_return"]["owner"].identity,
                "resource_policy_identity": fid,
                "modal_output_root_identity": row["common_static"]["frame"].output.identity}
            retain("row%d.C0%d.request" % (i, m), {"children": children, "probability": p,
                "conditioning": binding, "current_fee": row_fees["current"][m]})
            try:
                step = adapter.forward(root.state, (children,), (p,),
                    bounds=adapter.driver.ContinuationBox(-.35, 1.),
                    current_fees=(float(row_fees["current"][m]),), conditioning=binding)
            except BaseException as error:
                retain("row%d.C0%d.failure" % (i, m),
                       {"type": type(error).__name__, "message": str(error)})
                raise
            retain("row%d.C0%d.return" % (i, m), ce._step_record(step))
            steps.append(step)
            action_values.append(float(step.values[0])-float(row_fees["dynamic_root"]))
        values = owned(np.asarray(action_values, dtype="<f8"))
        logs = row["policy_return"]["log_policy"]
        value, posterior = _call(retain, "row%d.action_CE" % i, ce._ce, logs[None, :], values[None, :])
        public = {"row_identity": row["identity"], "action_values": values,
            "routing_log_words": owned(logs), "action_posterior": owned(posterior[0]),
            "value": float(value[0])-float(row_fees["critic"]), "fee_identity": fid,
            "terminal_definition_identity": terminal_definition_identity}
        retain("row%d.scalar_return" % i, public)
        terminal_rows.append(terminals); all_steps.append(tuple(steps)); local.append(public)
    # Retain new actual context words; never infer the absent historical word.
    context_logs = owned(np.full((1, 2), -np.log(2), dtype="<f8"))
    context_values = owned(np.asarray([r["value"] for r in local], dtype="<f8")[None, :])
    value, posterior = _call(retain, "context.CE", ce._ce, context_logs, context_values)
    retain("complete_live_scalar_forward", {"value": float(value[0]), "context_log_words": context_logs,
        "context_posterior": owned(posterior[0]), "local_returns": tuple(local),
        "new_LINEARIZE_calls": 8, "new_VJP_calls": 0,
        "terminal_definition_identity": terminal_definition_identity,
        "old_native_handle_reused": False, "hard_generator_gradient_claimed": False})
    return LiveTape(base, owner, rows, fees, adapter, tuple(terminal_rows), tuple(all_steps),
                    tuple(local), context_logs, float(value[0]), owned(posterior[0]),
                    terminal_definition_identity)


def _zeros_state(state):
    return {k: np.zeros_like(v) for k, v in zip(MODES, state.arrays())}


def _state_add(target, values):
    if type(values) is q.State:
        values = dict(zip(MODES, values.arrays()))
    for key in MODES:
        target[key] += values[key]


def _flat_state(values):
    a = np.asarray(values, dtype="<f8")
    if a.shape != (1, 400):
        raise ValueError("Complete native 400-state cotangent")
    return {"boundary": a[:, :8], "active": a[:, 8:328].reshape(1, 8, 40),
            "age": a[:, 328:392].reshape(1, 8, 8), "escape": a[:, 392:400]}


def _terminal_bar(terminal, frame, seed):
    if terminal["kind"] == "retained_hard_constant":
        return tuple(np.zeros_like(x) for x in frame.output.rows)
    return tuple(owned(seed*b) for b in terminal["output_gradient"])


def _parameter_zero(base, owner, control):
    return {
        "body": np.zeros_like(base.body), "adapter": np.zeros_like(base.adapter),
        "input": {k: np.zeros_like(v) for k, v in base.input_weights.arrays()},
        "initial": {k: np.zeros_like(v) for k, v in base.initial_weights.arrays()},
        "readout": {"potentials": np.zeros_like(base.readout_weights.potentials),
                    "mix": np.zeros_like(base.readout_weights.mix)},
        "head_weights": [np.zeros_like(v) for v in base.head_owner.weights],
        "head_biases": [np.zeros_like(v) for v in base.head_owner.biases],
        "text_weight": np.zeros_like(owner.text_owner.weight),
        "text_bias": np.zeros_like(owner.text_owner.bias),
        "numeric_weights": [np.zeros_like(v) for v in owner.weights],
        "numeric_biases": [np.zeros_like(v) for v in owner.biases],
        "drive_raw": np.zeros_like(owner.drive_raw),
        "critic_weight": np.zeros_like(control.weight), "critic_bias": np.zeros_like(control.bias),
        "inactive_old_driver_raw": np.zeros_like(base.driver_raw),
        "inactive_old_actor_w": np.zeros_like(base.actor_w),
        "inactive_old_actor_b": np.zeros_like(base.actor_b),
        "inactive_old_actor_mass": np.zeros_like(base.actor_mass)}


def _add_local_parameters(total, local):
    for key in ("text_weight", "text_bias"):
        total[key] += local[key]
    for key in ("head_weights", "head_biases", "numeric_weights", "numeric_biases"):
        for i, value in enumerate(local[key]):
            total[key][i] += value
    if local["readout_weights"] is not None:
        for key in total["readout"]:
            total["readout"][key] += local["readout_weights"][key]


def _native_reverse(adapter, step, seed, retain, label):
    # Plain projections only. Do not retain live adapters/modules/processes.
    retain(label + ".request", {"step": ce._step_record(step), "seed": seed})
    try:
        pb = adapter.pullback(step, (seed,))
    except BaseException as error:
        retain(label + ".failure", {"type": type(error).__name__, "message": str(error)})
        raise
    retain(label + ".return", {"full_state": pb.full_state, "children": pb.children,
        "probability_plus": pb.probability_plus, "current_fee": pb.current_fee,
        "features": pb.features, "profile": pb.profile, "layout": pb.layout})
    return pb


def _row_reverse(live, i, seed, total, retain):
    base, owner = live.base, live.actuator
    row, fees, terminal = live.rows[i], live.fees[i], live.terminals[i]
    _validate_common(base, owner, row)
    packet, root, common = row["packet"], row["root"], row["common_static"]
    action_bar = seed*live.local_returns[i]["action_posterior"]
    log_bar = owned(-action_bar/4.)
    critic_pb = _call(retain, "row%d.critic_reverse" % i, critic.pullback_log_policy,
        row["critic_return"], row["policy_return"], log_bar)
    total["critic_weight"] += critic_pb["weight"]; total["critic_bias"] += critic_pb["bias"]
    feature_bar = np.array(critic_pb["readout_features"], copy=True)
    state_bar = _zeros_state(root.state); encoded_bar = np.zeros_like(root.encoded)
    common_bar = [np.array(v, copy=True) for v in _terminal_bar(
        terminal[("static", 15)], row["frames"][("static", 15)], action_bar[0])]
    clock_bars = []; stencil_bars = []; coefficients = []
    fee_bars = {"static15": -float(action_bar[0]), "terminal": [], "current": [],
        "dynamic_root": -float(action_bar[1:].sum()), "critic": -float(seed)}
    for m, step in enumerate(live.native_steps[i]):
        pb = _native_reverse(live.adapter, step, float(action_bar[m+1]), retain,
                             "row%d.C0%d_reverse" % (i, m))
        _state_add(state_bar, _flat_state(pb.full_state))
        # These coefficient bars are diagnostic only: their state chain is
        # already included in pb.full_state and must not be added a second time.
        coefficients.append(tuple(float(action_bar[m+1]*c) for c in step.steps[0].coefficient_derivatives))
        fee_bars["current"].append(float(pb.current_fee[0]))
        fee_bars["terminal"].append(-float(sum(pb.children[0])))
        signal = row["frames"][("paid", m, -1)].routing["signal"]
        event_bar = _call(retain, "row%d.event%d_reverse" % (i, m),
            signal.owner.pullback, signal, owned(np.asarray(pb.probability_plus, dtype="<f8")))
        # actor()[0] = boundary8, encoded5, clock2. Old actor weights and its
        # mass residual are absent from this consumed array.
        feature_bar[:, :8] += event_bar[:, :8]
        encoded_bar += event_bar[:, 8:13]; clock_bars.append(owned(event_bar[:, 13:]))
        for j, sign in enumerate((-1, 1)):
            frame = row["frames"][("paid", m, sign)]
            output_bar = _terminal_bar(terminal[("paid", m, sign)], frame, pb.children[0][j])
            local = _call(retain, "row%d.paid%d_%d_generator_reverse" % (i, m, sign),
                actuator.pullback_continuous, base, packet, frame.composed_tape,
                frame.actuator_tape, output_bar, apply_readout=True)
            _add_local_parameters(total, local)
            for mode in range(4):
                common_bar[mode] += local["previous_outputs"][mode]
            stencil_bars.append(local["visible_stencil_bars"])
            physical = _call(retain, "row%d.paid%d_%d_physics_reverse" % (i, m, sign),
                execution.pullback_paid_physics, base, owner, packet, frame, local["state"])
            total["body"] += physical["body"]; total["drive_raw"] += physical["drive_raw"]
            encoded_bar += physical["encoded"]; _state_add(state_bar, physical["parent_state"])
    # Merge all siblings before reversing the common previous-output chain.
    # Defer root readout until critic/event/generator feature bars meet.
    carried = tuple(owned(v) for v in common_bar)
    for index in reversed(range(4)):
        frame = common["steps"][index]
        local = _call(retain, "row%d.common%d_reverse" % (i, index),
            actuator.pullback_continuous, base, packet, root.composed_tape,
            frame.actuator_tape, carried, apply_readout=False)
        _add_local_parameters(total, local)
        feature_bar += local["feature_bar"]; carried = local["previous_outputs"]
        stencil_bars.append(local["visible_stencil_bars"])
    original = _call(retain, "row%d.original_head_reverse" % i, heads.pullback,
        base.head_owner, root.composed_tape.head_tape, tuple(v[None, ...] for v in carried))
    feature_bar += original["features"]
    for m in range(4):
        total["head_weights"][m] += original["weights"][m]
        total["head_biases"][m] += original["biases"][m]
    rb = _call(retain, "row%d.root_readout_reverse" % i, readout.pullback,
               root.composed_tape.readout_tape, feature_bar)
    for key in total["readout"]:
        total["readout"][key] += rb["weights"][key]
    _state_add(state_bar, rb["state"])
    initial_pb = _call(retain, "row%d.initial_reverse" % i, initial.pullback, root.initial_tape,
                       q.State(*(state_bar[k] for k in MODES)))
    total["body"] += initial_pb["body"]; total["adapter"] += initial_pb["adapter"]
    for key in total["initial"]:
        total["initial"][key] += initial_pb["initial_weights"][key]
    bridge_pb = _call(retain, "row%d.input_reverse" % i, input_layer.pullback, root.input_tape,
                      owned(encoded_bar+initial_pb["encoded"]))
    for key in total["input"]:
        total["input"][key] += bridge_pb[key]
    result = {"root_state_bar": state_bar, "root_feature_bar": owned(feature_bar),
        "encoded_before_initial": owned(encoded_bar),
        "embedding": owned(bridge_pb["embedding"]+initial_pb["embedding"]),
        "missing_ambient": owned(bridge_pb["missing"]+initial_pb["missing"]+
                                  critic_pb["missing_descriptor"]),
        "budget_ambient": critic_pb["budget_features"], "clock_ambient": tuple(clock_bars),
        "visible_stencil_ambient": tuple(stencil_bars), "coefficient_bars": tuple(coefficients),
        "fee_bars": fee_bars, "event_law_frozen_parameter_bars_not_requested": True,
        "root_readout_calls": 1, "initial_calls": 1, "input_calls": 1,
        "paid_trace_reverse_calls": 8, "native_VJP_calls": 4,
        "discrete_mask_budget_clock_optimized": False}
    retain("row%d.complete_reverse_return" % i, result)
    return result


def pullback(live, *, seed=1.0, retain):
    if type(live) is not LiveTape or live.reversed:
        raise ValueError("One reverse per fresh live objective")
    if not math.isfinite(seed):
        raise ValueError("Finite scalar cotangent")
    native.admit(live.adapter, q, live=True)
    live.reversed = True  # A partial failed reverse is retained, never retried.
    controls = tuple(row["critic_return"]["owner"] for row in live.rows)
    if controls[0].identity != controls[1].identity:
        raise ValueError("One shared critic owner")
    parameters = _parameter_zero(live.base, live.actuator, controls[0])
    rows = tuple(_row_reverse(live, i, float(seed*live.context_posterior[i]), parameters, retain)
                 for i in range(2))
    result = {"schema": "ndu.full-pullback.MM4-live-bars.v1", "parameters": parameters,
        "rows": rows, "context_log_bars": owned(-seed*live.context_posterior/4.),
        "terminal_definition_identity": live.terminal_definition_identity,
        "new_native_forward_calls": 8, "new_native_VJP_calls": 8,
        "foundation_encoder_pullbacks": 0, "hard_generator_gradient": False,
        "IEEE_graph_gradient": False, "shared_parameter_optimizer_step": False,
        "inactive_old_blocks_have_structural_zero_bars": (
            "driver_raw", "actor_w", "actor_b", "actor_mass")}
    retain("complete_live_pullback_return", result)
    return result
