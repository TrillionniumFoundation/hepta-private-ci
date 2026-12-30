"""One frozen shared-head margin construction; no radius or optimality claim."""
from fractions import Fraction
import numpy as np
from scipy.optimize import minimize

ACCEPT_MARGIN = 2.0**-10
SOLVE_MARGIN = 2.0**-9

class ConstructionFailure(ValueError):
    def __init__(self, message, arrays, diagnostics):
        super().__init__(message)
        self.arrays, self.diagnostics = arrays, diagnostics

def finite_array(value, name):
    if np.iscomplexobj(value):
        raise ValueError(name + " must be real")
    result = np.asarray(value, dtype=np.float64)
    if not np.isfinite(result).all():
        raise ValueError(name + " must be finite")
    return result

def exact_f32(value, name):
    a = finite_array(value, name)
    with np.errstate(over="ignore"):
        b = a.astype(np.float32)
    if not np.isfinite(b).all() or not np.array_equal(a, b.astype(np.float64)):
        raise ValueError(name + " must contain exact promoted F32 values")
    return b

def constraints(features, target_slots):
    h = finite_array(features, "captured features")
    slots = np.asarray(target_slots)
    if h.ndim != 3 or h.shape[0] < 1 or h.shape[1] < 2 or h.shape[2] < 1:
        raise ValueError("features must have nonempty group/candidate/width axes")
    if slots.shape != (h.shape[0],) or slots.dtype.kind not in "iu":
        raise ValueError("target slots must be an integer vector")
    if np.any(slots < 0) or np.any(slots >= h.shape[1]):
        raise ValueError("target slot is out of range")
    order = [(g, int(t), k) for g, t in enumerate(slots)
             for k in range(h.shape[1]) if k != t]
    matrix = np.stack([h[g, t]-h[g, k] for g, t, k in order])
    norms = np.linalg.norm(matrix, axis=1)
    if not np.isfinite(norms).all() or np.any(norms <= 0):
        raise ValueError("nonzero finite constraint rows are required")
    return matrix, norms, order

def construct_head(features, target_slots, base, a3, b3):
    base, a3, b3 = [exact_f32(value, name) for value, name in
                   [(base, "base"), (a3, "A3"), (b3, "B3")]]
    h = exact_f32(features, "captured features")
    matrix, row_norm, order = constraints(h, target_slots)
    if base.shape != (h.shape[-1],) or a3.shape != (1, h.shape[-1]) or b3.shape != (1, 1):
        raise ValueError("one shared head with scalar B3 is required")
    coefficient = float(b3[0, 0])
    if coefficient == 0:
        raise ValueError("fixed B3 must be nonzero")
    prior = base.astype(np.float64) + coefficient*a3[0].astype(np.float64)
    rhs = SOLVE_MARGIN-matrix @ prior
    normalized = matrix / row_norm[:, None]
    gram = normalized @ normalized.T
    scaled_rhs = rhs/row_norm
    scale = max(1.0, float(np.max(np.abs(scaled_rhs))))
    scaled_rhs = scaled_rhs/scale
    initial = np.maximum(scaled_rhs, 0.0)
    solved = minimize(lambda z: 0.5*float(z @ gram @ z)-float(scaled_rhs @ z),
                      initial, jac=lambda z: gram @ z-scaled_rhs,
                      method="SLSQP", bounds=[(0.0, None)]*len(matrix),
                      options={"maxiter": 2000, "ftol": 1e-14, "disp": False})
    raw_alpha = np.asarray(solved.x, dtype=np.float64)
    raw = {"raw_returned_z": raw_alpha.copy()}
    status = {"solver_success": bool(solved.success), "solver_status": int(solved.status),
              "solver_message": str(solved.message), "solver_iterations": int(solved.nit),
              "solver_invocations": 1, "maxiter": 2000, "ftol": 1e-14}
    if raw_alpha.shape != (len(matrix),) or not np.isfinite(raw_alpha).all():
        raise ConstructionFailure("single solver invocation returned nonfinite or malformed multipliers", raw, status)
    alpha = raw_alpha*scale/row_norm
    delta = matrix.T @ alpha
    new_a64 = a3.astype(np.float64) + delta[None]/coefficient
    with np.errstate(over="ignore"):
        new_a32 = new_a64.astype(np.float32)
    raw.update(alpha=alpha, delta_f64=delta, a3_f64=new_a64, a3_f32=new_a32)
    if not np.isfinite(delta).all() or not np.isfinite(new_a32).all():
        raise ConstructionFailure("nonfinite construction or F32 export", raw, status)
    margin64 = matrix @ (prior+delta)
    primal = 0.5*float(delta @ delta)
    dual = float(alpha @ rhs)-primal
    diagnostics = {"solver_success": bool(solved.success), "solver_status": int(solved.status),
                   "solver_message": str(solved.message), "solver_iterations": int(solved.nit),
                   "solver_invocations": 1, "maxiter": 2000, "ftol": 1e-14,
                   "raw_negative_multiplier_count": int(np.sum(raw_alpha < 0)),
                   "raw_minimum_multiplier": float(raw_alpha.min()),
                   "all_returned_multipliers_nonnegative": bool(np.all(raw_alpha >= 0)),
                   "returned_multiplier_clipping": False,
                   "dual_feasible_multiplier_sign": bool(np.all(alpha >= 0)),
                   "dual_objective_is_rigorous_lower_bound": False,
                   "primal_minus_dual_is_rigorous_optimality_gap": False,
                   "floating_minimum_constructed_margin": float(margin64.min()),
                   "floating_primal_objective": primal, "floating_dual_objective": dual,
                   "floating_primal_minus_dual": primal-dual,
                   "floating_complementarity_max_abs": float(np.max(np.abs(alpha*(matrix @ delta-rhs)))),
                   "optimality_proved": False, "radius_constraint": None,
                   "accept_margin": ACCEPT_MARGIN, "solve_margin": SOLVE_MARGIN}
    return {"raw_returned_z": raw_alpha, "a3_f32": new_a32, "a3_f64": new_a64, "alpha": alpha,
            "delta_f64": delta, "matrix_f64": matrix,
            "constraint_order": np.asarray(order, dtype=np.int64)}, diagnostics

def fraction(value):
    return Fraction.from_float(float(value))

def fraction_record(value):
    return {"numerator": str(value.numerator), "denominator": str(value.denominator)}

def exact_stored_check(features, target_slots, base, original_a3, b3, stored_a3):
    h, base, old, b, new = [exact_f32(value, name) for value, name in
        [(features, "features"), (base, "base"), (original_a3, "original A3"),
         (b3, "B3"), (stored_a3, "stored A3")]]
    _, _, order = constraints(h, target_slots)
    width = h.shape[-1]
    if base.shape != (width,) or old.shape != (1, width) or new.shape != old.shape or b.shape != (1, 1):
        raise ValueError("exact stored check shape mismatch")
    coefficient = fraction(b[0, 0])
    if coefficient == 0:
        raise ValueError("fixed B3 must be nonzero")
    prior = [fraction(base[j])+coefficient*fraction(old[0, j]) for j in range(width)]
    head = [fraction(base[j])+coefficient*fraction(new[0, j]) for j in range(width)]
    delta = [head[j]-prior[j] for j in range(width)]
    margins = [sum(((fraction(h[g, t, j])-fraction(h[g, k, j]))*head[j]
                   for j in range(width)), Fraction(0)) for g, t, k in order]
    delta_squared = sum((value*value for value in delta), Fraction(0))
    prior_squared = sum((value*value for value in prior), Fraction(0))
    accept = fraction(ACCEPT_MARGIN)
    gates = {"all_exact_margins_ge_accept": all(value >= accept for value in margins),
             "all_exact_margins_strictly_positive": all(value > 0 for value in margins),
             "minimum_exact_margin_float": float(min(margins)),
             "actual_stored_update_norm_float": float(np.sqrt(float(delta_squared))),
             "exact_update_norm_squared_float": float(delta_squared),
             "original_physical_head_norm_float": float(np.sqrt(float(prior_squared))),
             "relative_stored_update_norm_float": float(np.sqrt(float(delta_squared/prior_squared))) if prior_squared > 0 else None,
             "exact_margin_count": len(margins), "radius_constraint": None,
             "scope": "Exact dyadic captured features and base_F32+B3_F32*A3_F32; not native rounded arithmetic."}
    witness = {"constraint_order": order, "margins": [fraction_record(x) for x in margins],
               "update_norm_squared": fraction_record(delta_squared),
               "prior_norm_squared": fraction_record(prior_squared),
               "accept_margin": fraction_record(accept)}
    return gates, witness

