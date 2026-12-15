"""Fixed-support frozen reset law for downstream score gradients.

NumPy/F64 reference, not native HIA or GPU code. Coordinates are
(voltage, drift, sigma, barrier, time), holding count and positive GAP fixed.
"""
from __future__ import annotations
import math
import numpy as np

PARAMETERS = ("voltage", "drift", "sigma", "barrier", "time")


def _geometry(v, mu, sigma, barrier, time):
    arrays = np.broadcast_arrays(*[np.asarray(x, dtype=np.float64)
        for x in (v, mu, sigma, barrier, time)])
    v, mu, sigma, barrier, time = arrays
    if not all(np.all(np.isfinite(x)) for x in arrays):
        raise ValueError("finite physical parameters required")
    if np.any((barrier <= 0) | (v >= barrier) | (sigma <= 0) | (time <= 0)):
        raise ValueError("require barrier>0, v<barrier, sigma>0, time>0")
    variance = sigma*sigma*time
    if not np.all(np.isfinite(variance)) or np.any(variance <= 0):
        raise ArithmeticError("variance outside F64 range")
    return v, mu, sigma, barrier, time, variance


def gap_log_density_score(count, gap, v, mu, sigma, barrier, time, *, diagnostics=False):
    """Broadcast log p(N,U) and score, U=barrier-V>0, last score axis=5.

    With diagnostics=True, fixed_voltage_barrier_score has infinite second moment.
    Downstream use must include V=barrier-U in the payoff derivative instead.
    The measure-zero kink n>0, gap=barrier is rejected for derivatives.
    """
    if type(diagnostics) is not bool:
        raise TypeError("diagnostics must be boolean")
    raw_count = np.asarray(count)
    if raw_count.dtype.kind not in "iu" or np.any(raw_count > 2**52) or np.any(raw_count < 0):
        raise ValueError("nonnegative integer counts <=2**52 required")
    geometry = _geometry(v, mu, sigma, barrier, time)
    n,u,v,mu,sigma,b,t,variance = np.broadcast_arrays(
        raw_count.astype(np.float64), np.asarray(gap,dtype=np.float64), *geometry)
    if not np.all(np.isfinite(u)) or np.any(u <= 0):
        raise ValueError("finite positive gaps required")
    if np.any((n > 0) & (u == b)):
        raise ValueError("barrier derivative undefined at n>0, gap=barrier")
    d = (n+1)*b-v
    z = d-u-mu*t
    zv, z2v = z/variance, z*z/variance
    negative = (n > 0) & (u > b)
    d0, w = n*b-v, u-b
    c = np.where(negative, 2*d0*w/variance, 0.)
    k = np.where(negative, 2*b*(u+d0)/variance, 2*d*u/variance)
    if not np.all(np.isfinite(k)) or np.any(k <= 0):
        raise ArithmeticError("image exponent outside F64 range")
    normal = -.5*np.log(2*math.pi*variance)-.5*z2v
    denominator = -np.expm1(-k)
    log_density = normal-c+np.log(denominator)
    image_factor = k*np.exp(-k)/denominator
    zero = np.zeros_like(z)
    gaussian = np.stack((zv, z/(sigma*sigma), (z2v-1)/sigma,
        -(n+1)*zv, mu*zv+.5*(z2v-1)/t), axis=-1)
    dc = np.stack((-2*w/variance, zero, -2*c/sigma,
        2*(n*w-d0)/variance, -c/t),axis=-1)
    dc = np.where(negative[...,None], dc, 0.)
    selected = np.where(negative, u+d0, d)
    dlogk = np.stack((-1/selected, zero, -2/sigma,
        np.where(negative, 1/b+n/selected, (n+1)/d), -1/t),axis=-1)
    score = gaussian-dc+image_factor[...,None]*dlogk
    if not all(np.all(np.isfinite(x)) for x in (log_density,score)):
        raise ArithmeticError("density/score outside F64 range")
    result = dict(log_density=log_density,score=score,negative_voltage_branch=negative)
    if diagnostics:
        gap_score = zv-np.where(negative,2*d0/variance,0.) + image_factor/np.where(negative,u+d0,u)
        fixed_voltage_barrier = score[...,3]+gap_score
        if not all(np.all(np.isfinite(x)) for x in (gap_score,fixed_voltage_barrier)):
            raise ArithmeticError("requested moving-boundary diagnostic outside F64 range")
        result.update(gap_score=gap_score,fixed_voltage_barrier_score=fixed_voltage_barrier)
    return result


def sample_from_base(normal, bridge_exponential, v, mu, sigma, barrier, time):
    """Joint continuous-path law from independent N(0,1) and Exp(1) draws.

    Sample Gaussian endpoint and conditional Brownian-bridge maximum, then
    N=floor(maximum/barrier)_+, V=endpoint-barrier*N. This is not Euler
    simulation. Differentiating the sampled floor is NOT a law gradient.
    """
    geometry = _geometry(v,mu,sigma,barrier,time)
    z,e,v,mu,sigma,b,t,variance = np.broadcast_arrays(
        np.asarray(normal,dtype=np.float64),
        np.asarray(bridge_exponential,dtype=np.float64), *geometry)
    if not np.all(np.isfinite(z)) or not np.all(np.isfinite(e)) or np.any(e <= 0):
        raise ValueError("finite normal and strictly positive exponential required")
    delta = mu*t+np.sqrt(variance)*z
    radicand = 2*variance*e
    if not np.all(np.isfinite(radicand)) or np.any(radicand <= 0):
        raise ArithmeticError("bridge radicand outside F64")
    if not np.all(np.isfinite(delta)):
        raise ArithmeticError("endpoint increment outside F64")
    radical = np.hypot(delta,np.sqrt(radicand))
    if not np.all(np.isfinite(radical)) or np.any(radical <= 0):
        raise ArithmeticError("bridge radical outside F64")
    ratio = delta/radical
    stable_den = np.where(delta < 0, 2*(1-ratio), 1.)
    maximum_offset = np.where(delta < 0, (radicand/radical)/stable_den,
                              .5*delta+.5*radical)
    if not np.all(np.isfinite(maximum_offset)) or np.any(maximum_offset < 0):
        raise ArithmeticError("bridge maximum offset outside F64")
    endpoint, maximum = v+delta, v+maximum_offset
    count_float = np.maximum(0.,np.floor(maximum/b))
    if not np.all(np.isfinite(count_float)) or np.any(count_float > 2**52):
        raise ArithmeticError("sampled count outside exact F64 integer range")
    count = count_float.astype(np.int64)
    voltage = endpoint-b*count
    gap = b-voltage
    if (not all(np.all(np.isfinite(x)) for x in (endpoint,maximum,voltage,gap))
            or np.any(gap <= 0) or np.any(maximum < np.maximum(v,endpoint))):
        raise ArithmeticError("sampled endpoint/max/reset lost F64 domain")
    return dict(count=count,gap=gap,voltage=voltage,endpoint=endpoint,maximum=maximum)


def draw_joint(samples, seed, v, mu, sigma, barrier, time):
    """Scalar-geometry IID draws; batched physical laws use sample_from_base."""
    if type(samples) is not int or samples <= 1:
        raise ValueError("at least two IID samples required")
    if any(np.ndim(x) for x in (v,mu,sigma,barrier,time)):
        raise ValueError("draw_joint takes scalar physical parameters")
    rng = np.random.default_rng(seed)
    normal = rng.standard_normal(samples)
    exponential = rng.exponential(size=samples)
    return sample_from_base(normal,exponential,v,mu,sigma,barrier,time)


def entropic_score_estimate(reward, payoff_gradient, score, eta, *, baseline=0.):
    """Consistent IID ratio estimate; NOT finite-sample unbiased when eta>0.

    payoff_gradient holds (N,U) fixed, including dV/db=1. Baseline is a fixed
    scalar independent of these draws. SE is an IID delta-method diagnostic,
    not a finite-sample confidence bound. This API does not estimate d/d eta.
    """
    reward = np.asarray(reward,dtype=np.float64)
    payoff_gradient = np.asarray(payoff_gradient,dtype=np.float64)
    score = np.asarray(score,dtype=np.float64)
    if (reward.ndim != 1 or len(reward) <= 1 or score.ndim != 2
            or score.shape != payoff_gradient.shape or score.shape[0] != len(reward)):
        raise ValueError("require reward [samples], equal payoff/score [samples,parameters]")
    if not all(np.all(np.isfinite(x)) for x in (reward,payoff_gradient,score)):
        raise ValueError("finite reward and gradient arrays required")
    if not math.isfinite(eta) or eta < 0 or not math.isfinite(baseline):
        raise ValueError("finite eta>=0 and baseline required")
    if eta == 0:
        weights = np.ones_like(reward)
        terms = payoff_gradient+(reward-baseline)[:,None]*score
        ce = float(np.mean(reward))
    else:
        centered = -eta*(reward-baseline)
        if not np.all(np.isfinite(centered)) or np.max(centered) > 700:
            raise ArithmeticError("centered entropic weights outside F64 range")
        em1,weights = np.expm1(centered),np.exp(centered)
        terms = weights[:,None]*payoff_gradient-(em1/eta)[:,None]*score
        average_weight = float(np.mean(weights))
        if average_weight <= 0 or not math.isfinite(average_weight):
            raise ArithmeticError("zero or nonfinite empirical partition function")
        centered_mean = float(np.mean(em1))
        log_partition = (math.log1p(centered_mean) if abs(centered_mean) <= .25
                         else math.log(average_weight))
        ce = baseline-log_partition/eta
    average_weight = float(np.mean(weights))
    gradient = np.mean(terms,axis=0)/average_weight
    influence = (terms-weights[:,None]*gradient)/average_weight
    covariance = np.cov(influence,rowvar=False,ddof=1)/len(reward)
    se = np.sqrt(np.maximum(np.diag(np.atleast_2d(covariance)),0.))
    if not all(np.all(np.isfinite(x)) for x in (ce,gradient,se,covariance)):
        raise ArithmeticError("empirical gradient outside F64")
    normalized_weights = weights/average_weight
    return dict(value=ce,gradient=gradient,standard_error=se,
        covariance=covariance,samples=len(reward),
        effective_sample_size=float(len(reward)**2/np.sum(normalized_weights**2)),
        finite_sample_unbiased=eta==0,standard_error_kind="iid_delta_method",
        fixed_gap_payoff_gradient=True)
