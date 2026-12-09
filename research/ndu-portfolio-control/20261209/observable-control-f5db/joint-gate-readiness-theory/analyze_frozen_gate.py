"""Pure rational analysis of the unchanged frozen gate; no OS draws or gate run."""

import argparse
from fractions import Fraction as F
import hashlib
import json
from pathlib import Path


CANDIDATE = "cv_fixed_risk-seed202612091801"
MAXIMUM_BLOCKS = 2048
CAPITAL_BITS = 64
THRESHOLD = 80


def require(condition, message):
    if not condition:
        raise ValueError(message)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def profile_constants():
    income, beta, cap = F(1, 16), F(1), 4
    upper = [None] * 3 + [F(1)]
    probabilities = [None] * 3
    for depth in (2, 1, 0):
        upper[depth] = upper[depth + 1] / (beta + income * upper[depth + 1])
        probabilities[depth] = income * upper[depth + 1] / (beta + income * upper[depth + 1])
    lower = [value / 2 for value in upper]
    bias, rows = F(0), []
    for depth in (2, 1, 0):
        lip = beta / (beta + income * lower[depth + 1]) ** 2
        tail = upper[depth] * (probabilities[depth] / 2) ** (cap + 1)
        bias = lip * bias + tail
        rows.append({"depth": depth, "sample_upper": upper[depth], "sample_lower": lower[depth],
                     "continuation_probability": probabilities[depth], "L": lip,
                     "local_tail": tail, "remaining_bias_bound": bias})
    product, expected_core = F(1), F(0)
    for probability in probabilities:
        product *= (1 - probability ** (cap + 1)) / (1 - probability)
        expected_core += product
    return bias, list(reversed(rows)), product * 8, expected_core * 8


def constant_observation(increment, upper):
    """A counterfactual constant upper-increment sequence, never real observations."""
    scale = 1 << CAPITAL_BITS
    values = [scale] * 13
    factors = [1 - increment / (upper * (1 << j)) for j in range(13)]
    require(min(factors) >= 0, "Constant observation is outside the registered envelope")
    previous = F(1)
    for count in range(1, MAXIMUM_BLOCKS + 1):
        values = [value * factor.numerator // factor.denominator for value, factor in zip(values, factors, strict=True)]
        mixture = F(sum(values), 13 * scale)
        if mixture >= THRESHOLD:
            return {"constant_increment_upper": increment, "first_crossing_blocks": count,
                    "previous_mixture_lower": previous, "crossing_mixture_lower": mixture,
                    "is_actual_gate_observation": False}
        previous = mixture
    return {"constant_increment_upper": increment, "first_crossing_blocks": None,
            "mixture_lower_after_2048": previous, "is_actual_gate_observation": False}


def necessary_prefix_mean_threshold():
    """Exact bracket for the IDEAL mixture/Jensen bound, not a power estimate."""
    bits, n = 48, MAXIMUM_BLOCKS
    denominator = 1 << (bits + 12)
    right = THRESHOLD * 13 * denominator**n

    def crosses(numerator):
        return sum((denominator + numerator * (1 << (12 - j))) ** n for j in range(13)) >= right

    low, high = 0, 1 << (bits - 4)
    require(not crosses(low) and crosses(high), "Necessary-threshold bracket failed")
    while high - low > 1:
        middle = (low + high) // 2
        if crosses(middle):
            high = middle
        else:
            low = middle
    return F(low, 1 << bits), F(high, 1 << bits)


def serial(value):
    if isinstance(value, F):
        return {"fraction": str(value), "decimal": float(value)}
    if isinstance(value, dict):
        return {name: serial(item) for name, item in value.items()}
    if isinstance(value, (tuple, list)):
        return [serial(item) for item in value]
    return value


def main(args):
    study, math, neural = Path(args.study), Path(args.math_source), Path(args.neural_source)
    selection = json.loads((study / "SELECTION.json").read_text())
    analysis = json.loads((study / "RESULTS.json").read_text())
    protocol = json.loads((math / "PROTOCOL.json").read_text())
    require(selection["chosen_candidate"] == analysis["FIT_chosen_candidate"] == CANDIDATE,
            "This analysis cannot select a different model")
    comparison = next(row for row in analysis["all64_nominal_paired_comparisons"]
                      if row["left"] == CANDIDATE and row["right"] == "ancestor" and row["metric"] == "ndu_J")
    means = next(row["means"] for row in analysis["all_nine_confirmation_means"] if row["endpoint"] == CANDIDATE)
    observed_delta = F.from_float(comparison["mean_left_minus_right"])
    rb_risk, native_risk = F.from_float(means["joint"]), F.from_float(means["joint_sampled_text"])
    bias, profile, outputs, cores = profile_constants()
    require(bias == F(protocol["candidate_cap_bias"]), "Independent RR bias differs from frozen protocol")
    ndu_upper, risk_upper, rho = F(8, 19) + bias, F(27, 20), F(13, 20)
    ratio_low, ratio_high = necessary_prefix_mean_threshold()
    result = {"schema": "hepta.frozen-joint-gate.mathematical-readiness.v1", "status": "pure_analysis_complete",
              "candidate_unchanged": CANDIDATE, "tau": F(0), "rho": rho, "maximum_blocks": MAXIMUM_BLOCKS,
              "candidate_index_if_slot_one_is_unused": 1, "family_alpha": F(1, 20),
              "candidate_alpha": F(1, 40), "test_alpha_each": F(1, 80), "threshold_each": THRESHOLD,
              "slot_one_availability_independently_verified": False,
              "profile": profile, "candidate_only_bias": bias, "ndu_increment_upper": ndu_upper,
              "risk_increment_upper": risk_upper,
              "prior_fixed_confirmation_only": {"delta_J_binary64_record": observed_delta,
                  "delta_J_plus_B": observed_delta + bias, "absolute_delta_J_over_B": abs(observed_delta) / bias,
                  "RB_joint_risk": rb_risk, "native_sampled_text_joint_risk": native_risk,
                  "RB_risk_margin_to_cap": rho - rb_risk, "native_risk_margin_to_cap": rho - native_risk,
                  "not_fresh_gate_capital_or_population_guarantee": True},
              "constant_observation_counterfactuals": {
                  "ndu_all_upper_differences_equal_old_confirmation_mean": constant_observation(observed_delta + bias, ndu_upper),
                  "risk_all_upper_observations_equal_RB_summary_not_native_contract": constant_observation(rb_risk - rho, risk_upper),
                  "risk_all_upper_observations_equal_sampled_text_summary": constant_observation(native_risk - rho, risk_upper)},
              "necessary_crossing_prefix_mean_condition_by_2048": {
                  "normalized_favorable_margin_boundary_lower": ratio_low,
                  "normalized_favorable_margin_boundary_upper": ratio_high,
                  "ndu_required_negative_mean_D_magnitude_lower": bias + ndu_upper * ratio_low,
                  "ndu_required_negative_mean_D_magnitude_upper": bias + ndu_upper * ratio_high,
                  "risk_required_cap_margin_lower": risk_upper * ratio_low,
                  "risk_required_cap_margin_upper": risk_upper * ratio_high,
                  "basis": "Jensen bounds each ideal product by its constant-prefix-mean product; downward capital is smaller. Necessary only, not sufficient for variable observations or population feasibility."},
              "unchanged_cost_envelopes": {"roots_per_block": 8, "expected_outputs_per_block": outputs,
                  "expected_core_per_block": cores, "maximum_outputs_per_block": 1000, "maximum_core_per_block": 1240,
                  "fixed_2048_block_counterfactual_expected_outputs": outputs * MAXIMUM_BLOCKS,
                  "fixed_2048_block_counterfactual_expected_core": cores * MAXIMUM_BLOCKS,
                  "expectation_scope": "Unconditional fixed-2048-block thought experiment under the stated law; not expectation conditional on gate acceptance or on surviving a failure-prone run.",
                  "maximum_outputs_at_2048": 1000 * MAXIMUM_BLOCKS, "maximum_core_at_2048": 1240 * MAXIMUM_BLOCKS},
              "inputs": {str(path): sha(path) for path in (
                  study / "SELECTION.json", study / "RESULTS.json", math / "PROTOCOL.json", math / "positive_rr.py",
                  math / "joint_gate.py", neural / "gate_controller.py", neural / "gate_streams.py", neural / "gate_callback.py")},
              "source_sha256": sha(Path(__file__)), "scientific_gate_executed": False,
              "OS_draws": 0, "alpha_slots_reserved": 0, "neural_calls": 0,
              "gate_parameters_changed": False}
    with Path(args.output).open("x") as stream:
        json.dump(serial(result), stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")
    print(json.dumps({"status": result["status"], "B_new": float(bias),
                      "counterfactual_crossings": {key: value["first_crossing_blocks"] for key, value in result["constant_observation_counterfactuals"].items()},
                      "necessary_normalized_margin_interval": [float(ratio_low), float(ratio_high)]}, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for name in ("study", "math-source", "neural-source", "output"):
        parser.add_argument("--" + name, required=True)
    main(parser.parse_args())
