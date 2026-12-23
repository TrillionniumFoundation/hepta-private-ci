"""One fixed train-input state-retention measurement; no heads or optimizer."""
from time import perf_counter
import numpy as np
import torch
from measurement_geometry import pack, compare_words, geometry_record, CONTEXTS

STEPS = 4
BASE_NAMES = ("adapter_w", "adapter_b", "flow1_w", "flow1_b", "flow2_w", "flow2_b")


class NonheadView:
    """Use unchanged NeuralMedia methods with only their six required blocks."""
    def __init__(self, inputs, neural_module):
        self.kind = neural_module.NeuralMedia
        self.static = False
        self.weights = {name: torch.from_numpy(np.array(
            inputs.parameters["base."+name], dtype=np.float32, copy=True))
            for name in BASE_NAMES}

    def linear(self, prefix, value):
        return self.kind.linear(self, prefix, value)

    def initial(self, embedding, mask):
        return self.kind.initial(self, embedding, mask)

    def advance(self, hidden, action, feedback, remaining, mask):
        return self.kind.advance(self, hidden, action, feedback, remaining, mask)


def immutable64(value):
    a = np.asarray(value, dtype=np.float64, order="C")
    if not np.isfinite(a).all():
        raise ArithmeticError("Nonfinite new physical state")
    return np.frombuffer(a.tobytes(), np.float64).reshape(a.shape)


def f32_tensor_words(value):
    if (value.dtype != torch.float32 or value.device.type != "cpu"
            or not bool(torch.isfinite(value).all())):
        raise ValueError("Actual finite CPU F32 tensor required")
    return value.detach().contiguous().numpy().astype("<f4", copy=False).tobytes()


def tensor_copy64_to32(value):
    # Exact operation sequence of the original phase_initial.tensor_copy.
    result = torch.from_numpy(np.array(
        value, dtype=np.float64, order="C", copy=True)).to(dtype=torch.float32)
    if not bool(torch.isfinite(result).all()):
        raise ArithmeticError("F32 phase readout overflow")
    return result


@torch.no_grad()
def run_measurement(inputs, neural_module, vector_engine, carry_engine, emit):
    """Caller binds source/input bytes and retains each create-only record.

    inputs is produced by measurement_inputs.read_inputs. Only saved training
    embeddings, nonhead words, old state words and public observations enter.
    No target is opened.
    """
    if not callable(emit):
        raise TypeError("A create-only retaining record sink is required")
    inputs.check_unchanged()
    if tuple(inputs.context_order) != CONTEXTS:
        raise ValueError("Only the fixed training contexts 8 through 15")
    carry_engine._guard()
    if (vector_engine.signature != carry_engine.signature
            or vector_engine.network.signature() != vector_engine.signature
            or repr(vector_engine.signature) != inputs.phase_signature_repr):
        raise ValueError("Both paths require the same unchanged physical profile")
    if torch.get_default_dtype() != torch.float32:
        raise ValueError("Original CPU F32 default required")
    started = perf_counter()
    model = NonheadView(inputs, neural_module)
    if f32_tensor_words(model.weights["flow1_w"][:, 21:37]) != bytes(512*4):
        raise ValueError("All 512 original feedback coefficients must be positive-zero words")
    body = vector_engine.scalar.check_body({
        "U_0": np.zeros((4, 1), np.float64),
        "bias_0": inputs.parameters["phase.bias_0"].astype(np.float64),
        "U_1": inputs.parameters["phase.U_1"].astype(np.float64),
        "bias_1": inputs.parameters["phase.bias_1"].astype(np.float64)})
    root_states, root32, legacy = [], [], np.empty((8, 4, 2, 16), np.float32)
    root_comparisons, legacy_comparisons, timing = [], [], {
        "adapter_forward_seconds": 0., "initial_phase_seconds": 0.,
        "legacy_advance_seconds": 0., "carry_forward_seconds": 0.,
        "geometry_seconds": 0.}
    retained = []

    def push(name, value):
        if name in retained:
            raise ValueError("Duplicate measurement record")
        emit(name, pack(value))
        retained.append(name)

    push("INPUT_BINDINGS.json", dict(schema="continuous-carry-measurement-inputs-v1",
        binding=inputs.binding, context_order=list(CONTEXTS),
        nonhead_parameter_names=list(inputs.parameters),
        feedback_columns_exact_positive_zero=True,
        labels_targets_media_heads_and_policy_not_inputs=True,
        root_physical_state_source="new execution, not a recovered historical F64 trace"))

    for i, context in enumerate(CONTEXTS):
        embedding = torch.from_numpy(np.array(inputs.embeddings[i], np.float32, copy=True))
        mask = torch.from_numpy(np.array(inputs.masks[i], np.float32, copy=True))
        tick = perf_counter()
        hidden = model.initial(embedding, mask)
        adapter_seconds = perf_counter()-tick
        timing["adapter_forward_seconds"] += adapter_seconds
        hidden64 = np.array(hidden.detach().to(dtype=torch.float64).numpy(),
                            dtype=np.float64, order="C", copy=True).reshape(1, 16)
        if np.max(np.abs(hidden64)) > 1:
            raise ValueError("Original initial phase encoder contract exceeded")
        initial = -.2 + .1*hidden64.reshape(1, 2, 4, 2)
        tick = perf_counter()
        trace = vector_engine.run(np.zeros((STEPS, 1, 1), np.float64), body, initial)
        phase_seconds = perf_counter()-tick
        timing["initial_phase_seconds"] += phase_seconds
        root = immutable64(trace.final_state)
        latent64 = (root.reshape(1, 16)-(-.2))/.1
        h = tensor_copy64_to32(latent64)[0]
        h32 = np.frombuffer(f32_tensor_words(h), "<f4").copy()
        root_states.append(root[0])
        root32.append(h32)
        comparison = compare_words(h32, inputs.historical_roots[i])
        root_comparisons.append(comparison)
        push("roots/context_%02d.json" % context, dict(
            context_index=context, new_execution=True,
            adapter_output_f32_words=f32_tensor_words(hidden).hex(),
            initial_state=initial, full_original_vector_trace=trace,
            physical_final=root, readout_f64=latent64, readout_f32=h32,
            historical_root=inputs.historical_roots[i], comparison=comparison,
            adapter_seconds=adapter_seconds, initial_phase_seconds=phase_seconds))
        rows = []
        for action in range(4):
            for sign_index, sign in enumerate((-1, 1)):
                feedback64 = inputs.feedback[i, action, sign_index]
                # Original build_tree: observation = h0.new_tensor(saved_feedback).
                observation = h.new_tensor(feedback64.tolist())
                tick = perf_counter()
                advanced = model.advance(h, action, observation, 1, mask)
                seconds = perf_counter()-tick
                timing["legacy_advance_seconds"] += seconds
                value = np.frombuffer(f32_tensor_words(advanced), "<f4").copy()
                legacy[i, action, sign_index] = value
                historical = inputs.historical_children[i, action, sign_index]
                compared = compare_words(value, historical)
                legacy_comparisons.append(compared)
                rows.append(dict(action=action, innovation=sign, remaining_after_action=1,
                    feedback_saved_f64=feedback64,
                    feedback_actual_f32_words=f32_tensor_words(observation).hex(),
                    input_hidden_f32=h32, output_hidden_f32=value,
                    historical_child=historical, comparison=compared,
                    forward_seconds=seconds))
        push("legacy/context_%02d.json" % context, dict(
            context_index=context, rows=rows, actual_advance_calls=8,
            body_used=False, state_semantics="original F32 MLP replacement"))

    roots = immutable64(np.asarray(root_states))
    root32 = np.asarray(root32, np.float32)
    before_words = roots.tobytes()
    tick = perf_counter()
    transition = carry_engine.step(roots, np.zeros((8, 1), np.float64), body, steps=STEPS)
    timing["carry_forward_seconds"] = perf_counter()-tick
    if roots.tobytes() != before_words:
        raise AssertionError("The common root state was modified")
    carried64 = carry_engine.readout(transition.final)
    carried32 = np.frombuffer(f32_tensor_words(tensor_copy64_to32(carried64)),
                             "<f4").reshape(8, 16).copy()
    for i, context in enumerate(CONTEXTS):
        push("carry/context_%02d.json" % context, dict(
            context_index=context, physical_initial=roots[i],
            full_original_scalar_trace=transition.traces[i],
            physical_final=transition.final[i],
            readout_f64=carried64[i], readout_f32=carried32[i],
            held_input=transition.held_input[i], steps=STEPS,
            actual_scalar_trajectory_count=1, logical_paired_branches=8,
            next_physical_state_is_f64_final_not_f32_readout=True))
    pairs = [dict(context_index=c, action=a, innovation=s,
                  remaining_after_action=1, root_record="roots/context_%02d.json" % c,
                  legacy_record="legacy/context_%02d.json" % c,
                  legacy_row=2*a+j, carry_record="carry/context_%02d.json" % c,
                  carry_is_shared_zero_drive_for_all_actions_and_innovations=True)
             for c in CONTEXTS for a in range(4) for j, s in enumerate((-1, 1))]
    push("PAIRED_INDEX.json", dict(logical_pairs=pairs,
        distinct_training_contexts=8, sampling_independence_claimed=False,
        repeated_branch_records_are_independent=False,
        carry_scalar_trajectories=8, legacy_advance_calls=64,
        action_feedback_drive_effect_measured=False))

    root64 = carry_engine.readout(roots)
    matrices = [("root_f64", root64, root64), ("root_f32", root32, root32)]
    matrices += [("legacy_a%d_sign%s_f32" % (a, "minus" if j == 0 else "plus"),
                  legacy[:, a, j], root32) for a in range(4) for j in range(2)]
    matrices += [("carry_f64", carried64, root64), ("carry_f32", carried32, root32)]
    tick = perf_counter()
    for name, matrix, reference in matrices:
        push("geometry/"+name+".json", geometry_record(name, matrix, reference))
    timing["geometry_seconds"] = perf_counter()-tick
    inputs.check_unchanged()
    for name in BASE_NAMES:
        if f32_tensor_words(model.weights[name]) != inputs.parameter_words["base."+name]:
            raise AssertionError("A fixed nonhead parameter changed")
    carry_engine._guard()
    if vector_engine.network.signature() != vector_engine.signature:
        raise AssertionError("Initial physical profile changed")

    summary = dict(schema="continuous-carry-paired-state-measurement-v1",
        completed=True, outer_source_and_input_postchecks_required=True,
        retained_json_records=39, contexts=list(CONTEXTS), logical_pairs=64,
        original_adapter_calls=8, original_initial_phase_calls=8,
        original_initial_phase_batch_size=1, legacy_advance_calls=64,
        carry_step_calls=1, carry_scalar_trajectories=8,
        macro_steps_per_trajectory=STEPS, root_comparisons=root_comparisons,
        legacy_comparisons=legacy_comparisons,
        historical_root_words_all_equal=all(x["words_equal"] for x in root_comparisons),
        historical_child_words_all_equal=all(x["words_equal"] for x in legacy_comparisons),
        carry_work=dict(transition.work), timing=timing,
        total_function_seconds_before_summary_emit=perf_counter()-started,
        timing_is_not_a_fair_cached_speed_comparison=True,
        registered_adapter_dense_macs=8*4*4*768,
        registered_legacy_dense_macs=64*(32*44+16*32),
        dense_macs_exclude_activations_phase_and_retention=True,
        body_trainable_coordinates=24, external_U0_coordinates_fixed_zero=4,
        new_parameters_or_rng_or_optimizer_calls=0,
        media_head_policy_reward_ndu_calls=0,
        foundation_encoder_calls=0,
        feedback_drive_effect_claimed=False, semantic_improvement_claimed=False,
        historical_f64_physical_trace_recovered=False,
        scope="new common root; original MLP versus zero-drive complete-state continuation")
    if len(retained) != 38:
        raise AssertionError("Every fixed measurement record must be retained")
    push("SUMMARY.json", summary)
    return summary
