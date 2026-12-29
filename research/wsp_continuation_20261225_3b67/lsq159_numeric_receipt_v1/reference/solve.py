"""Same-matrix ball LS: spectral direct solver and fixed 4096-step Adam."""
from fractions import Fraction as F
from common import require, bounded, exact_norm2

def exact_spd_certificate(np, G, lower):
    """No pivoting/tolerance: exact LDL of each F64-word block minus m I."""
    m = F(lower)
    require(G.shape == (3,53,53) and m > 0, "SPD_CERT_DOMAIN")
    factors, pivots = [], []
    for block in G:
        M = [[F(float(v)) for v in row] for row in block]
        require(all(M[i][j] == M[j][i] for i in range(53) for j in range(53)),
                "EXACT_GRAM_SYMMETRY")
        L = [[F() for _ in range(53)] for _ in range(53)]
        D = []
        for i in range(53):
            pivot = bounded(M[i][i]-m-sum((L[i][k]**2*D[k] for k in range(i)), F()))
            require(pivot > 0, "EXACT_POSITIVE_LDL_PIVOT")
            D.append(pivot)
            L[i][i] = F(1)
            for j in range(i+1,53):
                L[j][i] = bounded((M[j][i]-sum(
                    (L[j][k]*L[i][k]*D[k] for k in range(i)), F()))/pivot)
        factors.append({"L_strict_lower": [[str(v) for v in row[:i]] for i,row in enumerate(L)],
                        "D": list(map(str,D))})
        pivots.append(min(D))
    return {"schema": "hepta.f64-quadratic.exact-spd-certificate.v1",
            "lower_eigenvalue_bound": str(m), "blocks": factors,
            "minimum_pivot_by_block": list(map(str,pivots)),
            "arithmetic": "exact rational values of stored IEEE binary64 words",
            "claimed_matrix": "G minus lower_eigenvalue_bound times identity"}

def exact_objective(np, G, b, c, d):
    value = F(c)
    for a in range(3):
        row = [F(float(x)) for x in d[a]]
        for i in range(53):
            value -= 2*F(float(b[a,i]))*row[i]
            value += row[i]*sum((F(float(G[a,i,j]))*row[j] for j in range(53)), F())
    return bounded(value)

def solution_certificate(np, G, b, c, d, radius, lower, lam):
    radius, lower, lam = F(radius), F(lower), F(lam)
    norm2 = exact_norm2(np, d)
    require(norm2 <= radius**2 and lower > 0 and lam >= 0, "EXACT_BALL_AND_MULTIPLIER")
    residual2 = F()
    for a in range(3):
        row = [F(float(v)) for v in d[a]]
        for i in range(53):
            r = bounded(sum((F(float(G[a,i,j]))*row[j] for j in range(53)), F())
                        + lam*row[i] - F(float(b[a,i])))
            residual2 = bounded(residual2 + r*r)
    gap = bounded(lam*(radius**2-norm2) + residual2/(lower+lam))
    return {
        "radius": str(radius), "actual_norm_squared": str(norm2),
        "exact_feasible": True, "common_lambda": str(lam),
        "matrix_lower_bound": str(lower), "exact_residual_squared": str(residual2),
        "objective_on_f64_compiled_matrix": str(exact_objective(np,G,b,c,d)),
        "certified_suboptimality_upper": str(gap),
        "bound_scope": "full declared 159-coordinate ball for the sealed compiled quadratic only",
        "no_end_to_end_quality_claim": True,
    }

def direct(np, G, b, radius, reservation):
    work_radius = float(F(radius)*F(reservation))
    spectra = [np.linalg.eigh(G[a]) for a in range(3)]
    require(all(np.isfinite(v).all() and np.isfinite(Q).all() and np.min(v) > 0
                for v,Q in spectra), "POSITIVE_NUMERIC_SPECTRA")
    projected = [Q.T @ b[a] for a,(v,Q) in enumerate(spectra)]
    evaluations = 0
    def point(lam):
        nonlocal evaluations
        evaluations += 1
        d = np.stack([Q @ (z/(v+lam)) for (v,Q),z in zip(spectra,projected,strict=True)])
        require(np.isfinite(d).all(), "FINITE_SPECTRAL_POINT")
        return np.asarray(d,dtype="<f8")
    def norm(d):
        return float(np.sqrt(np.sum(d*d)))
    d0 = point(0.)
    doublings = bisections = 0
    if norm(d0) <= work_radius:
        result, lam = d0, 0.
    else:
        lo, hi = 0., 1.
        hi_point = point(hi)
        while norm(hi_point) > work_radius and doublings < 64:
            hi *= 2.
            doublings += 1
            hi_point = point(hi)
        require(norm(hi_point) <= work_radius, "SPECTRAL_FIXED_BRACKET_CAP")
        for _ in range(96):
            mid = (lo+hi)*.5
            trial = point(mid)
            if norm(trial) <= work_radius:
                hi, hi_point = mid, trial
            else:
                lo = mid
            bisections += 1
        result, lam = hi_point, hi
    require(exact_norm2(np,result) <= F(radius)**2, "DIRECT_EXACT_RADIUS")
    return result, F(float(lam)), {
        "eigensolves_53x53": 3, "lambda_doublings": doublings,
        "lambda_bisections": bisections, "spectral_points": evaluations,
        "optimization_gradient_updates": 0, "model_backward_calls": 0,
        "method": "three eigendecompositions with one common ball multiplier",
        "no_eigenvalue_clamping": True,
    }

def adam(np, G, b, radius, reservation):
    """One predeclared run; minimum compiled-loss iterate, earliest tie."""
    d = np.zeros((3,53),dtype="<f8")
    first, second = np.zeros_like(d), np.zeros_like(d)
    work_radius = float(F(radius)*F(reservation))
    best = d.copy()
    best_score, best_step = 0., 0
    history = []
    for step in range(1,4097):
        grad = np.stack([2*(G[a] @ d[a]-b[a]) for a in range(3)])
        require(np.isfinite(grad).all(), "ADAM_FINITE_GRADIENT")
        first = .9*first + .1*grad
        second = .999*second + .001*grad*grad
        d -= .01*(first/(1-.9**step))/(np.sqrt(second/(1-.999**step))+1e-8)
        norm = float(np.sqrt(np.sum(d*d)))
        if norm > work_radius:
            d *= work_radius/norm
        require(np.isfinite(d).all(), "ADAM_FINITE_ITERATE")
        score = float(sum(float(d[a] @ (G[a] @ d[a])-2*(b[a] @ d[a])) for a in range(3)))
        require(np.isfinite(score), "ADAM_FINITE_OBJECTIVE")
        if score < best_score:
            best, best_score, best_step = d.copy(), score, step
        history.append((step,score,float(np.sqrt(np.sum(d*d)))))
    best = np.asarray(best,dtype="<f8")
    require(exact_norm2(np,best) <= F(radius)**2, "ADAM_EXACT_RADIUS")
    return best, F(), np.asarray(history,dtype="<f8"), {
        "optimization_gradient_updates": 4096, "model_backward_calls": 0,
        "compiled_objective_evaluations": 4097, "selected_step": best_step,
        "selection": "minimum compiled quadratic F64 objective; earliest strict improvement from zero",
        "method": "same-coordinate first-order optimization on identical Gram/RHS",
        "beta1": ".9", "beta2": ".999", "epsilon": "1e-8", "learning_rate": ".01",
    }
