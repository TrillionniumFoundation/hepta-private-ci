"""Deterministic diagnostics on saved teacher numbers, not a training rerun."""
from fractions import Fraction
import math


class Diagnostics:
    def __init__(self):
        self.errors = {}

    def compare(self, name, actual, reference, where):
        if not math.isfinite(actual) or not math.isfinite(reference):
            raise ValueError("nonfinite numeric diagnostic: " + name)
        error = abs(actual - reference)
        record = self.errors.setdefault(name, {"count": 0, "maximum_absolute_difference": -1.0})
        record["count"] += 1
        if error > record["maximum_absolute_difference"]:
            record.update(maximum_absolute_difference=error, where=where,
                          observed=float(actual), reference=float(reference))

    def report(self):
        return {"arithmetic": "Python binary64 math functions plus exact Fraction sums of selected represented factors",
                "verdict": "diagnostic_only_no_tolerance_or_acceptance_inferred",
                "differences": self.errors}


def f64(value):
    return Fraction.from_float(float(value))


def score_words(events):
    """Exact real score of saved F64 h/p factors at phi0=0; row-major80+bias5."""
    score = [Fraction(0) for _ in range(85)]
    for event in events:
        features = event["policy_features"]
        chosen = event["action_index"]
        for action, probability in zip(event["legal_indices"], event["legal_probabilities"]):
            v = Fraction(3, 2) * (int(action == chosen) - f64(probability))
            for index, h in enumerate(features):
                score[5 * index + action] += f64(h) * v
            score[80 + action] += v
    return score


def degree_one_weights(samples):
    """The frozen reverse DP's scalar degree-one recurrence; no sample/law code."""
    weights = [0.0] * samples
    adjoint = 1.0
    for n in range(samples, 0, -1):
        take = 1.0 / n
        weights[n - 1] = adjoint * take
        adjoint = (1.0 - take) * adjoint
    return weights


def gradient(rows, proposal, diagnostics):
    ideal, dp = [Fraction(0) for _ in range(85)], [Fraction(0) for _ in range(85)]
    weights = degree_one_weights(32)
    prompt_values = []
    returns = proposal["return_value"]["values"]
    for p in range(16):
        running = 0.0
        for m in range(32):
            index = p * 32 + m
            utility = -math.expm1(-0.7 * returns[index]) / 0.7
            score = score_words(rows[index]["history"]["events"])
            u = f64(utility)
            for k in range(85):
                ideal[k] -= u * score[k] / 512
                dp[k] -= f64(weights[m]) * u * score[k] / 16
            take = 1.0 / (m + 1)
            running = (1.0 - take) * running + take * utility
        prompt_values.append(running)
        diagnostics.compare("train_prompt_utility_new_expm1_reference",
                            proposal["prompt_utility"]["values"][p], running, [p])
    diagnostics.compare("train_loss_new_expm1_reference", proposal["loss"]["values"][0],
                        -math.fsum(prompt_values) / 16, [])
    coordinates = []
    for k, observed in enumerate(proposal["gradient"]["values"]):
        diagnostics.compare("loss_gradient_ideal_mean", observed, float(ideal[k]), [k])
        diagnostics.compare("loss_gradient_dp_selected_words", observed, float(dp[k]), [k])
        coordinates.append({"coordinate": k, "observed_loss_gradient": observed,
            "ideal_weight_reference": float(ideal[k]), "dp_weight_reference": float(dp[k]),
            "exact_dp_selected_factor_sum": {"numerator": str(dp[k].numerator),
                                             "denominator": str(dp[k].denominator)}})
    return {"coordinates": coordinates, "dp_weights": weights,
            "parameter_order": "row_major_16_by_5_then_5_bias",
            "score_includes": "each actual selected policy log once; explicit STOP included",
            "physical_score_terms_added": 0, "forced_terminal_score_terms_added": 0,
            "reference_utility": "new Python math.expm1 from saved original training R",
            "original_per_world_torch_utility_words_available": False,
            "original_torch_backward_intermediates_available": False,
            "original_program_bitwise_reconstruction_claimed": False,
            "ideal_continuous_law_unbiasedness_claimed": False}


def values(label, rows, arrays, targets, diagnostics):
    """Compare saved external Q/R and evaluation functions; do not decode heads."""
    for index, row in enumerate(rows):
        p, m = row["prompt"], row["replica"]
        target = targets["values"][4 * p:4 * p + 4]
        quality = 1.0 - math.fsum((a - b) ** 2 for a, b in zip(row["emission"], target)) / 4.0
        diagnostics.compare(label + "_external_quality", arrays["quality"]["values"][index], quality, [p, m])
        reward = row["terminal_discount"] * arrays["quality"]["values"][index] - row["discounted_cost"]
        diagnostics.compare(label + "_return_from_saved_quality_and_cost",
                            arrays["return_value"]["values"][index], reward, [p, m])
        if label != "train":
            r = arrays["return_value"]["values"][index]
            diagnostics.compare(label + "_utility_new_expm1", arrays["utility"]["values"][index],
                                -math.expm1(-0.7 * r) / 0.7, [p, m])
            diagnostics.compare(label + "_partition_new_exp", arrays["partition"]["values"][index],
                                math.exp(-0.7 * r), [p, m])


def summaries(archive, arrays_by_label, differences, result, diagnostics):
    means = {}
    for label, arrays in arrays_by_label.items():
        summary = archive.json("round/experiment/" + label + ".summary.json")
        mean = lambda key: math.fsum(arrays[key]["values"]) / len(arrays[key]["values"])
        calculated = {"quality_mean": mean("quality"), "cost_mean": mean("discounted_cost"),
                      "return_mean": mean("return_value"), "utility_mean": mean("utility"),
                      "partition_mean": mean("partition")}
        calculated["CE_plugin_descriptive_only"] = -math.log(calculated["partition_mean"]) / 0.7
        for key, value in calculated.items():
            diagnostics.compare(label + "_summary_" + key, summary[key], value, [])
        means[label] = calculated
    contract = archive.json("round/experiment/task_contract.json")
    lower, upper = contract["bounds"]
    width = (-math.expm1(-0.7 * upper) + math.expm1(-0.7 * lower)) / 0.7
    radius = 2 * width * math.sqrt(math.log(1 / 0.025) / (2 * 1024))
    paired = {}
    candidate = arrays_by_label["candidate"]["utility"]["values"]
    for baseline in ("incumbent", "static_stop"):
        base = arrays_by_label[baseline]["utility"]["values"]
        saved = differences[baseline]["values"]
        recomputed = []
        for index, value in enumerate(candidate):
            comparison = base[index if baseline == "incumbent" else index // 64]
            delta = value - comparison
            diagnostics.compare("paired_" + baseline, saved[index], delta, [index // 64, index % 64])
            recomputed.append(delta)
        mean = math.fsum(recomputed) / 1024
        original = result["comparisons"][baseline]
        diagnostics.compare("paired_mean_" + baseline, original["utility_gain_mean"], mean, [])
        diagnostics.compare("paired_radius_" + baseline, original["hoeffding_radius"], radius, [])
        diagnostics.compare("paired_lower_" + baseline, original["statistical_lower_without_numeric_bound"],
                            mean - radius, [])
        paired[baseline] = {"saved_word_gain_mean_reference": mean,
                            "radius_diagnostic_reference": radius,
                            "paired_numeric_error_bound": None, "accepted": False}
    return {"means": means, "paired": paired,
            "scope": "fixed16 prompts,64 worlds each; no population of fresh prompts inferred",
            "independent_input_law_verified_by_seed": False,
            "sampler_bias_bound": None, "numerical_error_bound": None,
            "accepted": False}


def policy(rows, theta, label, diagnostics):
    """Check parameter use from saved h only; no state/encoder/transition replay."""
    for row in rows:
        for event in row["history"]["events"]:
            h, legal = event["policy_features"], event["legal_indices"]
            raw = [math.fsum(h[i] * theta[42 + 5 * i + j] for i in range(16)) + theta[122 + j]
                   for j in range(5)]
            logits = [1.5 * math.tanh(x) for x in raw]
            maximum = max(logits[j] for j in legal)
            normalizer = maximum + math.log(math.fsum(math.exp(logits[j] - maximum) for j in legal))
            location = [row["prompt"], row["replica"], event["decision_index"]]
            for j in range(5):
                diagnostics.compare(label + "_policy_logits_from_saved_h_parameters",
                                    event["policy_logits"][j], logits[j], location + [j])
            for position, j in enumerate(legal):
                logp = logits[j] - normalizer
                diagnostics.compare(label + "_policy_probability_from_saved_h_parameters",
                                    event["legal_probabilities"][position], math.exp(logp), location + [j])
                if j == event["action_index"]:
                    diagnostics.compare(label + "_selected_log_from_saved_h_parameters",
                                        event["selected_policy_log_density"], logp, location)
