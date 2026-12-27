"""Source-only one phase-I LP; dependencies/profile are injected by the frozen entry."""
import struct
ROWS, DIM = 597, 86
TARGETS = (330, 333, 336, 339)
OPTIONS = {"presolve": True, "maxiter": 2000, "time_limit": 10.0,
           "primal_feasibility_tolerance": 1e-9, "dual_feasibility_tolerance": 1e-9,
           "simplex_dual_edge_weight_strategy": "dantzig", "disp": False,
           "threads": 1}


def need(ok, message):
    if not ok:
        raise ValueError(message)


def propose_once(np, linprog, raw_xbar, charge, before_call, after_return):
    need(type(raw_xbar) is bytes and len(raw_xbar) == ROWS * DIM * 8, "complete raw XBAR")
    view = np.frombuffer(raw_xbar, dtype="<f8").reshape(ROWS, DIM)
    need(view.tobytes(order="C") == raw_xbar, "byte-identical finite input view")
    matrix = np.empty((ROWS, DIM + 1), dtype=np.float64)
    matrix[:, :DIM] = view
    for i in TARGETS:
        matrix[i, :DIM] = -matrix[i, :DIM]
    matrix[:, DIM] = -1.0
    rhs = np.full(ROWS, -1.0, dtype=np.float64)
    objective = np.zeros(DIM + 1, dtype=np.float64)
    objective[DIM] = 1.0
    bounds = [(None, None)] * DIM + [(0.0, None)]
    charge("LP_matrix_entries_assigned", ROWS * (DIM + 1))
    charge("target_coefficient_sign_changes", len(TARGETS) * DIM)
    before_call({"variables": 87, "inequalities": 597, "free_gate_variables": 86,
                 "nonnegative_slack_variables": 1, "method": "highs-ds", "options": dict(OPTIONS)})
    charge("LP_call_intents", 1)
    result = linprog(objective, A_ub=matrix, b_ub=rhs, bounds=bounds,
                     method="highs-ds", options=dict(OPTIONS))
    charge("LP_calls_returned", 1, False)
    # Retain the bounded complete return before a cooperative deadline or
    # malformed-vector rejection can interrupt the caller's posterior path.
    arrays, vector_metadata = {}, {}
    vector_errors = []
    for name, value, expected in (
        ("x87", result.x, 87), ("inequality_slack597", result.slack, 597),
        ("marginals597", result.ineqlin.marginals, 597)):
        if value is None:
            arrays[name] = None
            vector_metadata[name] = {"available": False}
        else:
            complete = (type(value) is np.ndarray and
                        value.dtype == np.dtype("float64") and value.shape == (expected,))
            vector_metadata[name] = {"available": True, "complete_expected_vector": complete,
                                     "python_type": type(value).__name__,
                                     "shape": list(value.shape) if type(value) is np.ndarray else None,
                                     "dtype": str(value.dtype) if type(value) is np.ndarray else None}
            if complete:
                arrays[name] = value.astype("<f8", copy=False).tobytes(order="C")
            else:
                arrays[name] = None
                vector_errors.append(name)
    summary = {"status": int(result.status), "message": str(result.message),
               "success": bool(result.success),
               "nit": None if result.nit is None else int(result.nit),
               "fun_raw_f64_le_hex": None if result.fun is None else struct.pack("<d", float(result.fun)).hex(),
               "numerical_status_does_not_prove_feasibility_or_infeasibility": True,
               "followup_solver_or_changed_constraints": False,
               "vector_metadata": vector_metadata, "vector_shape_errors": vector_errors,
               "retention_precedes_cooperative_post_return_deadline": True}
    after_return(summary, arrays)
    charge("LP_returns_retained", 1)
    need(not vector_errors, "complete raw solver vectors after retaining return header")
    return summary, arrays

