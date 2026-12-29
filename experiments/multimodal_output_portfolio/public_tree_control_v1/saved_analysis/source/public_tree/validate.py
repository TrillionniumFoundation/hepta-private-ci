"""Reconstruct saved quantities without original features, predictions or model calls."""
import math

from .binding import require, original_public_roots
from .config import (DIMENSION, DEPTHS, FEE, KAPPA, VALUE_ATOL, LOSS_ATOL, MASS_ATOL)
from .math_profile import actor_nodes, children


def number(value, label, low=None, high=None):
    require(type(value) in (int, float) and math.isfinite(value), "finite_number:" + label)
    value = float(value)
    require((low is None or value >= low) and (high is None or value <= high), "number_domain:" + label)
    return value


def tensor(value, shape, label, low=None, high=None):
    if not shape:
        return number(value, label, low, high)
    require(type(value) is list and len(value) == shape[0], "saved_shape:" + label)
    return [tensor(x, shape[1:], label + "/" + str(i), low, high) for i, x in enumerate(value)]


class Comparisons:
    def __init__(self, budget):
        self.budget, self.stats, self.last = budget, {}, None

    def close(self, label, observed, expected, tolerance=VALUE_ATOL):
        self.budget.add("scalar_comparisons")
        observed, expected = number(observed, label), number(expected, label)
        delta = observed - expected
        row = self.stats.setdefault(label, {"count": 0, "maximum_absolute_error": 0.0,
            "minimum_signed_error": delta, "maximum_signed_error": delta, "tolerance": tolerance})
        require(row["tolerance"] == tolerance, "comparison_tolerance_changed:" + label)
        row["count"] += 1
        row["maximum_absolute_error"] = max(row["maximum_absolute_error"], abs(delta))
        row["minimum_signed_error"] = min(row["minimum_signed_error"], delta)
        row["maximum_signed_error"] = max(row["maximum_signed_error"], delta)
        self.last = {"label": label, "observed": observed, "expected": expected,
                     "signed_error": delta, "tolerance": tolerance}
        require(abs(delta) <= tolerance, "numeric_reconstruction:" + label)


def public_policy(attempt, label, arm, comparisons):
    require(attempt.get("schema") == "ndu.public-cohort.attempt.v1"
        and attempt.get("label") == label and attempt.get("arm") == arm
        and attempt.get("stage") == "EVALUATED_WITHOUT_BACKWARD"
        and attempt.get("first_error") is None and not attempt.get("cleanup_errors")
        and not attempt.get("rejections") and attempt.get("forward_attempts") == 1
        and attempt.get("forward_completed") == 1 and attempt.get("backward_attempts") == 0
        and attempt.get("backward_completed") == 0 and not attempt.get("gradient_prefix"),
        "one_complete_saved_evaluation_attempt:" + label)
    require(attempt.get("same_public_graph_for_all_worlds_and_splits") is True
        and attempt.get("private_worlds_passed_to_forward") == 0
        and attempt.get("public_root_count") == 4
        and attempt["public_roots"] == original_public_roots(), "same_frozen_public_information")
    expected_linear = {"initializer": 1, "actor": 5}
    for mode in range(4):
        expected_linear.update({f"encoders.{mode}": 1, f"rates.{mode}": 5, f"readouts.{mode}": 21})
    require(attempt["linear_attempts"] == attempt["linear_completed"] == expected_linear
        and attempt["hook_installed"] == attempt["hook_removed"] == 28, "original_public_forward_schedule")
    binding = attempt["parameter_binding"]
    parameters = binding["parameters"]
    require(binding["words"] == 126118 and binding["tensors"] == len(parameters) == 29
        and len({p["name"] for p in parameters}) == 29, "saved_parameter_identity_domain")
    count = 0
    for parameter in parameters:
        shape = parameter["shape"]
        require(type(shape) is list and shape and all(type(x) is int and x > 0 for x in shape),
                "saved_parameter_shape")
        words = math.prod(shape)
        require(parameter["dtype"] == "torch.float64" and parameter["bytes"] == 8 * words,
                "saved_parameter_layout")
        count += words
    require(count == 126118, "saved_parameter_words")
    observations = attempt["observations"]
    require(set(observations) == {"train", "eval"}, "only_complete_double_law_snapshots")
    train, evaluation = observations["train"], observations["eval"]
    require(train["conditional_logs"] == evaluation["conditional_logs"]
        and train["path_probabilities"] == evaluation["path_probabilities"], "same_public_actor_both_laws")
    expected_prefix = [{"recursion": name, "node": node, "stage": stage}
        for name in ("cohort_ndu", "row_ndu", "cohort_rn", "row_rn", "jensen_bounds")
        for node in (4, 3, 2, 1, 0) for stage in ("begin", "complete")]
    require(all(attempt["node_prefix_by_split"][split] == expected_prefix for split in ("train", "eval")),
            "all_original_node_prefixes_complete")
    logs = tensor(train["conditional_logs"], (5, 4, 5), "conditional_logs")
    logits = tensor(attempt["public_actor_logits"], (5, 4, 5), "public_actor_logits")
    raw, sums = [], []
    for cue in range(4):
        probabilities, masses = [], []
        for node in range(5):
            values = logits[node][cue]
            maximum = max(values)
            normalizer = math.log(math.fsum(math.exp(x - maximum) for x in values))
            for action in range(5):
                comparisons.close("public_logsoftmax_from_same_logits", logs[node][cue][action],
                                  values[action] - maximum - normalizer, LOSS_ATOL)
                require(logs[node][cue][action] <= MASS_ATOL, "log_probability_positive")
            row = [math.exp(x) for x in logs[node][cue]]
            mass = math.fsum(row)
            comparisons.close("raw_conditional_probability_mass", mass, 1.0, MASS_ATOL)
            probabilities.append(row)
            masses.append(mass)
        raw.append(probabilities)
        sums.append(masses)
    comparisons.close("saved_training_objective_metadata_only", attempt["training_objective"],
                      train["root_values"][arm], LOSS_ATOL)
    return {"raw": raw, "raw_conditional_masses": sums,
        "logs": logs, "public_roots": attempt["public_roots"],
        "parameter_identity": parameters, "normalization_applied": False,
        "training_objective": attempt["training_objective"],
        "training_objective_is_not_primary_control_value": True}


def validate_baseline(baseline, law, comparisons):
    require(baseline["policy"] == "always STOP, independent of hidden world and split"
        and baseline["bounded_loss_proper_squared_estimand_claim"] is False,
        "baseline_public_STOP_scope")
    result = {}
    for split in ("train", "eval"):
        value = baseline["splits"][split]
        require(value["world_context_indices"] == law["world_context_indices"][split]
            and value["fresh_holdout"] is False and value["independence_claim"] is False,
            "baseline_world_law")
        errors = tensor(value["world_modality_mse"], (8, 4), "baseline_mode_MSE", 0.0)
        require(len(value["cohorts"]) == 4, "baseline_four_cues")
        cues = []
        for cue, row in enumerate(value["cohorts"]):
            require(row["cue"] == cue, "baseline_cue_order")
            terminals = tensor(row["world_terminal"], (8,), "baseline_world_terminal", -1.0, 0.0)
            for world in range(8):
                scaled = DIMENSION * math.fsum(errors[world][m] for m in range(4) if m != cue) / 3.0
                expected = -scaled / (1.0 + scaled)
                comparisons.close("baseline_hidden_loss_and_STOP", terminals[world], expected, LOSS_ATOL)
            mean = math.fsum(terminals) / 8.0
            comparisons.close("baseline_conditional_mean", row["cohort_value"], mean, LOSS_ATOL)
            cues.append(number(row["cohort_value"], "baseline_cohort_value", -1.0, 0.0))
        comparisons.close("baseline_public_root_mean", value["root_value"], math.fsum(cues) / 4.0, LOSS_ATOL)
        result[split] = {"cues": cues, "root_value": value["root_value"],
            "world_context_indices": value["world_context_indices"],
            "world_terminal": [row["world_terminal"] for row in value["cohorts"]]}
    return result


def validate_observation(observation, summary, split, policy, law, growth, budget, comparisons, state):
    require(observation["world_context_indices"] == law["world_context_indices"][split]
        and observation["world_weights"] == [0.125] * 8
        and observation["cohort_mode_indices"] == list(range(4))
        and observation["cohort_weights"] == [0.25] * 4,
        "fixed_conditional_and_public_root_laws")
    require(observation["population_conditional_law_identified"] is False
        and observation["independence_claim"] is False
        and observation["nonzero_Db_DP_Dkappa_tested"] is False,
        "saved_experiment_scope_flags")
    mode = tensor(observation["world_modality_mse"], (4, 8, 21, 4), "world_modality_mse", 0.0)
    hidden = tensor(observation["world_hidden_mse"], (4, 8, 21), "world_hidden_mse", 0.0)
    loss = tensor(observation["world_bounded_loss"], (4, 8, 21), "world_bounded_loss", 0.0, 1.0)
    terminal = tensor(observation["world_terminal"], (4, 8, 21), "world_terminal", -4.0, 0.0)
    means = tensor(observation["cohort_terminal"], (4, 21), "cohort_terminal", -4.0, 0.0)
    paths = tensor(observation["path_probabilities"], (4, 21), "path_probabilities", 0.0, 1.0 + MASS_ATOL)
    tensor(observation["conditional_logs"], (5, 4, 5), "saved_conditional_logs")
    budget.add("conditional_log_cells", 100)
    budget.add("path_probability_cells", 84)
    saved_nodes = {}
    for label, shape in (("cohort_ndu", (4,)), ("cohort_rn", (4,)),
                         ("row_ndu", (4, 8)), ("row_rn", (4, 8))):
        rows = observation[label + "_node_values"]
        require(set(rows) == {str(i) for i in range(21)}, "all_saved_nodes:" + label)
        saved_nodes[label] = {i: tensor(rows[str(i)], shape, label, -4.0, 0.0) for i in range(21)}
    saved_jensen = {}
    for label in ("jensen_gap", "jensen_lower", "jensen_upper"):
        rows = observation[label]
        require(set(rows) == {str(i) for i in range(21)}, "all_saved_jensen_nodes")
        saved_jensen[label] = {i: tensor(rows[str(i)], (4,), label) for i in range(21)}
    require(set(observation["jensen_child_variance"]) == {str(i) for i in range(5)}, "saved_jensen_variance_domain")
    variances_saved = {i: tensor(observation["jensen_child_variance"][str(i)], (4, 4), "jensen_variance", 0.0)
                       for i in range(5)}
    low_curvature, high_curvature = (growth - 1.0) / (4.0 * growth * growth), growth * (growth - 1.0) / 4.0
    curvature = observation["jensen_curvature"]
    comparisons.close("Jensen_lower_curvature", curvature["lower"], low_curvature, LOSS_ATOL)
    comparisons.close("Jensen_upper_curvature", curvature["upper"], high_curvature, LOSS_ATOL)
    require(curvature["numeric_atol"] == LOSS_ATOL and curvature["interval_certificate"] is False,
            "Jensen_saved_numeric_scope")
    summaries = summary["splits"][split]
    require(summary["same_public_graph_for_both_splits"] is True
        and summary["fresh_holdout"] is False and summary["independence_claim"] is False,
        "summary_evaluation_scope")
    for source_key, observation_value in (
        ("root_values", observation["root_values"]),
        ("cohort_ndu_values", observation["cohort_ndu_node_values"]["0"]),
        ("cohort_risk_neutral_values", observation["cohort_rn_node_values"]["0"]),
        ("row_first_minus_cohort", observation["jensen_gap"]["0"]),
        ("gap_lower", observation["jensen_lower"]["0"]), ("gap_upper", observation["jensen_upper"]["0"]),
        ("world_context_indices", observation["world_context_indices"]),
        ("world_weights", observation["world_weights"]), ("cohort_weights", observation["cohort_weights"])):
        require(summaries[source_key] == observation_value, "same_attempt_evaluation_summary:" + source_key)
    require(summaries["additive_per_world_ndu_decomposition_claim"] is False, "no_additive_world_NDU_claim")
    results = []
    state["observation_prefix"] = {"split": split, "completed_cues": results}
    for cue in range(4):
        budget.add("cue_laws")
        state["current"] = {"phase": "saved_observation", "split": split, "cue": cue, "stage": "losses"}
        for world in range(8):
            for path in range(21):
                budget.add("world_terminal_cells")
                budget.add("modality_mse_cells", 4)
                expected_hidden = math.fsum(mode[cue][world][path][m] for m in range(4) if m != cue) / 3.0
                comparisons.close("hidden_three_MSE", hidden[cue][world][path], expected_hidden, LOSS_ATOL)
                scaled = DIMENSION * hidden[cue][world][path]
                comparisons.close("bounded_hidden_loss", loss[cue][world][path], scaled / (1.0 + scaled), LOSS_ATOL)
                comparisons.close("terminal_fee_exactly_once", terminal[cue][world][path],
                                  -loss[cue][world][path] - FEE * DEPTHS[path], LOSS_ATOL)
        recomputed_means = []
        for path in range(21):
            budget.add("cohort_terminal_cells")
            mean = math.fsum(terminal[cue][w][path] for w in range(8)) / 8.0
            recomputed_means.append(mean)
            comparisons.close("world_mean_before_flow", means[cue][path], mean, LOSS_ATOL)
        probabilities = policy["raw"][cue]
        joint = [probabilities[0][0]]
        joint.extend(probabilities[0][a + 1] * probabilities[a + 1][0] for a in range(4))
        joint.extend(probabilities[0][a + 1] * probabilities[a + 1][b + 1] for a in range(4) for b in range(4))
        for expected, observed in zip(joint, paths[cue]):
            comparisons.close("public_joint_path_probability", observed, expected, MASS_ATOL)
        comparisons.close("raw_joint_path_mass", math.fsum(paths[cue]), 1.0, MASS_ATOL)
        state["current"]["stage"] = "original_node_recursions"
        reconstructed, recursion_prefix = {}, {}
        state["current_reconstruction"] = reconstructed
        state["current_recursion_prefix"] = recursion_prefix
        for label, objective, clock in (("cohort_ndu", "ndu", growth), ("cohort_rn", "risk_neutral", 1.0)):
            trace = {}
            recursion_prefix[label] = trace
            reconstructed[label] = actor_nodes(means[cue], probabilities, clock, objective, budget, trace)
        for label, objective, clock in (("row_ndu", "ndu", growth), ("row_rn", "risk_neutral", 1.0)):
            reconstructed[label], recursion_prefix[label] = [], []
            for world in range(8):
                trace = {}
                recursion_prefix[label].append(trace)
                reconstructed[label].append(actor_nodes(terminal[cue][world], probabilities, clock, objective, budget, trace))
        for node in range(21):
            for label in ("cohort_ndu", "cohort_rn"):
                comparisons.close("reconstruct_" + label + "_all_nodes", reconstructed[label][node], saved_nodes[label][node][cue])
            for label in ("row_ndu", "row_rn"):
                for world in range(8):
                    comparisons.close("reconstruct_" + label + "_all_nodes", reconstructed[label][world][node], saved_nodes[label][node][cue][world])
            comparisons.close("RN_conditioning_commutes_all_nodes",
                math.fsum(reconstructed["row_rn"][w][node] for w in range(8)) / 8.0,
                reconstructed["cohort_rn"][node])
        comparisons.close("RN_path_linear_formula", math.fsum(p * g for p, g in zip(paths[cue], means[cue])),
                          reconstructed["cohort_rn"][0])
        state["current"]["stage"] = "Jensen_bounds"
        lower, upper, gaps, variances = {}, {}, {}, {}
        state["current_Jensen_prefix"] = {"lower": lower, "upper": upper, "gap": gaps, "variance": variances}
        for node in range(5, 21):
            lower[node] = upper[node] = 0.0
            gaps[node] = math.fsum(reconstructed["row_ndu"][w][node] for w in range(8)) / 8.0 - reconstructed["cohort_ndu"][node]
        for node in (4, 3, 2, 1, 0):
            variance_row, terms_low, terms_high = [], [], []
            for child in children(node):
                budget.add("variance_cells", 8)
                samples = [reconstructed["row_ndu"][w][child] for w in range(8)]
                mean = math.fsum(samples) / 8.0
                variance = math.fsum((x - mean) ** 2 for x in samples) / 8.0
                variance_row.append(variance)
                terms_low.append(low_curvature * variance + lower[child] / growth)
                terms_high.append(high_curvature * variance + growth * upper[child])
            variances[node] = variance_row
            lower[node] = math.fsum(p * value for p, value in zip(probabilities[node][1:], terms_low))
            upper[node] = math.fsum(p * value for p, value in zip(probabilities[node][1:], terms_high))
            gaps[node] = math.fsum(reconstructed["row_ndu"][w][node] for w in range(8)) / 8.0 - reconstructed["cohort_ndu"][node]
            require(gaps[node] + VALUE_ATOL >= lower[node] and gaps[node] - VALUE_ATOL <= upper[node],
                    "reconstructed_Jensen_bound")
            for action in range(4):
                comparisons.close("Jensen_child_variance", variance_row[action], variances_saved[node][cue][action])
        for node in range(21):
            for name, computed in (("jensen_gap", gaps), ("jensen_lower", lower), ("jensen_upper", upper)):
                comparisons.close("reconstruct_" + name, computed[node], saved_jensen[name][node][cue])
        results.append({"cue": cue, "cohort_terminal": means[cue],
            "world_mean_by_fsum": recomputed_means,
            "stored_minus_recomputed_world_mean": [a - b for a, b in zip(means[cue], recomputed_means)],
            "raw_joint_path_mass": math.fsum(paths[cue]), "joint_path_probabilities": paths[cue],
            "stored_actor_cohort_ndu": saved_nodes["cohort_ndu"][0][cue],
            "stored_actor_risk_neutral": saved_nodes["cohort_rn"][0][cue],
            "stored_row_first_ndu": math.fsum(saved_nodes["row_ndu"][0][cue]) / 8.0,
            "reconstructed_nodes": {
                "cohort_ndu": [reconstructed["cohort_ndu"][i] for i in range(21)],
                "cohort_rn": [reconstructed["cohort_rn"][i] for i in range(21)],
                "row_ndu": [[reconstructed["row_ndu"][w][i] for i in range(21)] for w in range(8)],
                "row_rn": [[reconstructed["row_rn"][w][i] for i in range(21)] for w in range(8)]},
            "Jensen": {"gap": [gaps[i] for i in range(21)], "lower": [lower[i] for i in range(21)],
                "upper": [upper[i] for i in range(21)], "child_variances": [variances[i] for i in range(5)],
                "saved_gap": [saved_jensen["jensen_gap"][i][cue] for i in range(21)],
                "negative_gap_nodes": [i for i in range(21) if gaps[i] < 0.0],
                "interval_certificate": False}})
    roots = observation["root_values"]
    for name, source in (("cohort_ndu", "stored_actor_cohort_ndu"),
                         ("cohort_risk_neutral", "stored_actor_risk_neutral"),
                         ("row_first_ndu", "stored_row_first_ndu")):
        comparisons.close("saved_public_root_" + name, roots[name], math.fsum(r[source] for r in results) / 4.0)
    for name, source in (("mean_gap", "gap"), ("mean_gap_lower", "lower"), ("mean_gap_upper", "upper")):
        comparisons.close("evaluation_summary_" + name, summaries[name], math.fsum(r["Jensen"][source][0] for r in results) / 4.0)
    return {"split": split, "world_context_indices": observation["world_context_indices"],
        "world_weights": observation["world_weights"], "cohort_weights": observation["cohort_weights"],
        "saved_root_values": roots, "cues": results}
