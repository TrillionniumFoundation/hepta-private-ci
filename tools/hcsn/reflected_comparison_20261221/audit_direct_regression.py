"""Reconstruct saved design moments and independently solve all gain active sets."""
import numpy as np


def quantities(beta, hessian, target, normalized, rhs, square_mean, anchor_beta, free, active):
    gradient = hessian @ beta-target
    return {
        "free_stationarity_max": float(np.max(np.abs(gradient[free]))),
        "active_gradient_min": float(np.min(gradient[active])) if len(active) else None,
        "objective_without_constant": float(.5*beta @ hessian @ beta-target @ beta),
        "mean_squared_drive_residual": float(beta @ normalized @ beta-2*rhs @ beta+square_mean),
        "ridge_penalty": float(np.dot(beta-anchor_beta, beta-anchor_beta)),
    }


def audit_regression(audit, name, current, collocation, rows, regression, summary, protocol):
    floor = protocol["coordinates"]["gain_floor"]
    audit.check(name+"/regression_settings", regression["lambda_drive"] == 1
                and regression["absolute_gain_floor"] == floor
                and regression["anchor"] == "current effective coefficients"
                and regression["current_anchor_feasible"] is True)
    audit.check(name+"/current_anchor_domain", np.isfinite(current).all()
                and np.all(current[:, 6:] >= floor))
    audit.check(name+"/design_width", rows.ndim == 2 and rows.shape[1] == 9)
    audit.check(name+"/row_prefix_bound", len(rows) <= 10240)
    audit.check(name+"/intercept_column", np.all(rows[:, 0] == 1))
    audit.operations.setdefault("regression_rows_reaccumulated", 0)
    fitted, reports = np.zeros((4, 8)), []
    all_success = len(regression["cells"]) == 4
    for upper in range(4):
        prefix = name+f"/cell{upper}"
        source = rows[upper::4]
        x, y = source[:, :8], source[:, 8]
        audit.operations["regression_rows_reaccumulated"] += len(source)
        gram, rhs, square = x.T @ x, x.T @ y, float(y @ y)
        moments = collocation["cells"][upper]
        audit.check(prefix+"/row_count", moments["rows"] == len(source))
        audit.close(prefix+"/gram_from_all_rows", moments["gram"], gram)
        audit.close(prefix+"/rhs_from_all_rows", moments["rhs"], rhs)
        audit.close(prefix+"/y_square_from_all_rows", moments["y_square"], square)
        saved_gram = np.asarray(moments["gram"], dtype=float)
        audit.check(prefix+"/saved_gram_symmetry", np.array_equal(saved_gram, saved_gram.T))
        if upper >= len(regression["cells"]):
            all_success = False
            reports.append({"upper": upper, "fit_available": False, "rows": len(source)})
            continue
        cell = regression["cells"][upper]
        if "active_set_candidates" not in cell:
            all_success = False
            audit.check(prefix+"/declared_prefit_failure", cell["success"] is False and bool(cell.get("reason")))
            reports.append({"upper": upper, "native_failure": cell})
            continue
        if not audit.check(prefix+"/full_fit_rows", len(source) == 2560):
            all_success = False
            continue
        # The primary independent normal equations come from every raw saved row.
        scales = np.maximum(np.sqrt(np.diag(gram)/len(source)), 1e-8)
        scales[0] = 1.0
        audit.close(prefix+"/column_scales", cell["column_scales"], scales)
        audit.close(prefix+"/current_anchor", cell["current_anchor"], current[upper])
        audit.check(prefix+"/cell_settings", cell["rows"] == len(source)
                    and cell["lambda_drive"] == 1 and cell["gain_minimum"] == floor)
        normalized = gram/len(source)/np.outer(scales, scales)
        normalized_rhs = rhs/len(source)/scales
        anchor_beta = scales*current[upper]
        hessian = normalized+np.eye(8)
        target = normalized_rhs+anchor_beta
        tolerance = 1e-8*(1+np.max(np.abs(target)))
        eigenvalues = audit.eigvalsh(hessian)
        audit.check(prefix+"/independent_spd", eigenvalues.min() > 0)
        candidates = cell["active_set_candidates"]
        audit.check(prefix+"/all_four_masks", [case["active_gain_mask"] for case in candidates] == list(range(4)))
        eligible_native, eligible_independent, independent_cases = [], [], []
        for case in candidates:
            mask = int(case["active_gain_mask"])
            tag = prefix+f"/mask{mask}"
            active = np.array([6+bit for bit in range(2) if mask & (1 << bit)], dtype=int)
            free = np.array([j for j in range(8) if j not in active], dtype=int)
            beta = np.zeros(8)
            beta[active] = scales[active]*floor
            beta[free] = audit.solve(hessian[np.ix_(free, free)],
                target[free]-hessian[np.ix_(free, active)] @ beta[active], tag)
            coefficients = beta/scales
            coefficients[active] = floor
            beta = scales*coefficients
            independent_info = quantities(beta, hessian, target, normalized, normalized_rhs,
                square/len(source), anchor_beta, free, active)
            independent_valid = bool(np.all(coefficients[6:] >= floor)
                and independent_info["free_stationarity_max"] <= tolerance
                and (not len(active) or independent_info["active_gradient_min"] >= -tolerance))
            independent_cases.append({"mask": mask, "valid": independent_valid,
                "coefficients": coefficients.tolist(), **independent_info})
            if independent_valid:
                eligible_independent.append((independent_info["objective_without_constant"], mask, beta))
            if "effective_coefficients" not in case:
                audit.check(tag+"/declared_solve_failure", case["kkt_valid"] is False and bool(case.get("failure")))
                continue
            actual_c = np.asarray(case["effective_coefficients"], dtype=float)
            actual_beta = scales*actual_c
            audit.close(tag+"/independent_standardized_solution", actual_beta, beta)
            observed = quantities(actual_beta, hessian, target, normalized, normalized_rhs,
                square/len(source), anchor_beta, free, active)
            primal = bool(np.isfinite(actual_c).all() and np.all(actual_c[6:] >= floor))
            valid = bool(primal and observed["free_stationarity_max"] <= tolerance
                and (not len(active) or observed["active_gradient_min"] >= -tolerance))
            audit.check(tag+"/primal_valid", case["primal_valid"] == primal)
            audit.check(tag+"/kkt_valid", case["kkt_valid"] == valid)
            audit.check(tag+"/active_equalities", np.all(actual_c[active] == floor))
            audit.close(tag+"/kkt_tolerance", case["kkt_tolerance"], tolerance)
            for key, value in observed.items():
                if value is None:
                    audit.check(tag+"/"+key, case[key] is None)
                else:
                    audit.close(tag+"/"+key, case[key], value)
            if case["kkt_valid"]:
                eligible_native.append(case)
        expected_case = min(eligible_native, key=lambda item: item["objective_without_constant"]) if eligible_native else None
        chosen_mask = cell["chosen_active_gain_mask"]
        audit.check(prefix+"/native_selection_rule", chosen_mask == (expected_case["active_gain_mask"] if expected_case else None))
        audit.check(prefix+"/success_flag", cell["success"] == bool(expected_case))
        if expected_case is None:
            all_success = False
        else:
            fitted[upper] = expected_case["effective_coefficients"]
            audit.check(prefix+"/independent_feasible_solution_exists", bool(eligible_independent))
            if eligible_independent:
                best = min(eligible_independent, key=lambda item: (item[0], item[1]))
                audit.close(prefix+"/independent_optimal_standardized_solution", fitted[upper]*scales, best[2])
        reports.append({"upper": upper, "rows": len(source), "chosen_native_mask": chosen_mask,
                        "independent_eigenvalues": eigenvalues.tolist(),
                        "independent_active_sets": independent_cases})
    if summary["usable"]:
        audit.check(name+"/usable_requires_four_solutions", all_success)
        if all_success:
            audit.close(name+"/uncapped_direction", summary["uncapped_effective_direction"], fitted-current)
    else:
        audit.close(name+"/unusable_zero_return", summary["uncapped_effective_direction"], np.zeros((4, 8)))
    return {"cells": reports, "all_four_solutions": all_success,
            "scope": "New NumPy solves on saved binary64 design rows; no candidate model was evaluated"}
