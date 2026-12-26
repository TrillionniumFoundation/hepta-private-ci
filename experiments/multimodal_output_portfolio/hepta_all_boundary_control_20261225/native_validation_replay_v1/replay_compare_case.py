"""One retained context, one frozen mode, one delegated reference execution."""
import numpy as np
from replay_inputs import VISIBLE, identity, words


def physical_state(check, name, state, q):
    state = np.asarray(state)
    check.equal(name+"_boundary_in_domain", True, bool(np.all((state[:8] >= q.LOW) & (state[:8] <= q.LOW+q.SPAN))))
    check.equal(name+"_nonnegative_mass", True, bool(np.all(state[8:] >= 0)))
    mass = state[8:328].reshape(8, 40).sum(axis=1)+state[328:392].reshape(8, 8).sum(axis=1)+state[392:]
    check.close(name+"_unit_mass", np.ones(8), mass)


def physical_law(check, name, probabilities):
    values = np.asarray(probabilities)
    check.equal(name+"_nonnegative", True, bool(np.all(values >= 0)))
    check.close(name+"_normalized", 1., float(values.sum()))


def cdf_diagnostic(support, reference, actual, uniform):
    record = support.cdf_record(reference, actual, uniform)
    a, b = np.cumsum(reference), np.cumsum(actual)
    a[-1], b[-1] = 1., 1.
    record.update(reference_choice=int(np.sum(uniform >= a)),
                  native_choice=int(np.sum(uniform >= b)),
                  boundary_rule="u >= cumulative probability advances to the next category; last CDF = 1")
    return record


def compare(native, request, inputs, row, mode, parameters, mean, binding,
            export_manifest, encoder_digest, prior_initial_digest, modules,
            support, Checks, historical, directory):
    _, inference, _, q, runtime, _ = modules
    observed = inputs["observed"][row]
    token_uniform = float(inputs["token_uniforms"][row])
    controls = inputs["policy_uniforms"][row] if mode == 0 else np.zeros(2)
    options = {"policy_uniforms": controls[None]} if mode == 0 else {}
    with support.trace_execution(q, runtime) as trace:
        result = inference.infer_controlled(parameters, mean, observed[None],
            mode="sampled" if mode == 0 else "greedy", token_uniforms=np.array([token_uniform]), **options)
    check = Checks()
    identities = {"schema": "hepta.hcsn.qvi.all-boundary-control-native-probe.v2", "profile": support.PROFILE,
        "model_digest": binding["output_model_digest"], "control_digest": export_manifest["control_sha256"],
        "binding": binding, "source_digest": request[12:44].hex(),
        "input_digest": support.sha(b"hepta.hcsn.qvi.observed-checkerboard.v1"+words(observed)),
        "request_digest": support.sha(request), "model_f64_roundtrip": True, "control_f64_roundtrip": True,
        "mode": mode, "token_uniform": token_uniform, "policy_uniforms": controls.tolist(),
        "initial_encoder_digest": encoder_digest, "authority": "deny_all"}
    for name, expected in identities.items():
        check.equal(name, expected, native[name])
    check.equal("observed_word_identity", words(observed).hex(), words(native["observed_pixels"]).hex())
    check.equal("uniform_word_identity", words(np.r_[token_uniform, controls]).hex(),
                words(np.r_[native["token_uniform"], native["policy_uniforms"]]).hex())
    first = support.state_flat(native["decisions"][0]["state_before"])
    initial_digest = support.sha(b"hepta.hcsn.qvi.initial-state-words.v1"+words(first))
    check.equal("initial_state_digest", initial_digest, native["initial_state_digest"])
    if prior_initial_digest is not None:
        check.equal("initial_state_same_between_modes", prior_initial_digest, initial_digest)
    check.close("initial_state", trace["initial"], first)
    generation = int(result["generations"][0])
    route = result["routes"][0, :generation].tolist()
    charged, calls = int(result["charged_work"][0]), int(result["controller_calls"][0])
    exact = {"route": route, "executed_ticks": result["qvi_tick_examples"],
        "inner_base_charged_units": 3+16*generation, "charged_units": charged,
        "remaining_units": 38-charged, "controller_calls": calls,
        "initialization_calls": 1, "paired_head_calls": 1,
        "sampled_token": int(result["sampled_tokens"][0])}
    for name, expected in exact.items():
        check.equal(name, expected, native[name])
    for name, expected in {"initial_calls": 1, "head_calls": 1,
                           "actor_calls": calls, "tick_calls": 16*generation}.items():
        check.equal("reference_spy_"+name, expected, trace[name])
    check.equal("reference_integer_fee", 4+17*generation, charged)
    check.equal("reference_decision_count", generation+1, calls)
    values = {"encoded": trace["encoded"], "state": result["terminal_state"][0],
        "boundary_features": 2*(result["terminal_state"][0, :8]-q.LOW)/q.SPAN-1,
        "logits": result["outputs"][0], "token_probabilities": result["token_probabilities"][0],
        "image": result["continuous_images"][0], "event_count": trace["events"],
        "maximum_mass_error": result["maximum_mass_error"]}
    for name, expected in values.items():
        actual = support.state_flat(native[name]) if name == "state" else native[name]
        check.close(name, expected, actual)
    physical_state(check, "reference_terminal", result["terminal_state"][0], q)
    physical_state(check, "native_terminal", support.state_flat(native["state"]), q)
    physical_law(check, "reference_token_law", result["token_probabilities"][0])
    physical_law(check, "native_token_law", native["token_probabilities"])
    check.exact_array("image_u8", result["image_u8"][0], native["image_u8"])
    check.equal("decision_count", calls, len(native["decisions"]))
    control_margins, greedy_margins, decisions = [], [], []
    for i, (reference, captured, actual) in enumerate(zip(result["decisions"], trace["decisions"], native["decisions"])):
        action = int(reference["actions"][0])
        before = int(reference["budget_before_controller"][0])
        fields = {"generation": i, "action": action, "budget_before_controller": before,
                  "budget_after_action": before-1-(2 if action == 0 else 16),
                  "refinement_ticks": 0 if action == 0 else 16}
        for name, expected in fields.items():
            check.equal(f"decision_{i}_{name}", expected, actual[name])
        check.close(f"decision_{i}_state", captured["state"], support.state_flat(actual["state_before"]))
        physical_state(check, f"reference_decision_{i}", captured["state"], q)
        physical_state(check, f"native_decision_{i}", support.state_flat(actual["state_before"]), q)
        physical_law(check, f"reference_action_law_{i}", captured["probabilities"])
        physical_law(check, f"native_action_law_{i}", actual["probabilities"])
        for a, b in (("features", "actor_features"), ("logits", "logits"), ("probabilities", "probabilities")):
            check.close(f"decision_{i}_{b}", captured[a], actual[b])
        if i < 2 and mode == 0:
            margin = cdf_diagnostic(support, captured["probabilities"], actual["probabilities"], float(controls[i]))
            check.equal(f"decision_{i}_reference_cdf_action", action, margin["reference_choice"])
            check.equal(f"decision_{i}_native_cdf_action", actual["action"], margin["native_choice"])
            control_margins.append({"generation": i, **margin})
        if i < 2 and mode == 1:
            logits = np.asarray(captured["logits"])
            ordered = np.sort(logits)
            gap = float(np.max(np.abs(logits-np.asarray(actual["logits"]))))
            margin = float(ordered[-1]-ordered[-2])
            check.equal(f"decision_{i}_reference_argmax", action, int(np.argmax(logits)))
            check.equal(f"decision_{i}_native_argmax", actual["action"], int(np.argmax(actual["logits"])))
            greedy_margins.append({"generation": i, "reference_top_two_margin": margin,
                "maximum_logit_difference": gap, "margin_exceeds_twice_difference": margin > 2*gap,
                "tie_rule": "smallest action index"})
        decisions.append({**fields, "forced_emit": i == 2})
    token_margin = cdf_diagnostic(support, result["token_probabilities"][0], native["token_probabilities"], token_uniform)
    check.equal("reference_token_cdf", int(result["sampled_tokens"][0]), token_margin["reference_choice"])
    check.equal("native_token_cdf", native["sampled_token"], token_margin["native_choice"])
    old_depth = int(historical["generations"][row])
    historical_exact = {"route": historical["routes"][row, :old_depth].tolist(),
        "charged_units": int(historical["charged_work"][row]),
        "sampled_token": int(historical["sampled_tokens"][row])}
    check.equal("historical_reference_depth", old_depth, generation)
    check.equal("historical_native_depth", old_depth, len(native["route"]))
    for name, expected in historical_exact.items():
        check.equal("historical_native_"+name, expected, native[name])
        check.equal("historical_reference_"+name, expected, exact[name])
    check.exact_array("historical_native_image_u8", historical["image_u8"][row], native["image_u8"])
    check.exact_array("historical_reference_image_u8", historical["image_u8"][row], result["image_u8"][0])
    check.close("historical_native_logits", historical["outputs"][row], native["logits"])
    check.close("historical_reference_logits", historical["outputs"][row], result["outputs"][0])
    if mode == 1:
        check.close("historical_native_token_law", historical["atom_probability"][row], native["token_probabilities"])
        check.close("historical_reference_token_law", historical["atom_probability"][row], result["token_probabilities"][0])
    png = support.png_roundtrip(native["image_u8"], directory/"native.png")
    check.exact_array("copied_visible_pixel_words", historical["image_u8"][row, VISIBLE], np.asarray(native["image_u8"])[VISIBLE])
    arrays = {"reference_"+key: np.asarray(value) for key, value in values.items()}
    arrays.update(reference_initial=trace["initial"], reference_image_u8=result["image_u8"][0])
    for i, captured in enumerate(trace["decisions"]):
        arrays.update({f"reference_decision_{i}_{key}": value for key, value in captured.items()})
    np.savez_compressed(directory/"reference_arrays.npz", **arrays)
    return {"passed": not check.failures, "failures": check.failures, "errors": check.errors,
        "generation": generation, "route": route, "charged_units": charged,
        "native_generation": len(native["route"]), "native_route": native["route"],
        "native_charged_units": native["charged_units"], "reference_spy_counts": {k: trace[k] for k in
            ("initial_calls", "tick_calls", "actor_calls", "head_calls")},
        "native_counts": {k: native[k] for k in ("initialization_calls", "executed_ticks", "controller_calls", "paired_head_calls")},
        "decisions": decisions, "control_cdf_margins": control_margins,
        "greedy_margins": greedy_margins, "token_cdf_margin": token_margin,
        "initial_state_digest": initial_digest, "native_png": png,
        "reference_arrays": identity((directory/"reference_arrays.npz").read_bytes())}, initial_digest
