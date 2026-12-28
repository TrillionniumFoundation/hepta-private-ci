"""SOURCE_ONLY one synthetic qualification; no real fixture or RNG input."""
from __future__ import annotations
import math
import struct
import time

def need(ok, message):
    if not bool(ok):
        raise ValueError(message)

def layers_from_words(np, values):
    need(len(values) == 13, "thirteen words")
    v = np.array(values, dtype=np.float64)
    return [(v[:6].reshape(3, 2).copy(), v[6:9].copy()),
            (v[9:12].reshape(1, 3).copy(), v[12:].copy())]

def flatten(pairs):
    return [float(v) for pair in pairs for a in pair for v in a.ravel(order="C")]

def scaled_error(actual, reference):
    return abs(actual - reference) / (1.0 + abs(reference))

def word(value):
    return {"decimal": float(value), "f64le_hex": struct.pack("<d", float(value)).hex()}

def run(np, control, reference, checkpoint):
    cpu, wall = time.process_time_ns(), time.monotonic_ns()
    counts, reference_counts, errors = {}, {}, []
    out = {"schema": "corewsp-synthetic-thirteen-qualification-v1",
           "science_body_completed": False, "errors": errors,
           "target_counts": counts, "reference_counts": reference_counts,
           "stages": {}, "scope": {"real_fixture_reads": 0, "training_fits": 0,
            "train_fixed_calls": 0, "explicit_RNG_initializations": 0,
            "RNG_draw_calls": 0, "AUC_calls": 0, "official_run_build_calls": 0,
            "hyperparameter_tuning": False, "fresh6_access": False,
            "functional_fixture_not_global_gradient_proof": True}}
    try:
        checkpoint()
        need(control.STEPS == 1000 and control.SEEDS == (0, 1, 2), "training constants")
        need((control.LR, control.BETA1, control.BETA2, control.EPSILON)
             == (0.001, 0.9, 0.999, 1e-8), "frozen Adam constants")
        need(len(reference.INITIAL) == len(reference.PARAMETER_LABELS) == 13,
             "fixed independent fixture")
        x = np.array(reference.X, dtype=np.float64)
        y = np.array(reference.Y, dtype=np.float64)
        layers = layers_from_words(np, reference.INITIAL)
        loss, gradients = control.loss_and_gradient(np, x, y, layers, counts)
        actual = flatten(gradients)
        need(len(actual) == 13, "gradient words")
        finite_difference = reference.central_differences(reference_counts, checkpoint)
        rows = []
        for j, row in enumerate(finite_difference["rows"]):
            ref = row["central_difference"]
            error = scaled_error(actual[j], ref)
            rows.append({**row, "analytic": actual[j], "scaled_absolute_error": error,
                         "passed": math.isfinite(error) and error <= reference.FD_SCALED_TOLERANCE})
        gradient_pass = (all(row["passed"] for row in rows)
                         and finite_difference["min_hidden_preactivation_absolute"]
                             >= reference.MIN_RELU_DISTANCE
                         and scaled_error(loss, finite_difference["base_loss"])
                             <= reference.SCALAR_SCALED_TOLERANCE)
        out["stages"]["gradient"] = {
            "passed": gradient_pass, "parameter_order": list(reference.PARAMETER_LABELS),
            "analytic_loss": loss, "independent_base_loss": finite_difference["base_loss"],
            "independent_base_logits": finite_difference["base_logits"],
            "finite_difference_step": reference.FD_STEP,
            "scaled_tolerance": reference.FD_SCALED_TOLERANCE,
            "minimum_preactivation_absolute": finite_difference["min_hidden_preactivation_absolute"],
            "required_minimum_preactivation_absolute": reference.MIN_RELU_DISTANCE,
            "rows": rows}
        need(gradient_pass, "independent thirteen-coordinate gradient gate")
        checkpoint()

        m0 = [(-1.0 if j % 2 else 1.0) * (j+1) / 1024.0 for j in range(13)]
        v0 = [(j+1) / 2048.0 for j in range(13)]
        mutable = layers_from_words(np, reference.INITIAL)
        moments = [list(pair) for pair in layers_from_words(np, m0)]
        variances = [list(pair) for pair in layers_from_words(np, v0)]
        expected, rm, rv = reference.adam_scalar_reference(
            reference.INITIAL, actual, m0, v0)
        reference_counts["scalar_Adam_coordinates"] = 13
        control.adam_step(np, mutable, gradients, moments, variances,
                          reference.ADAM_STEP, counts)
        got, gm, gv = flatten(mutable), flatten(moments), flatten(variances)
        adam_rows = []
        for j in range(13):
            errors3 = [scaled_error(a, b) for a, b in
                       ((got[j], expected[j]), (gm[j], rm[j]), (gv[j], rv[j]))]
            adam_rows.append({"coordinate": j, "name": reference.PARAMETER_LABELS[j],
                              "initial": reference.INITIAL[j], "gradient": actual[j],
                              "previous_m": m0[j], "previous_v": v0[j],
                              "actual_parameter": got[j], "reference_parameter": expected[j],
                              "actual_m": gm[j], "reference_m": rm[j],
                              "actual_v": gv[j], "reference_v": rv[j],
                              "scaled_errors_parameter_m_v": errors3,
                              "passed": all(math.isfinite(e) and e <=
                                  reference.SCALAR_SCALED_TOLERANCE for e in errors3)})
        adam_pass = all(row["passed"] for row in adam_rows)
        out["stages"]["Adam_one_update"] = {
            "passed": adam_pass, "step": reference.ADAM_STEP,
            "previous_moments_deliberately_nonzero": True,
            "parameter_m_v_comparisons": 39,
            "scaled_tolerance": reference.SCALAR_SCALED_TOLERANCE, "rows": adam_rows}
        need(adam_pass, "independent scalar Adam update gate")
        checkpoint()

        training_phi = np.array(((1.0, 2.0), (1.0, 4.0),
                                 (1.0, 6.0), (1.0, 8.0)), dtype=np.float64)
        heldout_phi = np.array(((1.0, 1.0), (2.0, 9.0)), dtype=np.float64)
        normalized, state = control.fit_standardizer(np, training_phi, counts)
        heldout_normalized = control.apply_standardizer(np, heldout_phi, state, counts)
        rt = math.sqrt(5.0)
        expected_train = [0.0, -3.0/rt, 0.0, -1.0/rt,
                          0.0, 1.0/rt, 0.0, 3.0/rt]
        expected_heldout = [0.0, -4.0/rt, 1.0, 4.0/rt]
        standard_errors = [scaled_error(float(a), b) for a, b in
                           zip(normalized.ravel(), expected_train)]
        standard_errors += [scaled_error(float(a), b) for a, b in
                            zip(heldout_normalized.ravel(), expected_heldout)]
        standard_pass = (state["mean"].tolist() == [1.0, 5.0]
                         and state["computed_zero_variance"].tolist() == [True, False]
                         and float(state["scale"][0]) == 1.0
                         and scaled_error(float(state["scale"][1]), rt) <=
                             reference.SCALAR_SCALED_TOLERANCE
                         and all(e <= reference.SCALAR_SCALED_TOLERANCE for e in standard_errors))
        out["stages"]["standardizer"] = {
            "passed": standard_pass, "mean": state["mean"].tolist(),
            "scale": state["scale"].tolist(),
            "computed_zero_variance": state["computed_zero_variance"].tolist(),
            "training_phi": training_phi.tolist(), "heldout_phi": heldout_phi.tolist(),
            "normalized_training": normalized.tolist(),
            "normalized_heldout": heldout_normalized.tolist(),
            "scalar_expected_training": expected_train,
            "scalar_expected_heldout": expected_heldout,
            "scaled_errors": standard_errors,
            "heldout_was_not_used_to_fit": True}
        need(standard_pass, "train-only standardizer and computed zero variance gate")
        checkpoint()

        original_layers = layers_from_words(np, reference.INITIAL)
        original_pre = {"type": "synthetic_identity_only", "feature_order": ["x0", "x1"]}
        exported = control.export_to_original_phi(
            np, original_layers, state, original_pre, counts)
        exported_layers = [(p["W"], p["b"]) for p in exported["layers"]]
        expected_export = list(reference.INITIAL)
        for j in range(3):
            expected_export[2*j] = reference.INITIAL[2*j]
            expected_export[2*j+1] = reference.INITIAL[2*j+1] / rt
            expected_export[6+j] = reference.INITIAL[6+j] - math.fsum(
                (expected_export[2*j] * 1.0, expected_export[2*j+1] * 5.0))
        exported_words = flatten(exported_layers)
        export_errors = [scaled_error(a, b) for a, b in zip(exported_words, expected_export)]
        internal_scores = control.forward(np, heldout_normalized, original_layers,
                                          counts, "heldout_internal")
        exported_scores = control.forward(np, heldout_phi, exported_layers,
                                          counts, "heldout_internal")
        score_errors = [scaled_error(float(a), float(b))
                        for a, b in zip(exported_scores, internal_scores)]
        export_pass = (exported["pre"] is original_pre
                       and all(e <= reference.SCALAR_SCALED_TOLERANCE for e in export_errors)
                       and all(e <= reference.SCALAR_SCALED_TOLERANCE for e in score_errors)
                       and all(struct.pack("<d", a) == struct.pack("<d", b) for a, b in
                               zip(exported_words[9:], reference.INITIAL[9:])))
        out["stages"]["export"] = {
            "passed": export_pass, "original_pre_identity_retained": exported["pre"] is original_pre,
            "actual_13_parameters": exported_words, "reference_13_parameters": expected_export,
            "parameter_scaled_errors": export_errors,
            "internal_scores": internal_scores.tolist(), "exported_scores": exported_scores.tolist(),
            "score_scaled_errors": score_errors, "equality_claim": "finite tolerance only",
            "later_real_control_uses_actual_official_forward": True}
        need(export_pass, "independent export formula and finite score comparison")
        expected_counts = {
            "train_gradient_forward_completed": 1, "backward_completed": 1,
            "bce_loss_evaluations_completed": 1, "sigmoid_exp_elements": 4,
            "adam_step_kernel_completed": 1, "adam_coordinate_updates": 13,
            "standardizer_fits_completed": 1, "standardizer_applications_completed": 1,
            "computed_zero_variance_columns": 1, "exports_completed": 1,
            "first_layer_export_matvec_completed": 1,
            "heldout_internal_forward_completed": 2, "heldout_internal_forward_rows": 4}
        for name, expected_value in expected_counts.items():
            need(counts.get(name, 0) == expected_value, "target count " + name)
        for zero in ("fits_started", "initializations_started",
                     "optimizer_updates_started", "train_final_forward_started"):
            need(counts.get(zero, 0) == 0, "forbidden target call " + zero)
        need(reference_counts["reference_forward_loss_completed"] == 27
             and reference_counts["reference_rows"] == 108
             and reference_counts["scalar_Adam_coordinates"] == 13,
             "independent reference exact counts")
        checkpoint()
        out["science_body_completed"] = True
        out["status"] = "SYNTHETIC13_BODY_PASSED"
    except BaseException as error:
        errors.append({"type": type(error).__name__, "message": str(error)[:2000]})
        out["status"] = "SYNTHETIC13_UNQUALIFIED_PREFIX"
    finally:
        out["cpu_ns"] = time.process_time_ns() - cpu
        out["wall_ns"] = time.monotonic_ns() - wall
        out["entry_profile_denials_closeout_and_provider_terminal_required"] = True
    return out

def encode_all_float_words(value):
    """Preserve every normalized Python float without running target math again."""
    if isinstance(value, float):
        need(math.isfinite(value), "finite result encoding")
        return word(value)
    if isinstance(value, dict):
        return {k: encode_all_float_words(v) for k, v in value.items()}
    if isinstance(value, (list, tuple)):
        return [encode_all_float_words(v) for v in value]
    return value
