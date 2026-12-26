"""Exact scalar algebra over saved distributions; no graph or optimizer."""
from fractions import Fraction as F

TAIL = F(1, 20)
ETA = F(1)
GAMMA = F(1, 4)
COST = F(1, 100)


def need(ok, code):
    if not ok:
        raise ValueError(code)


def distribution(value):
    need(type(value) is dict and 1 <= len(value) <= 4, 'PMF_SHAPE')
    need(all(type(r) is F and type(p) is F and -4 <= r <= 1 and p > 0
             for r, p in value.items()), 'PMF_VALUES')
    need(sum(value.values(), F()) == 1, 'PMF_MASS')


def statistics(pmf, calls):
    distribution(pmf)
    need(type(calls) is F and 1 <= calls <= 7, 'CALLS')
    mean = sum((r*p for r, p in pmf.items()), F())
    hinge = sum((max(F(), -r-ETA)*p for r, p in pmf.items()), F())
    left, loss = TAIL, F()
    for r, p in sorted(pmf.items()):
        take = min(left, p)
        loss -= r*take
        left -= take
        if not left:
            break
    need(not left, 'TAIL_MASS')
    risk = loss/TAIL
    net = mean-COST*calls
    return {'mean': mean, 'calls': calls, 'hinge': hinge, 'net': net,
            'risk': risk, 'J': net-GAMMA*risk,
            'F_eta1': net-5*hinge-GAMMA*ETA}


def tail_threshold(pmf, eta):
    distribution(pmf)
    need(type(eta) is F, 'ETA_TYPE')
    strict = sum((p for r, p in pmf.items() if -r > eta), F())
    weak = sum((p for r, p in pmf.items() if -r >= eta), F())
    return {'strict_mass': strict, 'weak_mass': weak,
            'valid': strict <= TAIL <= weak}


def mixture(safe, glob, q):
    need(type(q) is F and 0 <= q <= 1, 'MIXTURE_PARAMETER')
    p0, n0 = safe
    p1, n1 = glob
    distribution(p0)
    distribution(p1)
    out = {r: (1-q)*p0.get(r, F())+q*p1.get(r, F()) for r in p0.keys() | p1.keys()}
    out = {r: p for r, p in out.items() if p}
    return out, (1-q)*n0+q*n1


def touching_ratio(safe, glob, risk_cap):
    need(safe['hinge'] == 0 and glob['hinge'] > 0, 'PREDECLARED_HINGE_DOMAIN')
    q = (risk_cap-ETA)*TAIL/glob['hinge']
    need(0 <= q <= 1, 'PREDECLARED_RATIO_OUTSIDE_DOMAIN')
    return q


def secant(safe, glob):
    dh = glob['hinge']-safe['hinge']
    need(dh > 0, 'NONPOSITIVE_HINGE_DIFFERENCE')
    total = (glob['net']-safe['net'])/dh
    common = safe['net']-total*safe['hinge']
    need(common == glob['net']-total*glob['hinge'], 'SECANT_IDENTITY')
    return {'total_hinge_penalty': total, 'extra_budget_dual': total-5,
            'common_old_policy_value': common,
            'extra_budget_dual_nonnegative': total >= 5}


def gate(candidate, parent):
    return {'mean': candidate['mean'] >= parent['mean'],
            'risk': candidate['risk'] <= parent['risk'],
            'calls': candidate['calls'] <= parent['calls'],
            'strict_J': candidate['J'] > parent['J']}


def crossing(at_zero, at_one):
    need(type(at_zero) is F and type(at_one) is F, 'CROSSING_TYPE')
    slope = at_one-at_zero
    if not slope:
        return {'zero': None, 'slope': slope, 'sign_at_zero': (at_zero > 0)-(at_zero < 0)}
    zero = -at_zero/slope
    return {'zero': zero if 0 <= zero <= 1 else None, 'slope': slope,
            'sign_at_zero': (at_zero > 0)-(at_zero < 0),
            'sign_at_one': (at_one > 0)-(at_one < 0)}
