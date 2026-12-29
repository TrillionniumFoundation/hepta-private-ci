"""Floating reconstruction and exact stored-mass transfer, never a model."""
from fractions import Fraction
import math

from .config import DIMENSION, FEE, FRACTION_BITS, KAPPA, PATHS, TOLERANCES


def scalar(value):
    if type(value) not in (int, float):
        raise ValueError("numeric scalar required")
    value = float(value)
    if not math.isfinite(value):
        raise ValueError("nonfinite scalar")
    return value


def vector(value, size, low, high=None):
    if not isinstance(value, list) or len(value) != size:
        raise ValueError("vector shape")
    result = [scalar(x) for x in value]
    if any(x < low or (high is not None and x > high) for x in result):
        raise ValueError("vector range")
    return result


def rational(value, work):
    work.charge("fraction_operations")
    value = value if isinstance(value, Fraction) else Fraction(value)
    if max(value.numerator.bit_length(), value.denominator.bit_length()) > FRACTION_BITS:
        raise ValueError("fraction bit cap")
    return value


def total(values, work):
    result = rational(0, work)
    for value in values:
        result = rational(result + value, work)
    return result


def packed(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}


def domain(value):
    value = scalar(value)
    if not -4 <= value <= 0:
        raise ValueError("terminal or continuation outside [-4,0]")
    return value


def flow(value, growth, work):
    work.charge("flows")
    value = domain(value)
    return domain(4.0 * growth * value / (4.0 + (1.0 - growth) * value))


def analyze_row(row, work, out):
    work.charge("rows")
    out.update({"status": "INCOMPLETE", "stage": "vectors",
                "context": row["context"], "split": row["split"],
                "observed_mode": row["observed_mode"], "public_root": row["public_root"]})
    observed = row["observed_mode"]
    probabilities = vector(row["path_probabilities"], 21, 0.0, 1.0)
    errors = vector(row["path_hidden_mse"], 21, 0.0)
    losses = vector(row["path_bounded_loss"], 21, 0.0, 1.0)
    p = [rational(x, work) for x in probabilities]
    mass = total(p, work)
    out["saved_mass"] = packed(mass)
    out["saved_mass_float"] = float(mass)
    out["mass_defect_float"] = float(mass - 1)
    out["saved_zero_probability_indices"] = [i for i, value in enumerate(p) if not value]
    if mass <= 0 or abs(float(mass - 1)) > TOLERANCES["mass_absolute"]:
        raise ValueError("saved probability mass")
    reconstructed_loss = []
    for error in errors:
        scaled = DIMENSION * error
        if not math.isfinite(scaled):
            raise ValueError("scaled saved error overflow")
        reconstructed_loss.append(scaled / (1.0 + scaled))
    out["loss_reconstruction_max_absolute_error"] = max(
        abs(a - b) for a, b in zip(losses, reconstructed_loss))
    if out["loss_reconstruction_max_absolute_error"] > TOLERANCES["loss_absolute"]:
        raise ValueError("saved MSE to bounded loss mismatch")
    terminal = [domain(-loss - FEE * len(path)) for loss, path in zip(losses, PATHS)]
    folded = list(p)
    dominated = rational(0, work)
    out["stage"] = "dominance_premises"
    out["dominance_pairs"] = []
    for first in range(4):
        stop, refine = 1 + first, 5 + 4 * first + observed
        pair = {"first_action": first, "stop_path_index": stop,
                "dominated_path_index": refine,
                "hidden_mse_difference": errors[refine] - errors[stop],
                "bounded_loss_difference": losses[refine] - losses[stop],
                "moved_probability": probabilities[refine]}
        out["dominance_pairs"].append(pair)
        if errors[refine] != errors[stop] or losses[refine] != losses[stop]:
            raise ValueError("last observed refine changed hidden loss")
        folded[stop] = rational(folded[stop] + p[refine], work)
        folded[refine] = rational(0, work)
        dominated = rational(dominated + p[refine], work)
    if total(folded, work) != mass or folded[0] != p[0]:
        raise ValueError("counterfactual transfer changed total/root stop")
    out["p_dom_exact_stored_mass"] = packed(dominated)
    out["p_dom"] = float(dominated)
    out["counterfactual_path_probabilities"] = [float(x) for x in folded]
    out["counterfactual_mass_preserved_exactly"] = True
    out["stage"] = "recursion"
    growth = math.exp(KAPPA)
    original_terms = [probabilities[0] * terminal[0]]
    counterfactual_terms = list(original_terms)
    out["child_nodes"] = []
    for first in range(4):
        indices = [1 + first] + list(range(5 + 4 * first, 9 + 4 * first))
        alpha = total((p[i] for i in indices), work)
        new_alpha = total((folded[i] for i in indices), work)
        if alpha != new_alpha:
            raise ValueError("root refinement group mass changed")
        node = {"first_action": first, "root_group_mass": float(alpha),
                "reachable_in_saved_law": bool(alpha)}
        out["child_nodes"].append(node)
        if not alpha:
            node["conditional_law"] = None
            continue
        beta = [float(rational(p[i] / alpha, work)) for i in indices]
        new_beta = [float(rational(folded[i] / alpha, work)) for i in indices]
        q = [terminal[indices[0]]] + [
            flow(terminal[i], growth, work) for i in indices[1:]]
        old_child = domain(math.fsum(a * b for a, b in zip(beta, q)))
        new_child = domain(math.fsum(a * b for a, b in zip(new_beta, q)))
        node.update({"conditional_law": beta, "counterfactual_conditional_law": new_beta,
                     "original_child_value": old_child,
                     "counterfactual_child_value": new_child,
                     "stop_minus_dominated_action": q[0] - q[observed + 1]})
        original_terms.append(float(alpha) * flow(old_child, growth, work))
        counterfactual_terms.append(float(alpha) * flow(new_child, growth, work))
    reconstructed = domain(math.fsum(original_terms))
    counterfactual = domain(math.fsum(counterfactual_terms))
    saved = domain(row["ndu_policy"])
    saved_rn = domain(row["risk_neutral_policy"])
    reconstructed_rn = domain(math.fsum(a * b for a, b in zip(probabilities, terminal)))
    gain = counterfactual - reconstructed
    float_bound = FEE * math.exp(-KAPPA) * float(dominated)
    coefficient = rational(dominated / 64, work)
    normalized_dominated = rational(dominated / mass, work)
    out.update({
        "stage": "reconstruction_checks",
        "saved_ndu": saved, "reconstructed_ndu": reconstructed,
        "counterfactual_ndu": counterfactual,
        "counterfactual_gain": gain,
        "counterfactual_minus_saved_ndu": counterfactual - saved,
        "ndu_reconstruction_absolute_error": abs(reconstructed - saved),
        "saved_risk_neutral": saved_rn, "reconstructed_risk_neutral": reconstructed_rn,
        "rn_reconstruction_absolute_error": abs(reconstructed_rn - saved_rn),
        "analytic_lower_bound_expression": {
            "coefficient": packed(coefficient), "exp_exponent": "-1/16",
            "interpretation": "real theorem for normalized conditional child law and unchanged saved root weights"},
        "analytic_bound_float_estimate": float_bound,
        "float_gain_minus_bound": gain - float_bound,
        "negative_float_gain": gain < 0,
        "real_bound_positive_for_saved_law": dominated > 0,
        "positive_mass_with_zero_float_gain": dominated > 0 and gain == 0,
        "primary_root_weights_renormalized": False,
        "numerical_lower_bound_certificate": False,
        "explicit_normalized_saved_law": {
            "p_dom_exact": packed(normalized_dominated),
            "original_ndu": reconstructed / float(mass),
            "counterfactual_ndu": counterfactual / float(mass),
            "gain": gain / float(mass),
            "bound_float_estimate": FEE * math.exp(-KAPPA) * float(normalized_dominated),
            "is_original_recorded_result": False},
    })
    if out["ndu_reconstruction_absolute_error"] > TOLERANCES["ndu_reconstruction_absolute"]:
        raise ValueError("original NDU reconstruction tolerance")
    if out["rn_reconstruction_absolute_error"] > TOLERANCES["rn_reconstruction_absolute"]:
        raise ValueError("original RN reconstruction tolerance")
    if out["float_gain_minus_bound"] < -TOLERANCES["float_bound_slack_absolute"]:
        raise ValueError("counterfactual floating gain/bound diagnostic")
    out["stage"] = "complete"
    out["status"] = "COMPLETE"
