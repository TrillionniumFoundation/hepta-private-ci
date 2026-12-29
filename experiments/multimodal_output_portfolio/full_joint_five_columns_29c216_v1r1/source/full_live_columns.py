"""Full N2 graph reverse for J plus four declared external-quality columns.

No re-generation, old LiveTape flag reset, native handle reconstruction, codec
or foundation encoder call. J is the unchanged inherited RAW eta4 objective.
The four H columns are explicitly NEW normalized path-quality CE definitions.
"""
import numpy as np
import mm4_live_reverse as old
from natural400_common import owned
import ce_columns
import quality_panel
from multi_contract import COLUMNS, MODES, TERMINALS, keep, call, failure, acknowledged


def _output_bar(gradient, frame, seed):
    if gradient is None:
        return tuple(np.zeros_like(a) for a in frame.output.rows)
    return tuple(owned(seed * a) for a in gradient)


def _row(live, i, name, row_seed, quality, total, retain):
    """Both actor-law and actually aggregated-value paths meet at shared inputs."""
    base, owner = live.base, live.actuator
    row, fees = live.rows[i], live.fees[i]
    old._validate_common(base, owner, row)
    packet, root, common = row["packet"], row["root"], row["common_static"]
    label = "full_columns." + name + ".row%d" % i
    if quality is None:
        action_bar = owned(row_seed * live.local_returns[i]["action_posterior"])
        log_bar = owned(-action_bar / 4.0)
        gradients = tuple(live.terminals[i][key]["output_gradient"] for key in TERMINALS)
        leaf_bar = np.zeros(9, dtype="<f8"); leaf_bar[0] = action_bar[0]
        extra_p = np.zeros(4, dtype="<f8")
    else:
        local, records, mode = quality
        cpb = ce_columns.pullback(local["action"], seed=row_seed)
        action_bar, log_bar = cpb["value"], cpb["log_mass"]
        gradients = tuple(v["output_gradients"][mode] for v in records)
        leaf_bar = np.zeros(9, dtype="<f8"); leaf_bar[0] = action_bar[0]
        extra_p = np.zeros(4, dtype="<f8")
        for m, event in enumerate(local["events"]):
            pb = ce_columns.pullback(event["cell"], seed=float(action_bar[m+1]))
            leaf_bar[1+2*m:3+2*m] = pb["value"]
            extra_p[m] = ce_columns.event_probability_bar(
                event["cell"], event["probability_plus"], float(action_bar[m+1]))
    critic_pb = call(retain, label+".critic_reverse", old.critic.pullback_log_policy,
                     row["critic_return"], row["policy_return"], log_bar)
    total["critic_weight"] += critic_pb["weight"]
    total["critic_bias"] += critic_pb["bias"]
    feature_bar = np.array(critic_pb["readout_features"], copy=True)
    state_bar = old._zeros_state(root.state)
    encoded_bar = np.zeros_like(root.encoded)
    common_bar = [np.array(v, copy=True) for v in _output_bar(
        gradients[0], row["frames"][("static", 15)], leaf_bar[0])]
    clocks, stencils, coefficients = [], [], []
    fee_bars = {"static15": -float(action_bar[0]) if quality is None else 0.0,
        "terminal": [], "current": [],
        "dynamic_root": -float(action_bar[1:].sum()) if quality is None else 0.0,
        "critic": -float(row_seed) if quality is None else 0.0,
        "actual_fees_are_fixed_not_updated": True}
    for m in range(4):
        pbar = float(extra_p[m])
        if quality is None:
            step = live.native_steps[i][m]
            pb = old._native_reverse(live.adapter, step, float(action_bar[m+1]),
                                      retain, label+".C0%d_reverse" % m)
            old._state_add(state_bar, old._flat_state(pb.full_state))
            leaf_bar[1+2*m:3+2*m] = pb.children[0]
            pbar += float(pb.probability_plus[0])
            # psi(state) is already inside pb.full_state. Do NOT re-add this diagnostic.
            coefficients.append(tuple(float(action_bar[m+1]*c)
                                      for c in step.steps[0].coefficient_derivatives))
            fee_bars["current"].append(float(pb.current_fee[0]))
            fee_bars["terminal"].append(-float(sum(pb.children[0])))
        else:
            fee_bars["current"].append(0.0); fee_bars["terminal"].append(0.0)
        signal = row["frames"][("paid", m, -1)].routing["signal"]
        event_bar = call(retain, label+".event%d_reverse" % m, signal.owner.pullback,
                         signal, owned(np.array([pbar], dtype="<f8")))
        feature_bar[:, :8] += event_bar[:, :8]
        encoded_bar += event_bar[:, 8:13]
        clocks.append(owned(event_bar[:, 13:]))
        for j, sign in enumerate((-1, 1)):
            index = 1+2*m+j
            frame = row["frames"][("paid", m, sign)]
            output_bar = _output_bar(gradients[index], frame, leaf_bar[index])
            local = call(retain, label+".paid%d_%d_generator" % (m, sign),
                old.actuator.pullback_continuous, base, packet, frame.composed_tape,
                frame.actuator_tape, output_bar, apply_readout=True)
            old._add_local_parameters(total, local)
            for mode in range(4):
                common_bar[mode] += local["previous_outputs"][mode]
            stencils.append(local["visible_stencil_bars"])
            physical = call(retain, label+".paid%d_%d_physics" % (m, sign),
                old.execution.pullback_paid_physics, base, owner, packet, frame, local["state"])
            total["body"] += physical["body"]; total["drive_raw"] += physical["drive_raw"]
            encoded_bar += physical["encoded"]
            old._state_add(state_bar, physical["parent_state"])
    carried = tuple(owned(v) for v in common_bar)
    for j in reversed(range(4)):
        frame = common["steps"][j]
        local = call(retain, label+".common%d" % j, old.actuator.pullback_continuous,
            base, packet, root.composed_tape, frame.actuator_tape, carried, apply_readout=False)
        old._add_local_parameters(total, local)
        feature_bar += local["feature_bar"]; carried = local["previous_outputs"]
        stencils.append(local["visible_stencil_bars"])
    original = call(retain, label+".original_head", old.heads.pullback,
        base.head_owner, root.composed_tape.head_tape, tuple(v[None, ...] for v in carried))
    feature_bar += original["features"]
    for m in range(4):
        total["head_weights"][m] += original["weights"][m]
        total["head_biases"][m] += original["biases"][m]
    rb = call(retain, label+".once_root_readout", old.readout.pullback,
              root.composed_tape.readout_tape, owned(feature_bar))
    for key in total["readout"]:
        total["readout"][key] += rb["weights"][key]
    old._state_add(state_bar, rb["state"])
    initial_pb = call(retain, label+".once_initial", old.initial.pullback,
        root.initial_tape, old.q.State(*(state_bar[k] for k in MODES)))
    total["body"] += initial_pb["body"]; total["adapter"] += initial_pb["adapter"]
    for key in total["initial"]:
        total["initial"][key] += initial_pb["initial_weights"][key]
    bridge_pb = call(retain, label+".once_input", old.input_layer.pullback, root.input_tape,
                     owned(encoded_bar+initial_pb["encoded"]))
    for key in total["input"]:
        total["input"][key] += bridge_pb[key]
    result = {"row_identity": row["identity"], "column": name,
        "terminal_weights": owned(leaf_bar), "policy_log_bar": log_bar,
        "root_state_bar": state_bar, "root_feature_bar": owned(feature_bar),
        "encoded_before_initial": owned(encoded_bar),
        "embedding": owned(bridge_pb["embedding"]+initial_pb["embedding"]),
        "embedding_input_word_identity": root.input_tape.identity,
        "embedding_cut": "exactly promoted saved unit-F32 inputs; no encoder/model/F32 reverse",
        "missing_ambient": owned(bridge_pb["missing"]+initial_pb["missing"]+
                                 critic_pb["missing_descriptor"]),
        "budget_ambient": critic_pb["budget_features"], "clock_ambient": tuple(clocks),
        "visible_stencil_ambient": tuple(stencils), "coefficient_bars_diagnostic": tuple(coefficients),
        "state_dependent_fixed_utility_chain_included": quality is None,
        "fee_bars": fee_bars, "native_vjp_calls": 4 if quality is None else 0,
        "paid_physics_vjp_calls": 8, "root_readout_vjp_calls": 1,
        "initial_vjp_calls": 1, "input_vjp_calls": 1,
        "hard_codec_derivative": False, "foundation_encoder_parameter_bars": None,
        "new_gain_flow_is_not_this_old_overwrite_graph": True}
    keep(retain, label+".complete_return", result)
    return result


def consume(live, panel, *, retain):
    """One five-column transaction consumes the same actual old LiveTape once."""
    if type(live) is not old.LiveTape or live.reversed:
        raise ValueError("One fresh live objective; no reset/copy of consumed native tape")
    retain = acknowledged(retain)
    quality_panel.validate(panel, live)
    old.native.admit(live.adapter, old.q, live=True)
    controls = tuple(row["critic_return"]["owner"] for row in live.rows)
    if len(controls) != 2 or controls[0].identity != controls[1].identity:
        raise ValueError("Same shared critic owner in both development contexts")
    # Fixed price rule, even when the realized per-row costs differ.
    for key in ("resource_policy_sha256", "old_fee_record_sha256"):
        if live.fees[0][key] != live.fees[1][key]:
            raise ValueError("Cross-row price policy mismatch")
    live.reversed = True
    completed = []
    try:
        keep(retain, "full_columns.begin", {"columns": COLUMNS, "panel_identity": panel["identity"],
            "row_identities": tuple(row["identity"] for row in live.rows),
            "actuator_identity": live.actuator.identity, "critic_identity": controls[0].identity,
            "J_definition_identity": live.terminal_definition_identity,
            "J_raw_context_value": live.context_value, "no_scientific_forward_replay": True})
        for c, name in enumerate(COLUMNS):
            quality_panel.validate(panel, live)
            parameters = old._parameter_zero(live.base, live.actuator, controls[0])
            rows = []
            if c == 0:
                value, posterior = live.context_value, live.context_posterior
            else:
                column = panel["columns"][c-1]
                value, posterior = column["context"]["value"], column["context"]["posterior"]
            for i in range(2):
                quality = None if c == 0 else (
                    column["rows"][i], panel["terminals"][i], c-1)
                rows.append(_row(live, i, name, float(posterior[i]), quality, parameters, retain))
            result = {"column": name, "value": float(value), "parameters": parameters,
                "rows": tuple(rows), "context_posterior": owned(posterior),
                "context_log_bars": (owned(-posterior/4.0) if c == 0 else
                    ce_columns.pullback(column["context"])["log_mass"]),
                "objective_kind": ("original_raw_recursive_NDU" if c == 0 else
                    "new_normalized_path_modal_gross_quality_CE"),
                "terminal_scope": (tuple(v["kind"] for row in live.terminals for v in row.values())
                                   if c == 0 else column["kind"]),
                "fixed_external_eta": 4.0, "utility_parameters_updated": False,
                "foundation_encoder_pullbacks": 0, "shared_parameters_accumulated": True,
                "float_VJP_not_an_IEEE_derivative_or_rigorous_real_enclosure": True}
            receipt = keep(retain, "full_columns."+name+".complete_return", result)
            completed.append({"name": name, "returned": result, "receipt": receipt})
        summary = {"schema": "ndu.MM4.N2.five-columns.v1", "columns": tuple(completed),
            "panel_identity": panel["identity"], "new_native_VJP_calls": 8,
            "base_identity": live.base.identity, "actuator_identity": live.actuator.identity,
            "critic_identity": controls[0].identity,
            "row_identities": tuple(row["identity"] for row in live.rows),
            "J_definition_identity": live.terminal_definition_identity,
            "new_candidate_forward_calls_in_consume": 0,
            "root_readout_calls": 10, "initial_calls": 10, "input_calls": 10,
            "paid_physics_reverse_calls": 80, "encoder_parameter_gradients_implemented": False,
            "hard_generator_gradient_claimed": False, "automatic_update_or_adoption": False}
        keep(retain, "full_columns.complete_matrix_return", summary)
        return summary
    except BaseException as exc:
        failure(retain, "full_columns.failure", exc, {
            "completed_columns": tuple((v["name"], v["receipt"]) for v in completed),
            "live_tape_permanently_consumed": True, "no_retry": True})
        raise
    finally:
        quality_panel.release(panel)


def forward_and_columns(base, owner, rows, fees, adapter, terminal_provider, quality_provider,
                        *, terminal_definition_identity, quality_definitions, retain):
    """Callable full N2 entry; requires admitted actual generated rows and native session."""
    retain = acknowledged(retain)
    live = old.forward(base, owner, rows, fees, adapter, terminal_provider,
        terminal_definition_identity=terminal_definition_identity, retain=retain)
    panel = None
    try:
        panel = quality_panel.build(live, quality_provider, quality_definitions, retain=retain)
        return consume(live, panel, retain=retain)
    except BaseException:
        live.reversed = True
        if panel is not None:
            quality_panel.release(panel)
        raise
