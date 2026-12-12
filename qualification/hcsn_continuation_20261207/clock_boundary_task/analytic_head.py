"""SVD raw-feature norm-constrained least squares; no hidden optimization."""
import numpy as np


def fit(features, target, cap):
    x, y = np.asarray(features, dtype=np.float64), np.asarray(target, dtype=np.float64)
    if x.ndim != 2 or y.shape != (len(x),) or cap <= 0 or not np.isfinite(x).all() or not np.isfinite(y).all():
        raise ValueError('finite design/labels and positive norm cap required')
    center, mean = x.mean(0), y.mean()
    xc, yc = x-center, y-mean
    u, singular, vh = np.linalg.svd(xc/np.sqrt(len(x)), full_matrices=False)
    rhs = u.T@(yc/np.sqrt(len(x)))
    threshold = max(xc.shape)*np.finfo(np.float64).eps*(singular[0] if singular.size else 0.)
    keep = singular > threshold
    factors = np.zeros_like(singular)
    factors[keep] = rhs[keep]/singular[keep]
    a = vh.T@factors
    multiplier = 0.
    if np.linalg.norm(a) > cap:
        def candidate(lam):
            return vh.T@(singular*rhs/(singular*singular+lam))
        lower, upper = 0., max(float(singular[0]**2), 1e-12)
        while np.linalg.norm(candidate(upper)) > cap:
            upper *= 2
        for _ in range(120):
            middle = .5*(lower+upper)
            if np.linalg.norm(candidate(middle)) > cap:
                lower = middle
            else:
                upper = middle
        multiplier, a = upper, candidate(upper)
    intercept = float(mean-a@center)
    residual = x@a+intercept-y
    stationarity = xc.T@residual/len(x)+multiplier*a
    return {'coefficients': a, 'intercept': intercept, 'cap': float(cap),
            'raw_norm': float(np.linalg.norm(a)), 'multiplier': multiplier,
            'stationarity_norm': float(np.linalg.norm(stationarity)),
            'residual_mean': float(residual.mean()), 'singular_values': singular,
            'training_mse': float(np.mean(residual**2))}
