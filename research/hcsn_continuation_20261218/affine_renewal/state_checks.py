"""Frozen affine density/mass checks; importing this module runs no panel."""

import mpmath as mp
import numpy as np
from scipy.integrate import quad

from .reference import density as first_hit_density
from .state import density, masses, released_cohort


STATE_MASS_ATOL = 2e-10
STATE_DENSITY_ATOL = 2e-10
STATE_DENSITY_RTOL = 2e-9
QUADRATURE_ATOL = 2e-11
QUADRATURE_RTOL = 2e-11


def reference_kernel(y, x, a, sigma, duration):
    """Independent image subtraction in arbitrary precision."""
    if duration <= 0 or y <= 0:
        return mp.mpf(0)
    denominator = sigma * mp.sqrt(2 * mp.pi * duration)
    first = mp.exp(-(y-x-a*duration)**2 / (2*sigma*sigma*duration))
    second = mp.exp(-2*a*x/(sigma*sigma)) * mp.exp(
        -(y+x-a*duration)**2 / (2*sigma*sigma*duration))
    return (first-second) / denominator


def reference_cohort(y, A, xr, a, sigma, duration):
    """Time convolution, with s=t(1-z²) resolving the endpoint singularity."""
    if duration <= 0 or y <= 0:
        return mp.mpf(0)

    def integrand(z):
        if z == 0:
            if y == xr:
                return 2*mp.sqrt(duration)*first_hit_density(A, a, sigma, duration)/(sigma*mp.sqrt(2*mp.pi))
            return mp.mpf(0)
        if z == 1:
            return mp.mpf(0)
        remaining = duration*z*z
        return (2*duration*z*first_hit_density(A, a, sigma, duration-remaining)
                * reference_kernel(y, xr, a, sigma, remaining))

    return mp.quad(integrand, [0, mp.mpf("0.5"), 1])


def run(protocol, emit):
    """Only the root frozen runner calls this entry, once after publication."""
    base = list(protocol["base"])
    for index, drift in enumerate(protocol["drifts"]):
        parameters = base.copy()
        parameters[2] = drift
        x0, xr, a, sigma, r, horizon = parameters
        if (x0, xr, sigma, r, horizon) != (0.23, 0.17, 0.31, 0.25, 1.0):
            raise ValueError("state qualification is frozen to the declared base domain")
        mass = masses(*parameters)
        integrand = lambda y: float(density(y, *parameters))
        left, left_error = quad(integrand, 0, xr, epsabs=QUADRATURE_ATOL,
                                epsrel=QUADRATURE_RTOL, limit=150)
        right, right_error = quad(integrand, xr, np.inf, epsabs=QUADRATURE_ATOL,
                                  epsrel=QUADRATURE_RTOL, limit=150)
        integral = left + right
        passed = (abs(mass["balance_defect"]) <= STATE_MASS_ATOL
                  and abs(integral-mass["active_mass"]) <= STATE_MASS_ATOL
                  and abs(integral+mass["refractory_mass"]-1) <= STATE_MASS_ATOL
                  and left_error+right_error <= STATE_MASS_ATOL)
        emit(f"state_mass_{index}", passed, parameters=parameters, analytic=mass,
             density_integral=integral, left_integral=left, right_integral=right,
             estimated_quadrature_error=left_error+right_error,
             mass_absolute_tolerance=STATE_MASS_ATOL)

        positions = np.array([0., xr/2, xr, 2*xr, x0+2*xr])
        actual = density(positions, *parameters)
        cohort_indices = [j for j in range(1, int(np.floor(horizon/r))+1) if horizon-j*r > 0]
        cohort_actual = np.array([released_cohort(positions, x0+(j-1)*xr, xr, a, sigma,
                                                 horizon-j*r) for j in cohort_indices])
        reference_values, reference_rows, reference_decimals = [], [], []
        with mp.workdps(protocol["mpmath_decimal_precision"]):
            mx0, mxr, ma, msigma, mr, mt = map(lambda x: mp.mpf(str(x)), parameters)
            for y in positions:
                my = mp.mpf(str(float(y)))
                cohorts = [reference_cohort(my, mx0+(j-1)*mxr, mxr, ma, msigma,
                                           mt-j*mr) for j in cohort_indices]
                total = reference_kernel(my, mx0, ma, msigma, mt) + mp.fsum(cohorts)
                reference_values.append(float(total))
                reference_rows.append(list(map(float, cohorts)))
                reference_decimals.append(mp.nstr(total, protocol["mpmath_decimal_precision"]))
        reference_values = np.array(reference_values)
        reference_cohorts = np.array(reference_rows).T
        total_error = np.abs(actual-reference_values)
        cohort_error = np.abs(cohort_actual-reference_cohorts)
        passed = (np.all(total_error <= STATE_DENSITY_ATOL + STATE_DENSITY_RTOL*np.abs(reference_values))
                  and np.all(cohort_error <= STATE_DENSITY_ATOL + STATE_DENSITY_RTOL*np.abs(reference_cohorts))
                  and actual[0] == 0 and np.all(actual >= 0))
        emit(f"state_density_convolution_{index}", passed, parameters=parameters,
             positions=positions, actual=actual, reference=reference_values,
             reference_decimals=reference_decimals, cohort_indices=cohort_indices,
             actual_cohorts=cohort_actual, reference_cohorts=reference_cohorts,
             maximum_density_error=float(total_error.max()),
             maximum_cohort_error=float(cohort_error.max()),
             density_atol=STATE_DENSITY_ATOL, density_rtol=STATE_DENSITY_RTOL)
