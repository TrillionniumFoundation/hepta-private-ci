"""Audit existing finite-difference records without new model evaluations."""
import numpy as np

from audit_direct_common import boolean, effective, prediction_arrays


def audit_preflight(audit, execution, protocol):
    directory = execution / "preflight"
    parameters = audit.parameters(directory / "INITIALIZER.f64le")
    current = effective(parameters)
    weights, bias = parameters[76:156].reshape(8, 10), parameters[156:166]
    b_samples, b_labels, b_features, b_logits, b_ce = prediction_arrays(audit.csv(directory / "BASELINE.csv"))
    audit.check("preflight/baseline_identity", len(b_samples) == 1
                and b_samples[0] == protocol["preflight"]["fit_sample_index"]
                and b_labels[0] == protocol["preflight"]["label"])
    audit.close("preflight/baseline_head", b_logits, audit.head(b_features, weights, bias))
    audit.close("preflight/baseline_ce", b_ce, audit.ce(b_logits, b_labels), atol=2e-12, rtol=2e-12)
    gradient = audit.json(directory / "GRADIENT.json")
    raw = np.asarray(gradient["raw_mean_all166"], dtype=float)
    analytic = np.asarray(gradient["effective_mean32"], dtype=float)
    expected_gradient = np.empty((4, 8))
    for upper in range(4):
        for column in range(8):
            index = [24+upper, 48+upper, 52+4*upper, 53+4*upper,
                     54+4*upper, 55+4*upper, 36+2*upper, 37+2*upper][column]
            slope = 1.0
            if column >= 6:
                exponential = np.exp(-abs(parameters[index]))
                slope = 1/(1+exponential) if parameters[index] >= 0 else exponential/(1+exponential)
            expected_gradient[upper, column] = raw[index]/slope
    audit.close("preflight/effective_chain_rule", analytic, expected_gradient)
    checks = audit.csv(directory / "CHECKS.csv")
    prediction_rows = audit.csv(directory / "PERTURBED_PREDICTIONS.csv")
    samples, labels, features, logits, saved_ce = prediction_arrays(prediction_rows)
    audit.check("preflight/row_counts", len(checks) == 64 and len(prediction_rows) == 128)
    audit.check("preflight/sample_and_label", np.all(samples == protocol["preflight"]["fit_sample_index"])
                and np.all(labels == protocol["preflight"]["label"]))
    recomputed_ce = audit.ce(logits, labels)
    audit.close("preflight/perturbed_head", logits, audit.head(features, weights, bias))
    audit.close("preflight/perturbed_logit_ce", saved_ce, recomputed_ce, atol=2e-12, rtol=2e-12)
    recomputed_errors = []
    for position, row in enumerate(checks):
        name = f"preflight/check{position:02}"
        upper, column = int(row["upper"]), int(row["column"])
        step = float(row["step"])
        expected_upper, remainder = divmod(position, 16)
        expected_column, step_index = divmod(remainder, 2)
        audit.check(name+"/registered_order", int(row["check"]) == position and upper == expected_upper
                    and column == expected_column and step == protocol["preflight"]["absolute_fd_steps"][step_index])
        index = [24+upper, 48+upper, 52+4*upper, 53+4*upper,
                 54+4*upper, 55+4*upper, 36+2*upper, 37+2*upper][column]
        audit.check(name+"/coordinate_map", int(row["raw_parameter_index"]) == index)
        audit.close(name+"/current", float(row["current_effective"]), current[upper, column])
        audit.close(name+"/requested_displacements", [float(row["requested_plus"]), float(row["requested_minus"])],
                    [float(row["current_effective"])+step, float(row["current_effective"])-step])
        plus, minus = float(row["plus_CE"]), float(row["minus_CE"])
        audit.close(name+"/prediction_row_binding", [plus, minus], saved_ce[2*position:2*position+2],
                    atol=1e-15, rtol=1e-14)
        # This recomputes saved scalar arithmetic, not a fresh finite difference.
        audit.operations["saved_ce_difference_arithmetic"] += 1
        difference = (plus-minus)/(2*step)
        derivative = float(row["analytic_effective_gradient"])
        error = abs(derivative-difference)/(1+abs(derivative)+abs(difference))
        audit.close(name+"/analytic_binding", derivative, analytic[upper, column])
        audit.close(name+"/central_difference_arithmetic", float(row["central_difference"]), difference,
                    atol=1e-15, rtol=1e-13)
        audit.close(name+"/scaled_error_arithmetic", float(row["scaled_error"]), error,
                    atol=1e-15, rtol=1e-13)
        expected_pass = error <= protocol["preflight"]["error_limit"]
        expected_pass = expected_pass and boolean(row["plus_frozen134"]) and boolean(row["minus_frozen134"])
        audit.check(name+"/reported_pass_gate", boolean(row["passed"]) == expected_pass)
        recomputed_errors.append(error)
    summary = audit.json(directory / "SUMMARY.json")
    details = summary["details"]
    audit.check("preflight/summary_count", details["checks"] == len(checks))
    if recomputed_errors:
        audit.close("preflight/summary_maximum", details["maximum_scaled_error"], max(recomputed_errors),
                    atol=1e-15, rtol=1e-13)
    return {"saved_checks": len(checks), "logit_rows_recomputed": len(prediction_rows)+len(b_samples),
            "maximum_saved_scaled_error_recomputed": max(recomputed_errors) if recomputed_errors else None,
            "scope": "Saved CE/gradient-coordinate/FD arithmetic; does not independently compute a body derivative or rerun any perturbation"}
