"""Ordinary F64 solver for a frozen-table global CE / KL policy subproblem.

No learned model or generation pipeline is imported. Inputs are normalized
here; saved raw log-policy words are never assumed to sum to one exactly.
"""
import math


def normalize(values):
    if not values or any(not math.isfinite(x) or x < 0 for x in values):
        raise ValueError('Finite nonnegative mass')
    total = math.fsum(values)
    if total <= 0: raise ValueError('Positive mass')
    return [x/total for x in values]


def solve(q, reference, weights, fees, eta, budget):
    if not math.isfinite(eta) or eta <= 0 or not math.isfinite(budget) or budget < 0:
        raise ValueError('Finite positive risk and nonnegative KL budget')
    if not q or not len(q) == len(reference) == len(weights) == len(fees):
        raise ValueError('Matching nonempty context rows')
    mu = normalize(weights); p0 = [normalize(p) for p in reference]
    if any(w <= 0 for w in mu) or any(not math.isfinite(c) for c in fees):
        raise ValueError('Positive context weights and finite fees')
    for row, p in zip(q, p0):
        if not row or len(row) != len(p) or any(not math.isfinite(x) for x in row):
            raise ValueError('Finite matching action table')
        if any(x <= 0 for x in p):
            raise ValueError('This explicit implementation requires positive reference support')
    a = [[math.exp(-eta*(x-c)) for x in row] for row, c in zip(q, fees)]
    if any(not math.isfinite(x) or x <= 0 for row in a for x in row):
        raise ValueError('Finite positive represented exponential losses')
    minima = [min(row) for row in a]
    best = [[i for i, v in enumerate(row) if v == min(row)] for row in a]
    masses = [math.fsum(p[i] for i in ix) for p, ix in zip(p0, best)]
    critical = -math.fsum(w*math.log(m) for w, m in zip(mu, masses))
    evaluations = 0
    def evaluate(t):
        nonlocal evaluations
        evaluations += 1; rows, logzs, kls = [], [], []
        for aa, pp, minimum in zip(a, p0, minima):
            terms = [math.log(p)-t*(v-minimum) for v, p in zip(aa, pp)]
            maximum = max(terms)
            logz_shift = maximum+math.log(math.fsum(math.exp(v-maximum) for v in terms))
            row = normalize([math.exp(v-logz_shift) for v in terms])
            rows.append(row); logzs.append(logz_shift-t*minimum)
            kls.append(math.fsum(p*(math.log(p)-math.log(old)) for p, old in zip(row, pp) if p))
        kl = math.fsum(w*k for w, k in zip(mu, kls))
        return rows, logzs, kl
    t = None; logzs = None; bracket = None
    if budget == 0 or critical == 0:
        p = p0; kl = 0.0; status = 'reference'
    elif budget >= critical:
        p = [[old/m if i in ix else 0.0 for i, old in enumerate(pp)]
             for pp, m, ix in zip(p0, masses, best)]
        kl = critical; status = 'unconstrained_best_support'
    else:
        lo, hi = 0.0, 1.0
        for _ in range(80):
            if evaluate(hi)[2] >= budget: break
            hi *= 2
        else: raise ArithmeticError('KL root could not be bracketed')
        for _ in range(80):
            mid = (lo+hi)/2
            if evaluate(mid)[2] <= budget: lo = mid
            else: hi = mid
        t = lo; bracket = [lo, hi]; p, logzs, kl = evaluate(t)
        status = 'active_global_KL_boundary'
    loss = math.fsum(w*math.fsum(pi*ai for pi, ai in zip(row, aa)) for w, row, aa in zip(mu, p, a))
    loss0 = math.fsum(w*math.fsum(pi*ai for pi, ai in zip(row, aa)) for w, row, aa in zip(mu, p0, a))
    objective, initial = -math.log(loss)/eta, -math.log(loss0)/eta
    dual = None if t is None else -budget/t-math.fsum(w*z for w, z in zip(mu, logzs))/t
    stationarity = None
    if t is not None:
        residuals = []
        for row, old, aa in zip(p, p0, a):
            vals = [av+(math.log(pv)-math.log(ov)+1)/t for pv, ov, av in zip(row, old, aa) if pv]
            residuals.append(max(vals)-min(vals))
        stationarity = max(residuals)
    return {'status': status, 'probabilities': p, 'reference_normalized': p0,
        'context_weights_normalized': mu, 'eta': eta, 'KL_budget': budget,
        'actual_KL': kl, 'critical_KL': critical, 'inverse_multiplier': t,
        'inverse_multiplier_bracket': bracket, 'exponential_losses': a,
        'objective': objective, 'reference_objective': initial, 'gain': objective-initial,
        'primal_loss': loss, 'dual_loss_bound': dual,
        'primal_dual_gap': None if dual is None else loss-dual,
        'max_stationarity_residual': stationarity, 'scalar_evaluations': evaluations,
        'floating_point_interval_guarantee': False, 'new_model_or_target_calls': 0}
