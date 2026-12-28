"""Physical slack constrained margin LPs and protected input geometry."""

import numpy as np
from scipy.linalg import block_diag
from scipy.optimize import linprog
from scipy.special import logsumexp

from ..support import pinv
from .operators import physical_jacobian


def prepare(inputs, protected, protocol, ledger):
    with ledger.measure("input_projection"):
        ledger.count("input_projection_calls")
        error = float(np.linalg.norm(protected.T @ protected - np.eye(protected.shape[1])))
        if error > 1e-12:
            raise ValueError("protected columns must be orthonormal")
        projection = np.eye(inputs.shape[0]) - protected @ protected.T
        projected = projection @ inputs
    with ledger.measure("input_svd"):
        ledger.count("input_svd_calls")
        inverse, info = pinv(projected, protocol["algorithm"]["svd_relative_rank_threshold"])
        row_projection = inverse @ projected
        info.update({"full_column_rank": info["rank"] == inputs.shape[1],
                     "protected_rank": protected.shape[1], "orthogonality_residual": error})
    return {"input_projection": projection, "projected_inputs": projected,
            "projected_input_pseudoinverse": inverse, "input_row_projection": row_projection}, info


def margin_values(logits, labels):
    examples, classes = logits.shape[1], logits.shape[0]
    wrong = np.arange(classes)[None, :] != labels[:, None]
    values = logits[labels, np.arange(examples)][:, None] - logits.T
    return values[wrong].reshape(examples, classes - 1)


def solve(physical, logits, labels, readout, protocol, ledger):
    settings = protocol["algorithm"]
    populations, _, examples = physical.shape
    width = np.tile(np.subtract(protocol["physical_box"]["upper"], protocol["physical_box"]["lower"]), populations)
    lower = np.tile(protocol["physical_box"]["lower"], populations)
    dimension = width.size
    theta = physical.reshape(dimension, examples)
    fraction = (theta - lower[:, None]) / width[:, None]
    directions = np.zeros_like(theta)
    normalized = np.zeros_like(theta)
    gammas = np.zeros(examples)
    jacobians = np.zeros((examples, dimension, dimension))
    inequalities = np.zeros((examples, readout.shape[0] - 1, dimension + 1))
    solutions = np.zeros((examples, dimension + 1))
    records = []
    complete = True
    for sample in range(examples):
        with ledger.measure("direction_assembly"):
            blocks = [physical_jacobian(physical[group, :, sample],
                protocol["physics"]["horizon"], protocol["physics"]["reset_margin"])
                for group in range(populations)]
            jacobian = block_diag(*blocks)
            ledger.count("analytic_population_jacobians", populations)
            jacobians[sample] = jacobian
            local = jacobian * width[None, :]
            other = np.arange(readout.shape[0]) != labels[sample]
            margins = readout[labels[sample]][None, :] - readout[other]
            inequality = np.column_stack((-margins @ local, np.ones(other.sum())))
            inequalities[sample] = inequality
            low = -settings["slack_fraction"] * fraction[:, sample]
            high = settings["slack_fraction"] * (1 - fraction[:, sample])
        with ledger.measure("jacobian_condition_svd"):
            ledger.count("jacobian_condition_svd_calls", 2)
            physical_condition = float(np.linalg.cond(jacobian))
            latent_condition = float(np.linalg.cond(jacobian * (
                width * fraction[:, sample] * (1 - fraction[:, sample]))[None, :]))
        try:
            with ledger.measure("linear_program"):
                ledger.count("lp_attempts")
                result = linprog(np.r_[np.zeros(dimension), -1.0], A_ub=inequality,
                    b_ub=np.zeros(other.sum()), bounds=list(zip(low, high)) + [(0, None)],
                    method="highs", options={"primal_feasibility_tolerance": settings["lp_solver_tolerance"],
                                             "dual_feasibility_tolerance": settings["lp_solver_tolerance"]})
                ledger.count("lp_returned")
        except Exception as error:
            ledger.count("lp_exceptions")
            ledger.count("lp_rejected")
            complete = False
            records.append({"sample": sample, "label": int(labels[sample]),
                            "solver_success": False, "validation_passed": False,
                            "error": {"type": type(error).__name__, "message": str(error)}})
            continue
        with ledger.measure("direction_validation"):
            row = {"sample": sample, "label": int(labels[sample]), "solver_success": bool(result.success),
                   "solver_status": int(result.status), "solver_message": str(result.message),
                   "solver_iterations": int(result.nit) if result.nit is not None else None, "minimum_normalized_slack": float(
                       np.minimum(fraction[:, sample], 1 - fraction[:, sample]).min()),
                   "physical_jacobian_condition": physical_condition if np.isfinite(physical_condition) else None,
                   "latent_jacobian_condition": latent_condition if np.isfinite(latent_condition) else None}
            valid = False
            if result.success and result.x is not None and np.isfinite(result.x).all():
                solutions[sample] = result.x
                velocity = result.x[:-1]
                normalized[:, sample] = velocity
                directions[:, sample] = width * velocity
                actual_margin = margins @ (local @ velocity)
                gammas[sample] = float(actual_margin.min())
                bound_error = float(max(np.max(low - velocity), np.max(velocity - high), 0))
                primal_error = float(np.maximum(inequality @ result.x, 0).max(initial=0))
                valid = (gammas[sample] > 0 and bound_error <= settings["lp_validation_tolerance"]
                         and primal_error <= settings["lp_validation_tolerance"])
                row.update({"objective_gamma": float(result.x[-1]),
                            "measured_minimum_linear_margin": gammas[sample],
                            "bound_max_violation": bound_error, "primal_max_violation": primal_error})
            row["validation_passed"] = bool(valid)
            complete = complete and valid
            ledger.count("lp_validated" if valid else "lp_rejected")
            records.append(row)
    with ledger.measure("direction_validation"):
        probability = np.exp(logits[labels, np.arange(examples)] - logsumexp(logits, axis=0))
        derivative_bound = -(1 - probability) * gammas
        logit_velocity = np.column_stack([readout @ (jacobians[i] @ directions[:, i])
                                         for i in range(examples)])
        probabilities = np.exp(logits - logsumexp(logits, axis=0, keepdims=True))
        probabilities[labels, np.arange(examples)] -= 1
        actual_derivative = np.sum(probabilities * logit_velocity, axis=0)
    return {"complete": bool(complete), "records": records,
            "mean_ce_descent_lower_bound": float(-derivative_bound.mean()),
            "maximum_derivative_bound_violation": float(np.maximum(actual_derivative - derivative_bound, 0).max()),
            "arrays": {"physical_direction": directions.reshape(physical.shape),
                       "normalized_direction": normalized, "normalized_physical": fraction,
                       "analytic_jacobians": jacobians, "lp_inequality_matrices": inequalities,
                       "lp_solutions": solutions, "linear_margin_lower_bounds": gammas,
                       "current_correct_probability": probability, "ce_derivative": actual_derivative,
                       "ce_derivative_upper_bound": derivative_bound}}
