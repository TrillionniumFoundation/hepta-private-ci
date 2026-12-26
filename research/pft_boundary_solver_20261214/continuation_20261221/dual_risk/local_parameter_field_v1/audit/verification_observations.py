"""Independent grouped-vocabulary and actual-prefix evidence verification."""
import math
import numpy as np
from verification_math import grouped_metrics, replay_field, same_words, strict_path, verify_generation

BASE = {"hidden", "selected_logits", "frozen_logmass", "log_partition",
        "label_logits", "labels", "frozen_top1_token", "frozen_max_logit"}
FIELD = {"candidate_selected_logits", "active", "gates", "corrections", "distance2"}
METRICS = ("parent_nll", "candidate_nll", "nll_changes", "parent_mean_nll",
    "candidate_mean_nll", "mean_nll_change", "max_abs_nll_change", "forward_kl",
    "mean_forward_kl", "row_max_logit_drift", "max_logit_drift")


def verify_observation(audit, root, name, receipt, writable, candidate, field=True, extras=()):
    data = audit.npz(root, receipt["arrays"])
    rows = len(data["labels"])
    audit.require(name+".array_names", set(data) == BASE | (FIELD if field else set()) | set(extras))
    types = {"hidden": ((rows, 128), "float32"),
        "selected_logits": ((rows, 28), "float32"),
        "frozen_logmass": ((rows,), "float64"), "log_partition": ((rows,), "float64"),
        "label_logits": ((rows,), "float32"), "labels": ((rows,), "int64"),
        "frozen_top1_token": ((rows,), "int64"), "frozen_max_logit": ((rows,), "float32")}
    if field:
        types.update(candidate_selected_logits=((rows, 28), "float32"),
            active=((rows, 33), "uint8"), gates=((rows, 33), "float64"),
            corrections=((rows, 33), "float64"), distance2=((rows, 33), "float64"))
    for key, (shape, dtype) in types.items():
        audit.shaped(name+"."+key, data[key], shape, dtype)
    new = data["candidate_selected_logits"] if field else data["selected_logits"]
    metrics = grouped_metrics(data, new, writable)
    audit.full_record(name+".parent_full", receipt["parent"]["full_logits"], rows)
    audit.equal(name+".full_logits_not_saved", receipt["parent"]["raw_full_vocabulary_logits_saved"], False)
    compression = float(np.max(np.abs(metrics["grouped_parent_log_partition"]-data["log_partition"])))
    audit.check(name+".partition_compression", compression <= 2e-13, {"max_abs_error": compression})
    audit.near(name+".reported_partition_compression", receipt["parent"]["max_abs_partition_compression_error"],
               compression, atol=2e-13, rtol=0)
    diagnostic = {"rows": rows, "outside_writable_labels": metrics["outside_writable"],
        "parent_partition_compression_error": compression}
    if field:
        for key in METRICS:
            audit.near(name+"."+key, receipt[key], metrics[key])
        for key in ("rows", "top1_changes"):
            audit.equal(name+"."+key, receipt[key], metrics[key])
        for key in ("parent_top1", "candidate_top1"):
            audit.equal(name+"."+key, receipt[key], metrics[key].tolist())
        audit.near(name+".half_mean_risk", receipt["risk_half_mean_squared_logit_change"],
                   metrics["actual_logit_risk"], atol=5e-12)
        geometry = replay_field(data["hidden"], data["selected_logits"], writable, candidate)
        active = data["active"].astype(bool)
        audit.check(name+".active_values_boolean", np.isin(data["active"], [0, 1]).all())
        audit.words(name+".active_geometry", active, geometry["active"])
        audit.check(name+".at_most_one_active", np.all(active.sum(axis=1) <= 1))
        audit.near(name+".distance2", data["distance2"], geometry["distances2"], atol=1e-10)
        audit.near(name+".gates", data["gates"], geometry["gates"], atol=2e-12)
        audit.near(name+".corrections", data["corrections"], geometry["correction"], atol=2e-10)
        audit.check(name+".inactive_gates_zero", np.all(data["gates"][~active] == 0))
        audit.check(name+".inactive_corrections_zero", np.all(data["corrections"][~active] == 0))
        installed = data["selected_logits"].copy()
        positions = {int(t): j for j, t in enumerate(writable)}
        for i, j in zip(*np.nonzero(active)):
            col = positions[int(candidate["labels"][j])]
            installed[i, col] = np.float32(np.float64(installed[i, col])+data["corrections"][i, j])
        audit.words(name+".actual_f32_write_from_recorded_correction", new, installed)
        zero = ~active.any(axis=1)
        audit.words(name+".zero_gate_selected_words", new[zero], data["selected_logits"][zero])
        for key, expected in (("active_rows", int((~zero).sum())),
                ("active_cells", int(active.sum())), ("zero_gate_rows", int(zero.sum()))):
            audit.equal(name+"."+key, receipt[key], expected)
        audit.equal(name+".zero_full_words_execution_record", receipt["zero_gate_bitwise_equal"], True)
        reconstructed = receipt["reconstruction"]
        audit.equal(name+".reconstruction_execution_record", reconstructed["exact_reconstruction"], True)
        audit.full_record(name+".candidate_full", receipt["full_logits"], rows)
        audit.equal(name+".full_identity", reconstructed["actual_full"], receipt["full_logits"])
        audit.equal(name+".reconstructed_identity", reconstructed["reconstructed"], receipt["full_logits"])
        if zero.all():
            audit.equal(name+".whole_zero_panel_full_hash", receipt["parent"]["full_logits"],
                        receipt["full_logits"])
        min_distance = float(np.min(geometry["distances2"]/candidate["radii2"][None, :]))
        audit.near(name+".minimum_distance_ratio", receipt["minimum_distance2_over_radius2"],
                   min_distance, atol=5e-12)
        diagnostic.update(active_rows=int((~zero).sum()), active_cells=int(active.sum()),
            zero_gate_rows=int(zero.sum()), independent_f32_prediction_words_equal=bool(
                same_words(new, geometry["predicted_selected"])),
            max_abs_independent_prediction_difference=float(np.max(np.abs(
                new.astype(float)-geometry["predicted_selected"].astype(float)))),
            prediction_scope="Independent F64 summation may change a final F32 tie. Exact installed words are checked from retained corrections; corrections are independently checked numerically.",
            mean_nll_change=metrics["mean_nll_change"], actual_logit_risk=metrics["actual_logit_risk"],
            max_logit_drift=metrics["max_logit_drift"], top1_changes=metrics["top1_changes"])
    return data, metrics, diagnostic


def verify_path(audit, name, receipt, metrics, rho, candidate=True):
    losses = metrics["candidate_nll"] if candidate else metrics["parent_nll"]
    measured = strict_path({"candidate_nll": losses}, rho)
    audit.near(name+".log_probabilities", receipt["teacher_target_log_probabilities"], -losses)
    for key in ("teacher_path_log_probability", "teacher_path_probability"):
        audit.near(name+"."+key, receipt[key], measured[key])
    audit.equal(name+".strict_path_flag", receipt["strict_path_floor_passed"], measured["passed"])
    audit.equal(name+".no_tolerance", receipt["no_probability_tolerance_or_buffer"], True)
    winners = metrics["candidate_top1"] if candidate else metrics["parent_top1"]
    audit.equal(name+".teacher_top1", receipt["teacher_top1"], winners.tolist())
    return measured


def verify_rollout(audit, name, receipt, data, metrics, prompt, targets, field, protocol):
    trace = receipt["trace"]
    audit.require(name+".stop_enum", trace["stopped_on"] in ("eos", "maximum_steps"))
    for key, dtype in (("prefix_flat", "int64"), ("prefix_offsets", "int64"), ("generated", "int64")):
        audit.require(name+"."+key+".integer_vector", data[key].ndim == 1 and data[key].dtype == np.dtype(dtype))
    audit.words(name+".generated_labels", data["generated"], data["labels"])
    audit.equal(name+".generated_receipt", receipt["generated_tokens"], data["generated"].tolist())
    audit.equal(name+".target_not_read_execution_record", trace["target_read_during_generation"], False)
    audit.equal(name+".edited_next_input_execution_record", trace["used_edited_argmax_as_next_input"], field)
    audit.equal(name+".maximum_steps", trace["maximum_steps"], protocol["maximum_generation_steps"])
    normalized_stop = "max_steps" if trace["stopped_on"] == "maximum_steps" else "eos"
    result = verify_generation(prompt, data["prefix_flat"], data["prefix_offsets"], data["generated"],
        metrics["candidate_top1"] if field else metrics["parent_top1"],
        normalized_stop, targets, protocol["maximum_generation_steps"], protocol["eos_token"])
    audit.check(name+".trace_valid", result["trace_valid"])
    for i, passed in enumerate(result["prefixes_are_actual_generated"]):
        audit.check(name+".actual_prefix_"+str(i), passed)
    audit.equal(name+".steps", trace["steps"], result["steps"])
    audit.equal(name+".target_equality", receipt["exact_sequence_including_eos"],
                result["exact_sequence_including_eos"])
    return result
