"""Exact single-readout closed form; importing does not run a solver."""
from fractions import Fraction
from exact_arithmetic import (Arithmetic, Field, MAX_RATIONAL_OPERATIONS,
                              rational_system, quadratic_system,
                              matvec_fraction, matvec_quad, combine_columns)
from exact_problem import InfeasibleConstraints, read_problem, witness_bytes


def solve_exact(problem_bytes, max_operations=MAX_RATIONAL_OPERATIONS):
    arithmetic = Arithmetic(max_operations)
    problem = read_problem(problem_bytes, arithmetic)
    d, m = problem["d"], problem["m"]
    A, b, Q, beta = (problem[k] for k in ("A", "b", "Q", "beta"))
    constrained = rational_system(A, b, d, arithmetic)
    if constrained is None:
        raise InfeasibleConstraints("A w = b is exactly inconsistent")
    w0, columns = constrained["particular"], constrained["kernel"]
    n = len(columns)
    Qw0 = matvec_fraction(Q, w0, arithmetic)
    Qcolumns = [matvec_fraction(Q, col, arithmetic) for col in columns]
    H = [[arithmetic.dot(col, qcol) for qcol in Qcolumns] for col in columns]
    c = [arithmetic.dot(col, Qw0) for col in columns]
    centered = rational_system(H, [arithmetic.neg(x) for x in c], n, arithmetic)
    if centered is None:
        raise ArithmeticError("PSD quadratic centering unexpectedly inconsistent")
    shift = combine_columns(columns, centered["particular"], d, arithmetic)
    wbar = [arithmetic.add(x, y) for x, y in zip(w0, shift)]
    Qwbar = matvec_fraction(Q, wbar, arithmetic)
    if any(arithmetic.dot(col, Qwbar) for col in columns):
        raise ArithmeticError("quadratic centering identity failed")
    q0 = arithmetic.dot(wbar, Qwbar)
    if q0 < 0:
        raise ArithmeticError("negative quadratic energy after PSD validation")
    t0 = arithmetic.dot(beta, wbar)
    av = [arithmetic.dot(col, beta) for col in columns]
    sign_t0 = (t0 > 0) - (t0 < 0)
    cancel = None
    for u in centered["kernel"]:
        au = arithmetic.dot(av, u)
        if au:
            cancel = (u, au)
            break
    rho = None
    Nv = None
    if cancel is not None:
        branch = "kernel_mean_cancel"
        u, au = cancel
        factor = arithmetic.div(arithmetic.neg(t0), au)
        z = [arithmetic.mul(factor, x) for x in u]
        delta = combine_columns(columns, z, d, arithmetic)
        rational_weight = [arithmetic.add(x, y) for x, y in zip(wbar, delta)]
        qstar = q0
        field = Field(qstar, arithmetic)
        weight = [field.constant(x) for x in rational_weight]
        risk = field.root()
    else:
        v_solution = rational_system(H, av, n, arithmetic)
        if v_solution is None:
            raise ArithmeticError("annihilated kernel but H v = a inconsistent")
        v = v_solution["particular"]
        rho = arithmetic.dot(av, v)
        if rho < 0:
            raise ArithmeticError("negative rho after PSD validation")
        if not rho:
            if any(av):
                raise ArithmeticError("zero rho with nonzero range vector")
            branch = "constant_mean"
            qstar = q0
            field = Field(qstar, arithmetic)
            weight = [field.constant(x) for x in wbar]
            risk = field.constant(abs(t0)) + field.root()
        else:
            Nv = combine_columns(columns, v, d, arithmetic)
            one_minus = arithmetic.sub(Fraction(1), rho)
            left = arithmetic.mul(arithmetic.mul(t0, t0), one_minus)
            right = arithmetic.mul(arithmetic.mul(rho, rho), q0)
            clamp = rho >= 1 or arithmetic.compare(left, right) <= 0
            if clamp:
                branch = "clamped_zero_mean"
                factor = arithmetic.div(t0, rho)
                rational_weight = [arithmetic.sub(x, arithmetic.mul(y, factor))
                                   for x, y in zip(wbar, Nv)]
                qstar = arithmetic.add(q0, arithmetic.div(arithmetic.mul(t0, t0), rho))
                field = Field(qstar, arithmetic)
                weight = [field.constant(x) for x in rational_weight]
                risk = field.root()
            else:
                if not 0 < rho < 1 or not t0:
                    raise ArithmeticError("invalid interior branch")
                branch = "interior"
                qstar = arithmetic.div(q0, one_minus)
                field = Field(qstar, arithmetic)
                root = field.root()
                weight = [field.constant(x) - field.constant(sign_t0) * y * root
                          for x, y in zip(wbar, Nv)]
                risk = field.constant(abs(t0)) + one_minus * root

    zero = field.constant(0)
    if qstar:
        root = field.root()
        h = [x / root for x in matvec_quad(Q, weight, field)]
        if branch == "kernel_mean_cancel":
            s = zero
        elif branch in ("constant_mean", "interior"):
            s = field.constant(sign_t0)
        else:
            s = field.constant(t0) / field.constant(rho) / root
    elif risk.is_zero():
        s, h = zero, [field.constant(0) for _ in range(d)]
    elif branch == "constant_mean":
        s, h = field.constant(sign_t0), [field.constant(0) for _ in range(d)]
    elif branch == "interior":
        s = field.constant(sign_t0)
        h = [field.constant(arithmetic.mul(Fraction(-sign_t0), x))
             for x in matvec_fraction(Q, Nv, arithmetic)]
    else:
        raise ArithmeticError("unhandled zero-energy optimum")

    g = [s * coefficient + hi for coefficient, hi in zip(beta, h)]
    At = [[row[j] for row in A] for j in range(d)]
    multiplier = quadratic_system(At, g, m, field)
    if multiplier is None:
        raise ArithmeticError("constructed dual is not in range A transpose")
    result = witness_bytes(problem, field, branch, weight, risk, s, h, g, multiplier)
    return result, {
        "schema": "pft.single-readout-exact-solve-cost.v1",
        "problem_sha256": problem["sha256"],
        "d": d, "m": m, "free_dimension": n,
        "rank_A": constrained["rank"], "rank_H": centered["rank"],
        "branch": branch, "rational_operations": arithmetic.operations,
        "operation_capacity": arithmetic.max_operations,
        "witness_bytes": len(result),
        "orthogonal_kernel_assumed": False,
    }
