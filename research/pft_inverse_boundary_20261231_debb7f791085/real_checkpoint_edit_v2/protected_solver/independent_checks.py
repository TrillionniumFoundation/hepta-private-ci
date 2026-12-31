"""Original-matrix and FP32 row-path checks, independent of the solver.

No protected_row import: acceptance never relies on its solve status, basis,
rank decision, projected residual, or normal-equation residual.
"""

import math
import numpy as np


def check_factors(base, parent_a, parent_b, new_a, new_b, bias, protection,
                  features, targets, protection_atol, write_atol, update_norm_max):
    values = [np.asarray(x) for x in (base, parent_a, parent_b, new_a, new_b, bias, protection, features, targets)]
    if any(not np.isfinite(x).all() for x in values):
        raise ValueError("Every source and candidate array must be finite")
    base, pa, pb, na, nb, bias, k, h, y = values
    if base.ndim != 2:
        raise ValueError("Base must be a matrix")
    d = base.shape[1]
    if d == 0 or base.shape != (1, d) or pa.shape != (1, d) or na.shape != (1, d) or pb.shape != (1, 1) or nb.shape != (1, 1):
        raise ValueError("Expected one row and rank-one factors")
    if k.ndim != 2 or h.ndim != 2 or k.shape[0] != d or h.shape[0] != d or bias.shape != (1,) or y.shape != (1, h.shape[1]):
        raise ValueError("Invalid feature, target, or bias dimensions")
    if na.dtype != np.float32 or nb.dtype != np.float32:
        raise ValueError("Serialized candidate factors must be float32")
    if any(not math.isfinite(t) or t < 0 for t in (protection_atol, write_atol, update_norm_max)):
        raise ValueError("Finite nonnegative tolerances are required")
    old = [float(pb[0, 0])*float(v) for v in pa[0]]
    new = [float(nb[0, 0])*float(v) for v in na[0]]
    delta = [a-b for a, b in zip(new, old)]
    p = [math.fsum(delta[i]*float(k[i, j]) for i in range(d)) for j in range(k.shape[1])]
    errors = []
    for j in range(h.shape[1]):
        output = math.fsum([float(bias[0])] + [float(base[0, i])*float(h[i, j]) for i in range(d)] + [new[i]*float(h[i, j]) for i in range(d)])
        errors.append(output-float(y[0, j]))
    pe, we = max(map(abs, p), default=0.0), max(map(abs, errors), default=0.0)
    norm = math.hypot(*delta)
    if not all(math.isfinite(v) for v in delta+p+errors+[norm]):
        raise ValueError("Nonfinite independent-check intermediate")
    checks = {"original_protection": pe <= protection_atol, "original_write": we <= write_atol, "update_norm": norm <= update_norm_max}
    return {"accepted_stored_effective_row": all(checks.values()), "checks": checks,
            "protection_max_abs": pe, "write_max_abs": we, "delta_frobenius": norm,
            "runtime_forward_checked": False, "full_model_forward_checked": False}


def torch_port_check(base, parent_a, parent_b, new_a, new_b, bias, protection,
                     features, targets, protection_atol, write_atol, update_norm_max):
    """Three CPU row paths, each with three F.linear calls; no model is loaded.

    before_k, after_k and after_h contain nine calls in total if completed.
    This static call count is not evidence that the function has been run.
    The separate full model forward remains mandatory. Run this function only
    in an admitted environment containing torch, with frozen source data.
    """
    import torch
    from torch.nn import functional as functional

    raw = [np.asarray(v) for v in (base, parent_a, parent_b, new_a, new_b, bias, protection, features)]
    if any(v.dtype != np.float32 or not np.isfinite(v).all() for v in raw):
        raise ValueError("The row execution path requires finite stored float32 inputs")
    tensors = [torch.from_numpy(np.array(v, copy=True)) for v in raw]
    wb, pa, pb, na, nb, bias, k, h = tensors
    with torch.no_grad(), torch.autocast(device_type="cpu", enabled=False):
        before_k = functional.linear(k.T, wb, bias) + functional.linear(functional.linear(k.T, pa), pb)
        after_k = functional.linear(k.T, wb, bias) + functional.linear(functional.linear(k.T, na), nb)
        after_h = functional.linear(h.T, wb, bias) + functional.linear(functional.linear(h.T, na), nb)
        merged_delta = (wb + nb @ na).double() - (wb + pb @ pa).double()
        norm = float(torch.sqrt(torch.sum(merged_delta*merged_delta)))
    outputs = (before_k.numpy().T, after_k.numpy().T, after_h.numpy().T)
    if any(not np.isfinite(v).all() for v in outputs):
        raise ValueError("Actual factor execution produced nonfinite output")
    y = np.asarray(targets, dtype=np.float64)
    if y.shape != outputs[2].shape or not np.isfinite(y).all():
        raise ValueError("Targets are not finite or have incompatible shape")
    if any(not math.isfinite(t) or t < 0 for t in (protection_atol, write_atol, update_norm_max)):
        raise ValueError("Finite nonnegative tolerances are required")
    p = float(np.max(np.abs(outputs[1].astype(np.float64)-outputs[0]), initial=0.0))
    w = float(np.max(np.abs(outputs[2].astype(np.float64)-y), initial=0.0))
    return {"accepted_cpu_torch_row_path": p <= protection_atol and w <= write_atol and norm <= update_norm_max,
            "protection_max_abs": p, "write_max_abs": w, "torch_version": torch.__version__,
            "merged_weight_delta_frobenius_f64": norm, "declared_update_norm_max": update_norm_max,
            "norm_semantics": "merge each effective row in F32, cast separately to F64, subtract, square-sum-sqrt in F64",
            "device": "cpu", "dtype": "float32", "full_model_forward_checked": False,
            "scope": "three_row_paths_nine_F.linear_calls_if_completed"}, outputs


def check_sharded_solution(basis, coordinates, protection, features, residual,
                           weights, prior, regularization, gradient_atol,
                           protection_atol, update_norm_max):
    """Recompute raw objective/gradient without trusting submitted S/g."""
    b, z, k, h, r, w, p = [np.asarray(x, dtype=np.float64) for x in (basis, coordinates, protection, features, residual, weights, prior)]
    if b.ndim != 2 or h.ndim != 2 or k.ndim != 2:
        raise ValueError("Basis and observations must be matrices")
    d, q = b.shape
    n = h.shape[1]
    if h.shape[0] != d or k.shape[0] != d or z.shape != (q,) or p.shape != (q,) or r.shape != (1, n) or w.shape != (n,):
        raise ValueError("Original data dimensions disagree")
    if any(not np.isfinite(x).all() for x in (b, z, k, h, r, w, p)) or (w < 0).any():
        raise ValueError("Original data must be finite with nonnegative weights")
    if any(not math.isfinite(x) or x < 0 for x in (regularization, gradient_atol, protection_atol, update_norm_max)):
        raise ValueError("Invalid declared tolerances or regularization")
    delta = [math.fsum(float(b[i, j])*float(z[j]) for j in range(q)) for i in range(d)]
    prior_delta = [math.fsum(float(b[i, j])*float(p[j]) for j in range(q)) for i in range(d)]
    raw_errors = [math.fsum(delta[i]*float(h[i, a]) for i in range(d))-float(r[0, a]) for a in range(n)]
    leakage = [math.fsum(delta[i]*float(k[i, a]) for i in range(d)) for a in range(k.shape[1])]
    gradient = []
    for j in range(q):
        data_terms = [float(w[a])*raw_errors[a]*math.fsum(float(h[i, a])*float(b[i, j]) for i in range(d)) for a in range(n)]
        prior_terms = [regularization*float(b[i, j])*(delta[i]-prior_delta[i]) for i in range(d)]
        gradient.append(math.fsum(data_terms+prior_terms))
    gm, pm = max(map(abs, gradient), default=0.0), max(map(abs, leakage), default=0.0)
    norm = math.hypot(*delta)
    objective = 0.5*math.fsum([float(w[a])*raw_errors[a]**2 for a in range(n)] + [regularization*(delta[i]-prior_delta[i])**2 for i in range(d)])
    if not all(math.isfinite(v) for v in delta+prior_delta+raw_errors+leakage+gradient+[objective, norm]):
        raise ValueError("Nonfinite raw-observation intermediate")
    return {"accepted_raw_quadratic_checks": gm <= gradient_atol and pm <= protection_atol and norm <= update_norm_max,
            "original_gradient_max_abs": gm, "original_protection_max_abs": pm,
            "original_write_max_abs": max(map(abs, raw_errors), default=0.0),
            "original_objective": objective, "delta_frobenius": norm,
            "hard_write_claim": False, "deployment_accepted": False}


def fp32_row_error_bound(base, factor_a, factor_b, bias, features):
    """Conservative forward arithmetic bound, conditional on IEEE FP32 semantics.

    No overflow, reassociation with more operations than declared, TF32, flush
    to zero, or hidden low-precision arithmetic is covered by this bound.
    Gradual-underflow rounding is included. This does not bound feature errors.
    """
    wb, a, h = np.asarray(base, dtype=np.float64), np.asarray(factor_a, dtype=np.float64), np.asarray(features, dtype=np.float64)
    b, c = abs(float(np.asarray(factor_b)[0, 0])), abs(float(np.asarray(bias)[0]))
    d = h.shape[0]
    if wb.shape != (1, d) or a.shape != (1, d) or not all(np.isfinite(x).all() for x in (wb, a, h)) or not math.isfinite(b+c):
        raise ValueError("Invalid row-path inputs")
    unit, eta = 2.0**-24, 2.0**-150
    if (2*d+1)*unit >= 1:
        raise ValueError("Dimension exceeds the stated rounding bound")
    sb = np.abs(wb) @ np.abs(h) + c
    sa = np.abs(a) @ np.abs(h)
    kb, ka = 2*d+1, 2*d
    eb = (kb*unit*sb + kb*eta)/(1-kb*unit)
    et = (ka*unit*sa + ka*eta)/(1-ka*unit)
    ea = b*et + unit*b*(sa+et) + eta
    return eb + ea + unit*(sb+b*sa+eb+ea) + eta
