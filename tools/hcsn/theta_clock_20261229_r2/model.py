"""One-time inverse-half-clock laws, not a restartable transition operator."""
import math
import numpy as np
from scipy.special import erfcx

SQRT_PI = math.sqrt(math.pi)


def _relaxation_parts(z):
    """r, 1-r, r-1+2z/sqrt(pi), and their needed z derivatives.

    Fixed Taylor evaluation preserves tiny nonzero expected counts from an
    initially inactive cell. Large-z derivative evaluation avoids cancellation.
    """
    r = float(erfcx(z))
    if z < .125:
        coefficients = [1., -2/SQRT_PI]
        for k in range(2, 30):
            coefficients.append(2*coefficients[k-2]/k)
        polynomial = derivative = 0.
        for k in range(29, 1, -1):
            polynomial = polynomial*z + coefficients[k]
            derivative = derivative*z + k*coefficients[k]
        remainder = z*z*polynomial
        remainder_prime = z*derivative
        one_minus = 2*z/SQRT_PI - remainder
        prime = remainder_prime - 2/SQRT_PI
    else:
        one_minus = 1-r
        remainder = r-1+2*z/SQRT_PI
        if z < 16:
            prime = 2*z*r-2/SQRT_PI
        else:
            term, series = 1., 1.
            for k in range(1, 13):
                term *= -(2*k-1)/(2*z*z)
                series += (2*k+1)*term
            prime = -series/(SQRT_PI*z*z)
        remainder_prime = prime+2/SQRT_PI
    return r, one_minus, remainder, prime, remainder_prime


def _validate(hazard, recovery, initial_ready, date):
    if not all(math.isfinite(x) for x in (hazard, recovery, initial_ready, date)):
        raise ValueError("finite scalar parameters required")
    if not 0 <= hazard <= 1 or not .125 <= recovery <= 1:
        raise ValueError("hazard/recovery outside declared F64 profile")
    if not 0 <= initial_ready <= 1 or not 0 <= date <= 1e4:
        raise ValueError("initial probability/date outside declared F64 profile")


def one_time_mean(hazard, recovery, initial_ready, date):
    """Ready/count means and analytic h/rho/a0 Jacobian from date zero.

    Physical-date derivatives are excluded because of square-root behavior at
    zero. This function cannot be iterated as a Markov step.
    """
    _validate(hazard, recovery, initial_ready, date)
    h, rho, a0, t = hazard, recovery, initial_ready, date
    s, root = h+rho, math.sqrt(t)
    stationary = rho/s
    delta = a0-stationary
    r, one_minus, rem, prime, rem_prime = _relaxation_parts(s*root)
    clock_mean = 2*root/SQRT_PI
    ready = a0-delta*one_minus
    count_base = a0*clock_mean-delta*rem/s
    count = h*count_base
    d_stationary = np.array([-rho/(s*s), h/(s*s), 0.])
    d_delta = np.array([0., 0., 1.])-d_stationary
    d_s = np.array([1., 1., 0.])
    ready_jac = d_stationary*one_minus+delta*root*prime*d_s
    ready_jac[2] += r
    count_jac = h*(-d_delta*rem/s-delta*(root*rem_prime/s-rem/(s*s))*d_s)
    count_jac[0] += count_base
    count_jac[2] += h*clock_mean
    return dict(value=np.array([ready, count]), jacobian=np.stack([ready_jac, count_jac]),
                columns=("hazard", "recovery", "initial_ready"), clock_mean=clock_mean)


def common_clock_pair(first, second, date):
    """One-date joint readiness law; state order is 00, 01, 10, 11.

    Each input is (hazard, recovery, initial_ready). Initial Bernoulli states
    and renewal noise are independent across cells and jointly independent
    of the common full clock process.
    """
    _validate(*first, date)
    _validate(*second, date)
    h1, rho1, a1 = first
    h2, rho2, a2 = second
    s1, s2 = h1+rho1, h2+rho2
    e1, e2 = rho1/s1, rho2/s2
    z1, z2 = s1*math.sqrt(date), s2*math.sqrt(date)
    r1, k1, rem1, _, _ = _relaxation_parts(z1)
    r2, k2, rem2, _, _ = _relaxation_parts(z2)
    rs, _, rems, _, _ = _relaxation_parts(z1+z2)
    both_kernel = rems-rem1-rem2 if z1+z2 < .125 else 1-r1-r2+rs
    result = np.zeros(4)
    for initial1 in (0, 1):
        for initial2 in (0, 1):
            mass = (a1 if initial1 else 1-a1)*(a2 if initial2 else 1-a2)
            flip1 = 1-e1 if initial1 else e1
            flip2 = 1-e2 if initial2 else e2
            both = flip1*flip2*both_kernel
            probabilities = (1-flip1*k1-flip2*k2+both,
                             flip2*k2-both, flip1*k1-both, both)
            for (f1, f2), probability in zip(((0, 0), (0, 1), (1, 0), (1, 1)), probabilities):
                target = 2*(initial1 ^ f1)+(initial2 ^ f2)
                result[target] += mass*probability
    covariance = (a1-e1)*(a2-e2)*(both_kernel-k1*k2)
    return dict(probability=result, covariance=covariance,
                state_order=((0, 0), (0, 1), (1, 0), (1, 1)))
