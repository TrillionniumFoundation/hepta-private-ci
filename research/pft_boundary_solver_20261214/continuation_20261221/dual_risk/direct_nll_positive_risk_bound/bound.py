"""Two retained convex cuts and one scalar risk multiplier; no candidate fitting."""
import math
import numpy as np
from scipy.linalg import cho_factor, cho_solve
from scipy.special import logsumexp


def matrix(value, name):
    x = np.asarray(value)
    if x.ndim != 2 or x.dtype.kind not in "fiu" or not np.isfinite(x).all():
        raise ValueError(name+": finite real matrix required")
    return x.astype(np.float64, copy=True)


def cuts(data, update):
    """Stored full-vocabulary bucket: teacher SUM and exposed64 MEAN."""
    u, writable = matrix(update, "update"), data["writable"]
    if (u.shape != (128, 28) or writable.shape != (28,) or writable.dtype.kind not in "iu"
            or len(set(map(int, writable))) != 28):
        raise ValueError("fixed 128x28 update and unique writable IDs required")
    positions = {int(token): index for index, token in enumerate(writable)}
    values, gradients, errors = {}, {}, {}
    for prefix, count in (("teacher", 33), ("fresh64", 64)):
        h = matrix(data[prefix+"_hidden"], prefix+" hidden")
        z = matrix(data[prefix+"_selected_logits"], prefix+" selected logits")
        frozen = np.asarray(data[prefix+"_frozen_logmass"])
        parent_lse = np.asarray(data[prefix+"_log_partition"])
        labels = data[prefix+"_labels"]
        if (h.shape != (count, 128) or z.shape != (count, 28)
                or frozen.shape != (count,) or parent_lse.shape != (count,)
                or labels.shape != (count,) or labels.dtype.kind not in "iu"
                or frozen.dtype.kind not in "fiu" or parent_lse.dtype.kind not in "fiu"
                or not np.isfinite(frozen).all() or not np.isfinite(parent_lse).all()):
            raise ValueError("fixed stored panel geometry differs: "+prefix)
        frozen, parent_lse = frozen.astype(float), parent_lse.astype(float)
        delta = h@u
        current = np.column_stack((z+delta, frozen))
        partition = logsumexp(current, axis=1)
        gradient_rows = np.exp(current[:, :28]-partition[:, None])
        shift = np.zeros(count)
        for i, label in enumerate(labels):
            if int(label) in positions:
                j = positions[int(label)]
                gradient_rows[i, j] -= 1.
                shift[i] = delta[i, j]
            elif prefix == "teacher":
                raise ValueError("teacher target must be writable")
        if prefix == "teacher":
            target = np.array([positions[int(label)] for label in labels])
            relative = current-current[np.arange(count), target, None]
            values[prefix] = float(np.sum(logsumexp(relative, axis=1)))
            gradients[prefix] = h.T@gradient_rows
        else:
            values[prefix] = float(np.mean(partition-parent_lse-shift))
            gradients[prefix] = h.T@gradient_rows/count
        errors[prefix] = float(np.max(np.abs(logsumexp(np.column_stack((z, frozen)), axis=1)-parent_lse)))
    if not np.isfinite(list(values.values())).all() or any(not np.isfinite(g).all() for g in gradients.values()):
        raise FloatingPointError("nonfinite retained-cut evaluation")
    return values, gradients, errors


def geometry_bound(protection, risk_rows, linear, budget=2.5e-5, tau=1e-5,
                   max_doublings=80, max_bisections=160):
    """Common dual part excluding beta; eta is the only searched quantity."""
    p, r, g = matrix(protection, "protection"), matrix(risk_rows, "risk rows"), matrix(linear, "linear")
    d, q = g.shape
    if (not d or not q or p.shape[1] != d or r.shape[1] != d or len(r) != 96
            or len(p) > d or not math.isfinite(budget) or budget <= 0
            or not math.isfinite(tau) or tau < 0):
        raise ValueError("compatible protection/96 risk rows and positive budget required")
    if len(p):
        _, ps, vh = np.linalg.svd(p, full_matrices=True)
        cutoff = 64*np.finfo(float).eps*max(p.shape)*ps[0]
        if ps[-1] <= cutoff:
            raise ValueError("protection rank is dependent or numerically unresolved")
        v = vh[len(p):].T
    else:
        ps, cutoff, v = np.empty(0), 0., np.eye(d)
    projected = v.T@g
    if v.shape[1]:
        _, singular, right = np.linalg.svd((r@v)/math.sqrt(96), full_matrices=True)
        s2 = np.zeros(v.shape[1]); s2[:len(singular)] = singular**2
        weights = np.sum((right@projected)**2, axis=1)
    else:
        singular, s2, weights = np.empty(0), np.empty(0), np.empty(0)
    trace = []
    def evaluate(eta):
        denominator = 1.+eta*s2
        risk = .5*float(np.sum(weights*s2/denominator**2))
        value = -eta*budget-.5*float(np.sum(weights/denominator))
        if not np.isfinite([risk, value]).all():
            raise FloatingPointError("nonfinite scalar dual arithmetic")
        trace.append(dict(eta=float(eta), common_dual=value, surrogate_risk=risk, derivative=risk-budget))
        return risk
    initial = evaluate(0.)
    converged, status = initial <= budget, "inactive_risk"
    if not converged:
        low, high = 0., 1.
        for _ in range(max_doublings+1):
            risk = evaluate(high)
            if risk <= budget:
                break
            low, high = high, 2.*high
        else:
            status = "bounded_bracket_not_found_retained_best_value"
        if risk <= budget:
            status = "bounded_bisection_limit_retained_best_value"
            for _ in range(max_bisections):
                middle = low+(high-low)/2
                risk = evaluate(middle)
                if abs(risk-budget) <= 1e-11*budget or high-low <= 1e-12*max(1., middle):
                    converged, status = True, "scalar_root_converged"
                    break
                if risk > budget:
                    low = middle
                else:
                    high = middle
    selected = trace[-1] if converged else max(trace, key=lambda item: item["common_dual"])
    eta = selected["eta"]
    metric = np.eye(d)+eta*(r.T@r)/96
    factor = cho_factor(metric, lower=True, check_finite=True)
    inv_g = cho_solve(factor, g)
    if len(p):
        inv_pt = cho_solve(factor, p.T)
        gram = p@inv_pt
        xi = -cho_solve(cho_factor((gram+gram.T)/2, lower=True), p@inv_g)
        gram_residual = float(np.linalg.norm(gram@xi+p@inv_g))
    else:
        xi, gram_residual = np.empty((0, q)), 0.
    linear_with_protection = g+p.T@xi
    x = cho_solve(factor, linear_with_protection)
    residual = x+eta*(r.T@(r@x))/96-linear_with_protection
    inner = float(np.sum(linear_with_protection*x))
    formula = -eta*budget-.5*inner
    surrogate_value = .5*float(np.sum(x*x))+.5*eta*float(np.sum((r@x)**2))/96-inner
    corrected = -eta*budget+surrogate_value-.5*float(np.sum(residual*residual))
    xi_l1 = float(np.sum(np.abs(xi)))
    relative = float(np.linalg.norm(residual)/max(1., np.linalg.norm(linear_with_protection)))
    difference = abs(formula-selected["common_dual"])
    finite = bool(np.isfinite([formula, corrected, xi_l1, relative, difference]).all())
    accepted = bool(finite and relative <= 1e-8 and difference <= 1e-8*max(1., abs(formula))
                    and gram_residual <= 1e-8*max(1., np.linalg.norm(linear_with_protection)))
    return dict(numerical_integrity_accepted=accepted, ordinary_F64_diagnostic=True,
        strict_interval_bound=False, scalar_search_status=status, scalar_search_converged=converged,
        risk_multiplier=eta, risk_budget=budget, protection_tolerance=tau,
        common_dual_formula=formula, common_dual_residual_corrected=corrected,
        common_dual_spectral=selected["common_dual"], original_spectral_difference=difference,
        relaxed_protection_penalty=tau*xi_l1, equality_multiplier_l1=xi_l1,
        original_stationarity_norm=float(np.linalg.norm(residual)), original_relative_residual=relative,
        original_equality_gram_residual=gram_residual,
        surrogate_protection_max=float(np.max(np.abs(p@x), initial=0.)),
        selected_surrogate_risk=float(np.sum((r@x)**2)/192),
        selected_spectral_risk=selected["surrogate_risk"], selected_scalar_derivative=selected["derivative"],
        protection_rank_cutoff=cutoff, protection_singular_values=ps.tolist(),
        risk_singular_values_in_kerP=singular.tolist(), scalar_trace=trace,
        maximum_bracket_doublings=max_doublings, maximum_bisections=max_bisections,
        protection_free_width=v.shape[1], risk_null_gradient_square=float(np.sum(weights[s2==0.])),
        candidate_fits=0, model_calls=0), {"protection_multiplier": xi,
        "quadratic_surrogate_argmin_not_candidate": -x, "combined_cut_gradient": g}
