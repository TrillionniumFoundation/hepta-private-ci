"""Source-only first-order dual-gradient B49 baseline; no execution entry.

An outer reviewed event must bind the exact original system, original parent,
shared numeric guard, profile, resources and bounded append-only trace writer.
Only the terminal iterate can become a candidate. No full-network BP occurs.
"""
import math
import time

DIMENSION = 49
ROWS = 1977
STEPS = 8192
LIPSCHITZ_UPPER = DIMENSION * ROWS
ARMS = ("original_rhs", "shared_numeric_guard_rhs")


class NumericalStop(Exception):
    pass


def need(condition, code):
    if not condition:
        raise NumericalStop(code)


def propose(arm, matrix, bounds, parent, np, budget, record, ledger):
    if arm not in ARMS:
        raise ValueError("EXACT_TWO_FROZEN_ARMS")
    return _propose(arm, matrix, bounds, parent, np, budget, record, ledger,
                    ROWS, DIMENSION, STEPS, True)


def propose_qualification(case, matrix, bounds, parent, np, budget, record, ledger):
    """Only tiny fixed engineering fixtures, before actual read admission."""
    if type(case) is not int or not 0 <= case < 16:
        raise ValueError("TINY_FIXED_QUALIFICATION_CASE")
    rows, dimension = matrix.shape
    if not 1 <= rows <= 4 or not 1 <= dimension <= 2:
        raise ValueError("NO_REAL_AXIS_IN_SMALL_QUALIFICATION")
    return _propose("qualification_"+str(case), matrix, bounds, parent,
                   np, budget, record, ledger, rows, dimension, 256, False)


def _propose(arm, matrix, bounds, parent, np, budget, record, ledger,
             rows, dimension, steps, require_bias):
    """Fixed accelerated projected gradient on lambda >= 0, per frozen arm.

    Exact-real target: min .5||beta-parent||^2 subject to A beta >= bounds.
    Gradient of the negative dual objective is A(parent + A.T @ lambda) - bounds.
    Both arms retain the same original rational-row acceptance system.
    Numeric proposal bounds and exact acceptance bounds are distinct inputs.

    `record` must charge/write each <=512-byte trace line before returning.
    Budget/writer exceptions propagate with partial counters kept in `ledger`.
    No active-set information, warm start, row screening or retry is allowed.
    """
    budget()
    lipschitz_upper = rows * dimension
    if arm in ledger:
        raise ValueError("ONE_CALL_FOR_EACH_FIXED_ARM")
    work = dict(iterations_started=0, iterations_completed=0,
                gradients_started=0, gradients_returned=0,
                gradients_validated=0, gradient_row_visits_started=0,
                gradient_row_visits_returned=0,
                matrix_forward_started=0, matrix_forward_returned=0,
                matrix_transpose_started=0, matrix_transpose_returned=0,
                coefficient_product_terms_returned=0,
                trace_norm_dots_started=0, trace_norm_dots_returned=0,
                trace_norm_product_terms_returned=0,
                orthant_projections_returned=0, acceleration_sqrt_returned=0,
                trace_records_started=0, trace_records_completed=0,
                final_reconstructions_started=0,
                final_reconstructions_returned=0)
    ledger[arm] = work
    started_cpu = time.process_time()
    started_wall = time.monotonic()
    eta = math.nextafter(1.0 / lipschitz_upper, 0.0)
    eta_n, eta_d = eta.as_integer_ratio()
    if not (eta_n > 0 and eta_n * lipschitz_upper <= eta_d):
        raise ValueError("EXACT_STEP_UPPER_BOUND")

    def answer(status, complete, point=None, multipliers=None):
        return dict(schema="hepta.b49-matched-dual-apg-proposal.v1",
            arm=arm, complete=complete, status=status, point=point,
            multipliers=multipliers, dimension=dimension,
            original_rows=rows, fixed_steps=steps,
            objective="minimum squared edit norm to original parent49",
            optimizer_state_is_deployed_parameter=False,
            step=eta.hex(), static_lipschitz_upper=lipschitz_upper,
            step_exact_numerator=eta_n, step_exact_denominator=eta_d,
            work=work.copy(), core_cpu_seconds=time.process_time()-started_cpu,
            core_wall_seconds=time.monotonic()-started_wall,
            exact_feasibility_claimed=False, exact_optimality_claimed=False,
            actual_producer_accepted=False, production_NDU=False,
            solver_calls=1, QP_or_LP_subroutine_calls=0,
            full_network_backpropagation=False, post_solver_choice=False,
            radius_enforced_by_this_proposal=False,
            original_actual_word_ball_gate_required=True,
            intermediate_candidate_forward_calls=0,
            retries=0, new_encoder=0, new_BFS=0, new_DP=0, new_PMF=0)

    def forward(a, x):
        work["matrix_forward_started"] += 1
        value = a @ x
        work["matrix_forward_returned"] += 1
        work["coefficient_product_terms_returned"] += rows * dimension
        return value

    def transpose(a, x):
        work["matrix_transpose_started"] += 1
        value = a.T @ x
        work["matrix_transpose_returned"] += 1
        work["coefficient_product_terms_returned"] += rows * dimension
        return value

    try:
        need(getattr(matrix, "shape", None) == (rows, dimension)
             and getattr(bounds, "shape", None) == (rows,)
             and getattr(parent, "shape", None) == (dimension,),
             "EXACT_1977_BY_49_PROPOSAL_AXIS")
        need(all(getattr(x, "dtype", None) == np.dtype("float64")
                 for x in (matrix, bounds, parent)), "F64_INPUT_NO_SILENT_CAST")
        a = np.array(matrix, dtype=np.float64, copy=True, order="C")
        b = np.array(bounds, dtype=np.float64, copy=True, order="C")
        beta0 = np.array(parent, dtype=np.float64, copy=True, order="C")
        need(np.isfinite(a).all() and np.isfinite(b).all()
             and np.isfinite(beta0).all(), "FINITE_ORIGINAL_PROPOSAL_INPUTS")
        need(np.all(np.abs(a) <= 1.0) and
             (not require_bias or np.all(np.abs(a[:, -1]) == 1.0)),
             "STATIC_ROW_NORM_BOUND_FROM_ORIGINAL_H48_AND_BIAS")
        a.flags.writeable = b.flags.writeable = beta0.flags.writeable = False
        lam = np.zeros(rows, dtype=np.float64)
        y = np.zeros(rows, dtype=np.float64)
        t = 1.0
        for index in range(steps):
            budget()
            work["iterations_started"] += 1
            work["gradients_started"] += 1
            work["gradient_row_visits_started"] += rows
            displacement = transpose(a, y)
            x = beta0 + displacement
            gradient = forward(a, x) - b
            work["gradients_returned"] += 1
            work["gradient_row_visits_returned"] += rows
            need(np.isfinite(displacement).all() and np.isfinite(x).all()
                 and np.isfinite(gradient).all(), "NONFINITE_FULL_GRADIENT")
            work["gradients_validated"] += 1
            new_lam = np.maximum(y - eta * gradient, 0.0)
            work["orthant_projections_returned"] += 1
            new_t = (1.0 + math.sqrt(1.0 + 4.0 * t * t)) / 2.0
            work["acceleration_sqrt_returned"] += 1
            momentum = (t - 1.0) / new_t
            new_y = new_lam + momentum * (new_lam - lam)
            need(np.isfinite(new_lam).all() and np.isfinite(new_y).all()
                 and math.isfinite(new_t) and new_t >= 1.0
                 and 0.0 <= momentum < 1.0
                 and np.all(new_lam >= 0.0), "NONFINITE_OR_INVALID_UPDATE")
            # y can be dual-infeasible. The trace names its gradient point,
            # and must not be interpreted as the terminal lambda candidate.
            work["trace_norm_dots_started"] += 1
            norm_squared = float(displacement @ displacement)
            work["trace_norm_dots_returned"] += 1
            work["trace_norm_product_terms_returned"] += dimension
            violation = float(np.max(-gradient))
            lambda_max = float(np.max(new_lam))
            need(all(math.isfinite(v) for v in (norm_squared, violation, lambda_max))
                 and norm_squared >= 0.0, "NONFINITE_TRACE_FIELDS")
            trace = dict(iteration=index + 1, point="accelerated_y_gradient",
                displacement_squared=norm_squared.hex(),
                max_row_violation=violation.hex(), lambda_max=lambda_max.hex(),
                t=new_t.hex(), momentum=momentum.hex(),
                all_rows=rows, candidate_chosen=False)
            work["trace_records_started"] += 1
            record(trace)
            work["trace_records_completed"] += 1
            lam, y, t = new_lam, new_y, new_t
            work["iterations_completed"] += 1
            budget()

        budget()
        work["final_reconstructions_started"] += 1
        final_displacement = transpose(a, lam)
        point = beta0 + final_displacement
        final_residual = b - forward(a, point)
        work["final_reconstructions_returned"] += 1
        need(np.isfinite(point).all() and np.isfinite(final_residual).all()
             and np.isfinite(lam).all() and np.all(lam >= 0.0),
             "NONFINITE_TERMINAL_PROPOSAL")
        need(work["iterations_completed"] == steps
             and work["gradients_validated"] == steps
             and work["trace_records_completed"] == steps,
             "COMPLETE_FIXED_ITERATION_AXIS")
        budget()
        result = answer("FIXED_ITERATIONS_COMPLETED_NOT_FEASIBILITY", True,
                        [float(v).hex() for v in point],
                        [float(v).hex() for v in lam])
        result["terminal_float_max_violation"] = float(np.max(final_residual)).hex()
        return result
    except (NumericalStop, FloatingPointError, OverflowError) as exc:
        code = str(exc) if isinstance(exc, NumericalStop) else "NUMERICAL_ARITHMETIC_STOP"
        return answer(code, False)
