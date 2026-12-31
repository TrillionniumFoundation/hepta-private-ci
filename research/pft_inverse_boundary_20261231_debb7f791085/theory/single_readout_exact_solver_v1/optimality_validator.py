"""Independent exact optimality predicate; does not import or call the solver.

It ignores the optimizer's branch in every mathematical decision. The common
codec/arithmetic and rational linear-system routine are shared, not the
centering, kernel-mean cancellation, rho threshold, or optimum formulas.
"""
import hashlib
from exact_arithmetic import (Arithmetic, MAX_RATIONAL_OPERATIONS, dot_quad,
                              matvec_quad, quadratic_system)
from exact_problem import read_problem, read_witness, quad_wire, fraction_wire


def validate_exact(problem_bytes, candidate_bytes, max_operations=MAX_RATIONAL_OPERATIONS):
    arithmetic = Arithmetic(max_operations)
    problem = read_problem(problem_bytes, arithmetic)
    candidate = read_witness(candidate_bytes, problem, arithmetic)
    field = candidate["field"]
    d, m = problem["d"], problem["m"]
    A, b, Q, beta = (problem[k] for k in ("A", "b", "Q", "beta"))
    w, risk = candidate["weight"], candidate["risk"]
    s, h, g, multiplier = (candidate[k] for k in ("s", "h", "g", "lambda"))

    Aw = matvec_quad(A, w, field)
    if any(x != field.constant(y) for x, y in zip(Aw, b)):
        raise ValueError("actual candidate violates exact A w = b")
    t = dot_quad([field.constant(x) for x in beta], w, field)
    Qw = matvec_quad(Q, w, field)
    q = dot_quad(w, Qw, field)
    remainder = risk - t.absolute()
    if q.sign() < 0 or remainder.sign() < 0 or remainder * remainder != q:
        raise ValueError("reported risk is not abs(beta dot w) plus the nonnegative root")

    if (field.constant(1) - s).sign() < 0 or (field.constant(1) + s).sign() < 0:
        raise ValueError("dual scalar exceeds absolute bound one")
    h_preimage = quadratic_system(Q, h, d, field)
    if h_preimage is None:
        raise ValueError("dual h is not in exact range Q")
    if any(x != y for x, y in zip(matvec_quad(Q, h_preimage, field), h)):
        raise ValueError("Q times returned preimage differs from h")
    dual_energy = dot_quad(h, h_preimage, field)
    if dual_energy.sign() < 0 or (field.constant(1) - dual_energy).sign() < 0:
        raise ValueError("dual h has Q-pseudoinverse energy outside [0,1]")

    if any(gi != s * bi + hi for gi, bi, hi in zip(g, beta, h)):
        raise ValueError("dual g differs from s beta plus h")
    At = [[row[j] for row in A] for j in range(d)]
    At_multiplier = matvec_quad(At, multiplier, field)
    if any(x != y for x, y in zip(At_multiplier, g)):
        raise ValueError("dual g differs from A transpose lambda")
    dual_value = dot_quad([field.constant(x) for x in b], multiplier, field)
    support_value = dot_quad(g, w, field)
    if support_value != risk or dual_value != risk:
        raise ValueError("primal upper value and feasible dual lower value differ")

    return {
        "schema": "pft.single-readout-exact-validation.v1",
        "accepted": True,
        "problem_sha256": problem["sha256"],
        "witness_sha256": hashlib.sha256(candidate_bytes).hexdigest(),
        "d": d, "m": m,
        "D": fraction_wire(field.D, arithmetic),
        "risk": quad_wire(risk), "dual_value": quad_wire(dual_value),
        "dual_energy": quad_wire(dual_energy),
        "rational_operations": arithmetic.operations,
        "operation_capacity": arithmetic.max_operations,
        "branch_used_for_mathematical_acceptance": False,
        "scope": "exact_fixed_rational_problem_global_optimum",
        "physical_edit_ball_checked": False,
        "native_rounding_checked": False,
        "model_behavior_checked": False,
    }
