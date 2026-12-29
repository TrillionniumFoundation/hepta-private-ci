"""Same-saved-forward z/alpha partials; no solve, full evaluation, or implicit root."""
from copy import deepcopy
import math

from alpha_binding import accepted_solution, bind, close, scalar

ORIGIN_SOURCE_BLOB = "766a6488a0e6fec82a02c8eaf64cdf1cd6981284"
ORIGIN_SOURCE_FREEZE_SHA256 = "f773252181d45f3031e08a1397daddb8043f80a7f025758bbb50a8bf760864a0"


def _curve_alpha(state, alpha, length, h, hs, normalizer):
    # Partial at fixed state and fixed L. The second term differentiates A(alpha,L).
    numerator_only = (state*hs)/alpha
    denominator_term = h*normalizer
    value = math.fsum((numerator_only, -denominator_term))
    if state == 0.0:
        close(h, 0.0, "zero-state curve")
        value = 0.0
    elif state == length:
        close(h, 1.0, "endpoint curve")
        value = 0.0
    if not all(math.isfinite(v) for v in (numerator_only, denominator_term, value)):
        raise ArithmeticError("alpha partial is not representable in this F64 profile")
    return {"partial": value, "numerator_only": numerator_only,
            "denominator_term": denominator_term,
            "cancellation_scale": abs(numerator_only)+abs(denominator_term),
            "endpoint_identity_used": state in (0.0, length)}


def _augment(profile, point, forward_id, cotangent, origin, progress):
    cotangent = scalar(cotangent, "cotangent")
    joined = bind(profile, point, forward_id, progress)
    progress["phase"] = "alpha_curve_partials"
    normalizers = []
    for i in range(4):
        denominator = math.expm1(profile.alpha[i]*profile.length[i])
        if denominator <= 0 or not math.isfinite(denominator):
            raise ArithmeticError("positive alpha normalization denominator required")
        normalizers.append(profile.length[i]/denominator)
        progress["normalizer_completions"] += 1
    curves, late_curves = joined["curves"], joined["late_curves"]
    first_derivatives, last_derivatives = [], []
    progress["curve_partial_prefix"] = {"first": first_derivatives, "late": last_derivatives}
    for i in range(4):
        first_derivatives.append(_curve_alpha(joined["first"][i], profile.alpha[i], profile.length[i],
                                             *curves[i], normalizers[i]))
        progress["curve_partial_completions"] += 1
    for j in range(4):
        row = []
        last_derivatives.append(row)
        for i in range(4):
            row.append(_curve_alpha(joined["last"][j][i], profile.alpha[i], profile.length[i],
                                    *late_curves[j][i], normalizers[i]))
            progress["curve_partial_completions"] += 1

    progress["phase"] = "same_saved_point_chain_rule"
    gz, ga, wrong = [], [], []
    progress["parameter_partial_prefix"] = {"z": gz, "alpha": ga, "omitted_denominator": wrong}
    for i in range(4):
        z_terms, alpha_terms, wrong_terms = [], [], []
        for j in range(4):
            wd, wl = joined["weights"][j], joined["factors"][j]
            rd = 2*(profile.deadline_targets[j][i]-curves[i][0])
            rl = 2*(profile.late_targets[j][i]-late_curves[j][i][0])
            z_terms.extend((wd*rd*curves[i][1], wl*rl*late_curves[j][i][1]))
            alpha_terms.extend((wd*rd*first_derivatives[i]["partial"],
                                wl*rl*last_derivatives[j][i]["partial"]))
            wrong_terms.extend((wd*rd*first_derivatives[i]["numerator_only"],
                                wl*rl*last_derivatives[j][i]["numerator_only"]))
        gz.append(math.fsum(z_terms))
        ga.append(math.fsum(alpha_terms))
        wrong.append(math.fsum(wrong_terms))
        close(gz[i], point["initial_gradient"][i], "original initial_gradient")
        close(gz[i], joined["gradient"][0][i]+profile.price[i]/joined["outer_slope"],
              "initial gradient equals full gx plus paid-early-cost partial")
    if not all(math.isfinite(v) for row in (gz, ga, wrong) for v in row):
        raise ArithmeticError("nonfinite same-forward parameter partial")
    # Preserve the original z partial words after checking their chain-rule join.
    original_z = list(point["initial_gradient"])
    seeded = {"initial": [cotangent*v for v in original_z],
              "alpha": [cotangent*v for v in ga],
              "omitted_denominator_alpha": [cotangent*v for v in wrong]}
    if not all(math.isfinite(v) for row in seeded.values() for v in row):
        raise ArithmeticError("nonfinite seeded parameter cotangent")
    progress["phase"] = "complete"
    result = {"schema": "ndu.same-forward-alpha-state.v1", "complete": True,
              "forward_id": forward_id, "forward_id_authority": "caller label; not authenticated",
              "origin": origin, "origin_source_blob": ORIGIN_SOURCE_BLOB,
              "origin_source_freeze_sha256": ORIGIN_SOURCE_FREEZE_SHA256,
              "binding_sha256": joined["binding_sha256"], "binding": joined["snapshot"],
              "value": point["value"], "gradient": joined["gradient"],
              "gradient_flat": [v for row in joined["gradient"] for v in row],
              "initial_gradient": original_z, "alpha_gradient": ga,
              "omitted_denominator_alpha_gradient": wrong,
              "omitted_denominator_scope": "intentionally incorrect ablation; never the joint gradient",
              "cotangent": cotangent, "seeded": seeded,
              "alpha_curve_partials": {"first": first_derivatives, "late": last_derivatives},
              "normalizer_L_over_expm1_alpha_L": normalizers,
              "accepted_saved_root_residuals": joined["root_checks"],
              "same_forward": {name: deepcopy(point[name]) for name in (
                  "policy", "atom_values", "event_probabilities", "risk_partials", "weights",
                  "late_factors", "outer_slope", "late_slopes", "outer_root", "late_roots",
                  "first_state", "last_state", "first_curve_values_slopes", "last_curve_values_slopes")},
              "counts": {"normalizer_expm1": progress["normalizer_completions"],
                         "curve_alpha_partials": progress["curve_partial_completions"],
                         "new_full_evaluations": 0, "new_implicit_roots": 0, "new_solves": 0,
                         "model_forward_backward": 0},
              "partial_scope": "fixed q,L,law,fee,clock,targets; z and alpha independent coordinates",
              "envelope_scope": "accepted approximate solve is only an observed envelope proxy",
              "formal_roundoff_enclosure": False,
              "consumption_policy": "stateless; enclosing owner records attempts and prevents unauthorized replay"}
    return deepcopy(result)


def _entry(profile, supplied, forward_id, cotangent, origin):
    progress = {"phase": "input", "normalizer_completions": 0, "curve_partial_completions": 0,
                "new_full_evaluations": 0, "new_implicit_roots": 0, "new_solves": 0}
    try:
        point = accepted_solution(profile, supplied) if origin == "accepted_solve.final" else supplied
        return _augment(profile, point, forward_id, cotangent, origin, progress)
    except BaseException as error:
        # No reset, recomputation, solver fallback, or loss of the completed derivative prefix.
        error.diagnostics = {"adapter": deepcopy(progress), "cause": getattr(error, "diagnostics", None)}
        raise


def augment_solve(profile, solution, *, forward_id, cotangent=1.0):
    """Read exactly solution.final. Does not execute full, reduced, root, or solve."""
    return _entry(profile, solution, forward_id, cotangent, "accepted_solve.final")


def augment_full(profile, final, *, forward_id, cotangent=1.0):
    """Fixed-control qualification path; does not assert an optimized envelope."""
    return _entry(profile, final, forward_id, cotangent, "fixed_control_full_record")
