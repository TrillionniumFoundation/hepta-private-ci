"""Explicit finite-precision plan, with fixed-profile admission before allocation."""
from fractions import Fraction as F

from finite_common import ZERO, ONE, TWO, MAX_GRID_BITS, MAX_SERIES_TERMS, budget_only
from finite_inputs import validate_field, validate_task, coordinates


def _power_at_least(threshold, b, alignment=0):
    b.check(b.cmp(threshold, ONE) >= 0, "grid_threshold")
    integer = b.ceil(threshold)
    exponent = max(alignment, max(0, (integer - 1).bit_length()))
    b.check(exponent <= MAX_GRID_BITS, "grid_bits_admission", "budget",
            {"requested_grid_bits": exponent, "maximum_grid_bits": MAX_GRID_BITS})
    return exponent, b.power_two(exponent)


def build_plan(initial, task, budget):
    b = budget_only(budget)
    shape = validate_field(initial, b, initial=True)
    data = validate_task(task, initial, b)
    base = {"initial": initial, "task": task, "shape": shape, "W": data["W"]}
    if b.cmp(data["W"], ZERO) == 0:
        return dict(base, status="zero_weight")
    if shape["V"] == 1:
        return dict(base, status="single_class")
    K, V, d, N = shape["K"], shape["V"], shape["d"], data["N"]
    lam, z = coordinates(initial, task, b)
    omega = tuple(b.div(w, data["W"]) for w in task.weights)
    Zmax = b.maximum(b.absolute(value) for row in z for value in row)
    MH = b.maximum(b.absolute(value) for row in initial.H for value in row)
    Rsum = b.total(task.box)
    delta = initial.delta
    delta2, lambda2 = b.mul(delta, delta), b.mul(lam, lam)
    sigma2 = b.mul(initial.sigma, initial.sigma)
    alpha = b.sub(ONE, b.mul(F(V), delta))
    z2 = b.total(b.mul(w, b.dot(row, row)) for w, row in zip(omega, z))
    Lstar = b.add(b.div(b.add(ONE, z2), TWO), b.div(ONE, delta2))
    Ginf = b.add(b.add(ONE, Zmax), b.div(ONE, delta))
    M = F(3 * K)
    spatial = b.div(b.mul(b.mul(F(4), MH), Rsum), lam)
    temporal = b.div(
        b.mul(b.mul(b.mul(b.mul(F(4), sigma2), initial.T), F(d)), b.mul(MH, MH)),
        lambda2)
    COmega = b.add(TWO, b.add(spatial, temporal))
    rho = b.div(b.sub(task.c, task.retention), b.mul(TWO, task.c))
    xi = b.minimum((ONE, b.div(task.epsilon, F(64 * K))))
    eta = b.minimum((
        b.sub(ONE, task.c), b.div(rho, b.mul(TWO, COmega)),
        b.div(task.epsilon, b.mul(b.mul(F(4), Lstar), M))))
    CQ = b.add(b.add(Ginf, b.mul(TWO, xi)), b.mul(Lstar, M))
    Estar = b.minimum((
        ONE, b.div(b.mul(eta, task.epsilon),
                   b.mul(F(8), b.add(CQ, b.div(Lstar, TWO))))))
    CB = b.mul(F(V - 1), b.add(spatial, temporal))
    beta_threshold = b.maximum((ONE, b.div(F(K), Estar), b.div(F(4), rho)))
    B_threshold = b.maximum((
        ONE, b.div(F(4 * K * (V - 1)), Estar),
        b.div(b.mul(F(4), CB), rho)))
    p_beta, Qbeta = _power_at_least(beta_threshold, b)
    p_B, QB = _power_at_least(B_threshold, b, shape["alignment_bits"])
    E = b.add(b.div(F(K), F(2 * Qbeta)), b.div(F(2 * K * (V - 1)), F(QB)))
    EOmega = b.add(b.div(ONE, F(Qbeta)), b.div(CB, F(QB)))
    EQ = b.add(b.mul(CQ, E), b.div(b.mul(Lstar, b.mul(E, E)), TWO))
    b.check(b.cmp(EOmega, b.div(rho, TWO)) <= 0, "planned_retention_budget")
    b.check(b.cmp(EQ, b.div(b.mul(eta, task.epsilon), F(8))) <= 0,
            "planned_quantization_budget")
    d0 = b.div(b.mul(eta, task.epsilon), F(4))
    J = b.div(alpha, delta)
    Nmax = b.floor(b.div(J, d0))
    beta0 = b.maximum(b.absolute(value) for value in initial.beta)
    beta_increment = b.add(eta, b.div(ONE, F(2 * Qbeta)))
    Bmax = b.add(beta0, b.mul(F(Nmax), beta_increment))
    Amax = b.add(b.mul(TWO, Bmax), b.mul(TWO, Zmax))
    Cp = F(K + 1)
    Cr = b.add(b.div(ONE, delta), b.div(F(K), delta2))
    Dwidth = b.maximum((
        b.add(Cp, Cr),
        b.add(b.mul(Zmax, b.add(Cp, Cr)), b.div(Cr, delta))))
    zeta = b.div(b.mul(TWO, xi), Dwidth)
    # A safe integer upper bound for the minimal width order; no logarithms.
    width_order_bound = 1 + zeta.denominator.bit_length()
    uniform_order = max(1, b.ceil(b.mul(F(6), Amax)), width_order_bound)
    return dict(
        base, status="planned", lam=lam, z=z, omega=omega,
        Zmax=Zmax, MH=MH, Rsum=Rsum, alpha=alpha, J=J,
        L_star=Lstar, G_inf=Ginf, M=M, C_Omega=COmega, rho=rho,
        xi=xi, eta=eta, C_Q=CQ, E_star=Estar, C_B=CB,
        p_beta=p_beta, p_B=p_B, Q_beta=Qbeta, Q_B=QB,
        E=E, E_Omega=EOmega, E_Q=EQ, d0=d0, Nmax=Nmax,
        Bmax=Bmax, Amax=Amax, C_p=Cp, C_r=Cr, D_width=Dwidth,
        zeta=zeta, width_order_bound=width_order_bound,
        uniform_exp_order=uniform_order,
        uniform_exp_order_within_profile=(uniform_order <= MAX_SERIES_TERMS),
        symbolic_bit_bound={
            "expression": "2**P_op*(b0+2)-2",
            "P_op_expression": "1000*(1+N*K*(n+V+1)+N*d*V+K*V*V+K*K*d+K*d*V+K+V+d)",
            "N": N, "K": K, "V": V, "d": d, "n": uniform_order,
            "evaluated_or_allocated": False,
        },
        resource_guarantee="per-operation admission; no unconditional hardware completion",
    )
