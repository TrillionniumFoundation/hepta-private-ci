"""Joint frozen-reset law gradients. Bounds cover real-series tails, not F64."""
from __future__ import annotations
import math
import numpy as np
from frozen_count_law_vjp import count_ce_vjp
from renewal_risk import count_ce, log_hit_survival, _logdiff

PARAMETERS = ("voltage", "drift", "sigma", "barrier", "time",
              "count_reward", "terminal_coefficient", "eta")


def _moment_tail_logs(k, v, mu, sigma, b, t, ell):
    """Bounds for sum_{n>k} n^j p_n exp(ell*n), j=0,1,2."""
    n0, variance = k+1, sigma*sigma*t
    distance = n0*b-v-max(mu, 0.)*t
    if distance <= 0:
        return None
    logrho = ell-(b*distance+.5*b*b)/variance
    if logrho >= 0:
        return None
    if not math.isfinite(logrho):
        raise ArithmeticError("tail ratio range")
    rho, den = math.exp(logrho), -math.expm1(logrho)
    s0, s1, s2 = 1/den, rho/den**2, rho*(1+rho)/den**3
    poly = (s0, n0*s0+s1, n0*n0*s0+2*n0*s1+s2)
    lead = math.log(2.)+ell*n0-distance*distance/(2*variance)
    result = [lead+math.log(x) for x in poly]
    if not all(math.isfinite(x) for x in result):
        raise ArithmeticError("tail logarithm range")
    return result


def _h(x):
    """(exp(x)*(x-1)+1)/x^2; continuous value 1/2 at zero."""
    if abs(x) <= .25:
        term, result = .5, .5
        for j in range(1, 32):
            term *= x*(j+1)/(j*(j+2))
            result += term
        return result
    return (1+(x-1)*math.exp(x))/(x*x)


def _k(a):
    """((1+a)log(1+a)-a)/a^2 on abs(a)<=1/4."""
    if abs(a) > .25:
        raise ValueError("centered entropy outside declared domain")
    power, result = 1., 0.
    for j in range(32):
        result += power/((j+1)*(j+2))
        power *= -a
    return result


def _exp(x):
    if x > math.log(np.finfo(float).max):
        raise ArithmeticError("normalized moment outside F64")
    return math.exp(x)


def count_reward_eta_vjp(v, mu, sigma, barrier, time, reward, eta, *,
                         tolerance=1e-11, value_tolerance=1e-13,
                         max_terms=100000, _value_result=None):
    """Physical law fixed. Reward=0 does NOT imply reward derivative=0."""
    values = tuple(map(float, (v, mu, sigma, barrier, time, reward, eta)))
    if not all(math.isfinite(x) for x in values):
        raise ValueError("finite inputs required")
    v, mu, sigma, barrier, time, reward, eta = values
    if barrier <= 0 or v >= barrier or sigma <= 0 or time <= 0 or eta < 0:
        raise ValueError("require b>0, v<b, sigma>0, time>0, eta>=0")
    if (not 0 < tolerance < 1e-2 or not 0 < value_tolerance < 1e-2
            or type(max_terms) is not int or max_terms < 1):
        raise ValueError("invalid truncation contract")
    value = (_value_result if _value_result is not None else count_ce(
        v, mu, sigma, barrier, time, reward, eta,
        tolerance=value_tolerance, max_terms=max_terms))
    ell = -eta*reward
    if not math.isfinite(ell) or (eta > 0 and reward != 0 and ell == 0):
        raise ArithmeticError("risk product outside F64")
    gap = max(float(value["truncation_gap_bound"]), value["upper"]-value["lower"])
    ce, norm = value["estimate"], eta*value["estimate"]
    norm_error = math.expm1(eta*gap)
    previous = log_hit_survival(barrier-v, mu, sigma, time)
    logs = [previous[1]]
    for n in range(1, max_terms+1):
        following = log_hit_survival((n+1)*barrier-v, mu, sigma, time)
        lp = (_logdiff(previous[0], following[0]) if previous[0] <= -math.log(2.)
              else _logdiff(following[1], previous[1]))
        logs.append(lp)
        previous = following
        weighted = _moment_tail_logs(n, v, mu, sigma, barrier, time, ell)
        positive = _moment_tail_logs(n, v, mu, sigma, barrier, time, max(ell, 0.))
        if weighted is None or positive is None:
            continue
        m1 = math.fsum(j*_exp(p+ell*j+norm) for j,p in enumerate(logs) if j)
        m2 = math.fsum(j*j*_exp(p+ell*j+norm) for j,p in enumerate(logs) if j)
        e1 = _exp(weighted[1]+eta*value["upper"])+abs(m1)*norm_error
        e2 = _exp(weighted[2]+eta*value["upper"])+abs(m2)*norm_error
        variance = m2-m1*m1
        variance_bound = e2+e1*(2*abs(m1)+e1)
        centered = None
        if eta == 0 or reward == 0:
            ge = -.5*reward*reward*variance
            be = .5*reward*reward*variance_bound
            method = "zero_risk_variance" if eta == 0 else "zero_reward"
        elif abs(ell) <= 1e-4:
            ds, ts = [], []
            for j,p in enumerate(logs):
                if not j:
                    continue
                x, probability = ell*j, math.exp(p)
                exprel = math.expm1(x)/x if x else 1.
                ds.append(-reward*j*probability*exprel)
                ts.append(reward*reward*j*j*probability*_h(x))
            d, tt = math.fsum(ds), math.fsum(ts)
            a = eta*d
            ed = abs(reward)*_exp(positive[1])
            et = .5*reward*reward*_exp(positive[2])
            if abs(a)+eta*ed > .25:
                ge, be = (reward*m1-ce)/eta, (abs(reward)*e1+gap)/eta
                method = "tilted_mean_minus_ce"
            else:
                numerator = tt-d*d*_k(a)
                denominator, lower = 1+a, 1+a-eta*ed
                ge = -numerator/denominator
                dmax = abs(d)+ed
                eg = ed*(2*dmax*(2/3)+eta*dmax*dmax*(8/27))
                be = (et+eg+abs(ge)*eta*ed)/lower
                method = "centered_entropy"
                centered = dict(D=d, A=a, T_over_eta_squared=tt,
                                numerator_over_eta_squared=numerator,
                                D_tail=ed, T_scaled_tail=et, lower_denominator=lower)
        else:
            ge, be = (reward*m1-ce)/eta, (abs(reward)*e1+gap)/eta
            method = "tilted_mean_minus_ce"
        if not all(math.isfinite(x) for x in (m1,m2,variance,e1,e2,variance_bound,ge,be)):
            raise ArithmeticError("moment/entropy derivative outside F64")
        if max(e1,e2,be) <= tolerance:
            return dict(parameters=("reward","eta"), gradient=[m1,ge],
                        abs_truncation_bound=[e1,be], tilted_count_mean=m1,
                        tilted_count_second_moment=m2, tilted_count_variance=variance,
                        variance_truncation_bound=variance_bound,
                        second_moment_truncation_bound=e2,
                        method=method, terms=n, centered=centered,
                        log_weighted_moment_tail_bounds=weighted,
                        log_positive_moment_tail_bounds=positive,
                        value_result=value, floating_point_enclosure=False,
                        derivative_kind="conditional_probability_law")
    raise RuntimeError("declared payoff derivative term limit exhausted")


def joint_ce_vjp(v, mu, sigma, barrier, time, count_reward,
                 terminal_coefficient, eta, *, tolerance=1e-11,
                 value_tolerance=1e-13, max_terms=100000):
    """Eight independent coordinates, including r and q (not r=qb constraint)."""
    values = tuple(map(float, (v,mu,sigma,barrier,time,count_reward,
                               terminal_coefficient,eta)))
    if not all(math.isfinite(x) for x in values):
        raise ValueError("finite joint inputs required")
    v,mu,sigma,b,t,r,q,eta = values
    a, m = r-q*b, mu-eta*q*sigma*sigma
    shift = q*(v+mu*t)-.5*eta*q*q*sigma*sigma*t
    if not all(math.isfinite(x) for x in (a,m,shift)):
        raise ArithmeticError("joint transform outside F64")
    physical = count_ce_vjp(v,m,sigma,b,t,a,eta,tolerance=tolerance,
        value_tolerance=value_tolerance,max_terms=max_terms)
    payoff = count_reward_eta_vjp(v,m,sigma,b,t,a,eta,tolerance=tolerance,
        value_tolerance=value_tolerance,max_terms=max_terms,
        _value_result=physical["value_result"])
    cv,cm,cs,cb,ct = physical["gradient"]
    cr,ce = payoff["gradient"]
    bv,bm,bs,bb,bt = physical["abs_truncation_bound"]
    br,be = payoff["abs_truncation_bound"]
    gradient = [q+cv, q*t+cm,
                -eta*q*q*sigma*t+cs-2*eta*q*sigma*cm,
                cb-q*cr, q*mu-.5*eta*q*q*sigma*sigma+ct, cr,
                v+mu*t-eta*q*sigma*sigma*t-eta*sigma*sigma*cm-b*cr,
                -.5*q*q*sigma*sigma*t-q*sigma*sigma*cm+ce]
    bounds = [bv,bm,bs+abs(2*eta*q*sigma)*bm,bb+abs(q)*br,bt,br,
              abs(eta*sigma*sigma)*bm+abs(b)*br,abs(q*sigma*sigma)*bm+be]
    if not all(math.isfinite(x) for x in gradient+bounds):
        raise ArithmeticError("joint gradient outside F64")
    value = physical["value_result"]
    return dict(parameters=PARAMETERS,gradient=gradient,abs_truncation_bound=bounds,
                value=shift+value["estimate"],lower=shift+value["lower"],
                upper=shift+value["upper"],
                value_truncation_gap=value["truncation_gap_bound"],
                transformed_drift=m,transformed_count_reward=a,gaussian_shift=shift,
                count_physical=physical,count_payoff=payoff,
                floating_point_enclosure=False,
                derivative_kind="joint_conditional_probability_law",
                count_voltage_independence_assumed=False,
                sampled_count_pathwise_derivative=False)
