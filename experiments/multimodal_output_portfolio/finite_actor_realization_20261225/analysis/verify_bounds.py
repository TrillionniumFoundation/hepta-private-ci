"""Exact rational checks; recorded model margins remain numerical evidence."""
from argparse import ArgumentParser
from fractions import Fraction
import hashlib
import json
import math
from pathlib import Path

EXPORT_SHA256 = "2b355f6dc153229af40a009b12bdac3a3558d0d55c8c82bdb179ebc0cffa28a9"
GRID_QUALIFICATION_SHA256 = "512c7fe307e05563ad518008081a43c4b3d9cbad94d48908389d916928a50ae4"
SELECTED_MODEL_ID = "d306732754ad041be15fb9f360b9ca7f81413b3691ca8dd39006e7799d5763f9"
K = 4096


def ratio(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator),
            "approximation": float(value)}


def calculate(export, grid, actual_bias=None):
    if actual_bias is None:
        actual_bias = math.log(K)
    if not isinstance(actual_bias, float) or not math.isfinite(actual_bias):
        raise ValueError("the actual finite binary64 actor bias is required")
    if (not grid["passed"] or grid["complete_enumeration_winner"]["candidate_id"] != "selected:v:000:000"
            or grid["total_candidates_retained"] != 118100):
        raise ValueError("the frozen qualified constant-Emit vertex winner is required")
    selected = next(model for model in export["models"] if model["name"] == "selected")
    if selected["model_id"] != SELECTED_MODEL_ID:
        raise ValueError("this proof is bound to the already selected fixed physical model")
    b = Fraction.from_float(actual_bias)
    b_lower = Fraction(8317, 1000)
    if b < b_lower:
        raise ValueError("the finite bias fails the proved exponential lower bound")
    taylor, term = Fraction(1), Fraction(1)
    for degree in range(1, 41):
        term *= b_lower/degree
        taylor += term
    if not taylor > Fraction(8121, 2):
        raise AssertionError("the exact positive Taylor lower bound failed")
    exponential_upper = Fraction(1600, 1549)**128
    if not exponential_upper < 64:
        raise AssertionError("the exact e^4.08 upper comparison failed")
    delta = Fraction(1, 2500)
    delta_ideal = Fraction(13, 8*(K+2))
    path_tv = 2*delta
    sharper_path_tv = 1-(1-delta)**2
    moment_bound = path_tv/Fraction(229, 250)
    lam = Fraction(20, 21)
    ndu_bound = (1+lam)*Fraction(63, 4)*delta
    continuation = Fraction(1, 8)+delta
    work_bound = 4+18*(continuation+continuation**2)
    assert delta_ideal < delta
    assert moment_bound == Fraction(1, 1145)
    assert ndu_bound == Fraction(123, 10000)
    assert work_bound == Fraction(81753161, 12500000)
    coefficients_checked = 0
    maximum_fee = Fraction(0)
    for context in selected["contexts"]:
        for node in context["nodes"].values():
            terminal = Fraction.from_float(node["terminal_ce"])
            if not 0 <= terminal <= 1:
                raise AssertionError("the frozen conditional terminal value is outside [0,1]")
            rho, cubic, amplitude = (Fraction.from_float(node["coefficients"][key])
                for key in ("rho", "cubic", "amplitude"))
            width = Fraction(1)-Fraction.from_float(-.35)
            if not (rho >= Fraction(1, 20) and cubic >= 0 and amplitude > 0
                    and 2*amplitude*width < 1):
                raise AssertionError("the fixed preference coefficients lack monotone contraction")
            coefficients_checked += 1
            for edge in node["refinements"].values():
                maximum_fee = max(maximum_fee, Fraction.from_float(edge["current_fee"]))
    price = Fraction.from_float(export["price"])
    emit_fee = Fraction.from_float(3*export["price"])
    if not (emit_fee+2*maximum_fee < Fraction(1, 50)
            and price+emit_fee+2*maximum_fee < Fraction(21, 1000)):
        raise AssertionError("the widened value and net-return support bounds fail")
    baseline, vertex = grid["baseline"], grid["complete_enumeration_winner"]
    moment_gap = Fraction.from_float(baseline["moment"])-Fraction.from_float(vertex["moment"])
    ndu_gap = Fraction.from_float(vertex["ndu"])-Fraction.from_float(baseline["ndu"])
    return {
        "exact_rational_inequality_checks_passed": True,
        "model_id": SELECTED_MODEL_ID, "contexts": 2,
        "coefficients_checked": coefficients_checked, "k_fixed_in_advance": K,
        "actual_bias_binary64_hex": actual_bias.hex(),
        "actual_bias_as_exact_fraction": ratio(b),
        "positive_taylor_terms": 41,
        "positive_taylor_lower_at_8_317": ratio(taylor),
        "positive_taylor_lower_exceeds_4060_5": taylor > Fraction(8121, 2),
        "e_4_08_rational_upper": ratio(exponential_upper),
        "e_4_08_rational_upper_below_64": exponential_upper < 64,
        "ideal_log4096_action_tv": ratio(delta_ideal),
        "uniform_action_tv_bound": ratio(delta),
        "two_layer_path_tv_bound": ratio(path_tv),
        "sharper_two_layer_path_tv_bound": ratio(sharper_path_tv),
        "external_moment_absolute_difference_bound": ratio(moment_bound),
        "recursive_ndu_absolute_difference_bound": ratio(ndu_bound),
        "mean_work_upper_bound": ratio(work_bound), "maximum_path_work": 40,
        "frozen_numerical_literal_margins": {
            "vertex_vs_anchor_external_moment_gap": ratio(moment_gap),
            "vertex_vs_anchor_recursive_ndu_gain": ratio(ndu_gap),
            "moment_gap_exceeds_real_sufficient_bound": moment_gap > moment_bound,
            "ndu_gain_exceeds_real_sufficient_bound": ndu_gap > ndu_bound,
            "pointwise_lower_ndu_after_bound": vertex["ndu"]-float(ndu_bound),
            "pointwise_upper_external_moment_after_bound": vertex["moment"]+float(moment_bound)},
        "limits": {
            "real_softmax_bound_applies_to_the_recorded_finite_bias_as_a_real_parameter": True,
            "runtime_float_softmax_executed_by_this_script": False,
            "ordinary_float_grid_margins_are_outward_rounded_intervals": False,
            "frozen_terminal_ce_literals_are_recomputed_true_world_scores": False,
            "new_contexts_or_holdout_data_read": False,
            "neural_generator_global_optimality_claimed": False}}


def main():
    parser = ArgumentParser()
    parser.add_argument("--export", required=True, type=Path)
    parser.add_argument("--grid-qualification", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    arguments = parser.parse_args()
    digest = lambda p: hashlib.sha256(p.read_bytes()).hexdigest()
    if digest(arguments.export) != EXPORT_SHA256 or digest(arguments.grid_qualification) != GRID_QUALIFICATION_SHA256:
        raise ValueError("the fixed model export or complete policy qualification changed")
    result = calculate(json.loads(arguments.export.read_text()),
                       json.loads(arguments.grid_qualification.read_text()))
    result.update(input_export_sha256=EXPORT_SHA256, grid_qualification_sha256=GRID_QUALIFICATION_SHA256)
    arguments.output.write_text(json.dumps(result, indent=2)+"\n")
    print(json.dumps({"passed": result["exact_rational_inequality_checks_passed"],
        "output_sha256": digest(arguments.output),
        "moment_gap_condition": result["frozen_numerical_literal_margins"]["moment_gap_exceeds_real_sufficient_bound"],
        "ndu_gain_condition": result["frozen_numerical_literal_margins"]["ndu_gain_exceeds_real_sufficient_bound"]}))


if __name__ == "__main__":
    main()
